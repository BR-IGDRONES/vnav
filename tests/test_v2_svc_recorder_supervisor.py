"""Recorder (rotation, retention, replay, post-flight report) and supervisor (BIT, load shedding,
watchdog, RTA monitor) tests."""
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.recorder.core import FlightRecorder, RetentionPolicy, replay, post_flight_report  # noqa: E402
from services.supervisor.core import (preflight, PREFLIGHT_CHECKS, LoadState, shed_plan, Watchdog,  # noqa: E402
                                      rta_check)


class TestRecorder(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_rotates_files_by_size(self):
        r = FlightRecorder(self.root, "r1", RetentionPolicy(max_file_bytes=200))
        for i in range(50):
            r.record({"t_s": i, "x": "a" * 20})
        r.close()
        parts = [f for f in os.listdir(os.path.join(self.root, "r1")) if f.startswith("part")]
        self.assertGreater(len(parts), 1)
        self.assertEqual(len(list(replay(os.path.join(self.root, "r1")))), 50)

    def test_retention_deletes_oldest_completed_first_never_current(self):
        pol = RetentionPolicy(max_total_bytes=3000, max_file_bytes=10_000)
        for name in ("old1", "old2"):
            rec = FlightRecorder(self.root, name, pol)
            for i in range(30):
                rec.record({"t_s": i, "pad": "x" * 40})
            rec.close()
            time.sleep(0.01)
        cur = FlightRecorder(self.root, "current", pol)
        for i in range(30):
            cur.record({"t_s": i, "pad": "x" * 40})
        deleted = cur.enforce_retention()
        self.assertIn("old1", deleted)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "current")))
        cur.close()

    def test_incomplete_flight_never_deleted(self):
        pol = RetentionPolicy(max_total_bytes=100, max_file_bytes=10_000)
        active = FlightRecorder(self.root, "active", pol)
        active.record({"t_s": 0, "pad": "x" * 200})            # no close(): still running
        cur = FlightRecorder(self.root, "now", pol)
        cur.record({"t_s": 0, "pad": "y" * 200})
        cur.enforce_retention()
        self.assertTrue(os.path.isdir(os.path.join(self.root, "active")))
        active.close()
        cur.close()

    def test_post_flight_report_ladder_and_accuracy(self):
        r = FlightRecorder(self.root, "f1")
        seq = [("L0", 0.0), ("L0", 0.5), ("L1", 1.0), ("L1", 1.5), ("L0", 2.0)]
        for lvl, t in seq:
            r.record({"type": "Fused", "t_s": t, "ladder": lvl, "east_m": 1.0, "north_m": 0.0,
                      "truth_e": 0.0, "truth_n": 0.0})
        r.record({"type": "Latency", "t_s": 2.1, "ms": 80.0})
        r.close()
        rep = post_flight_report(os.path.join(self.root, "f1"))
        self.assertEqual([x["to"] for x in rep["ladder_transitions"]], ["L0", "L1", "L0"])
        self.assertAlmostEqual(rep["accuracy_rmse_m"], 1.0)
        self.assertEqual(rep["latency_ms"]["n"], 1)

    def test_replay_order_is_recorded_order(self):
        r = FlightRecorder(self.root, "f2")
        for i in range(5):
            r.record({"i": i})
        r.close()
        self.assertEqual([x["i"] for x in replay(os.path.join(self.root, "f2"))], [0, 1, 2, 3, 4])


class TestPreflight(unittest.TestCase):
    def test_all_pass_is_go(self):
        inputs = {k: {"ok": True} for k in PREFLIGHT_CHECKS}
        self.assertTrue(preflight(inputs, PREFLIGHT_CHECKS).go)

    def test_one_failure_is_no_go_with_reason(self):
        inputs = {k: {"ok": True} for k in PREFLIGHT_CHECKS}
        inputs["map_signed"] = {"ok": False, "reason": "CHECKSUM"}
        rep = preflight(inputs, PREFLIGHT_CHECKS)
        self.assertFalse(rep.go)
        self.assertEqual(rep.failures[0].reason, "CHECKSUM")

    def test_missing_required_check_is_a_failure_not_a_pass(self):
        rep = preflight({}, PREFLIGHT_CHECKS)
        self.assertFalse(rep.go)
        self.assertTrue(all(c.reason == "NO_INPUT" for c in rep.failures))


class TestLoadAndWatchdog(unittest.TestCase):
    def test_shedding_order_never_touches_fast_path(self):
        plan = shed_plan(LoadState(cpu_pct=95, temp_c=88, fast_p99_ms=320, disk_free_gb=50))
        self.assertEqual(plan[0], "reduce_vps_rate")
        self.assertIn("pause_recording_detail", plan)
        self.assertNotIn("reduce_fast_path", plan)
        self.assertEqual(shed_plan(LoadState(10, 40, 50, 50)), [])

    def test_disk_low_stops_recording(self):
        self.assertIn("stop_recording", shed_plan(LoadState(10, 40, 50, 2.0)))

    def test_watchdog_reports_silent_services(self):
        w = Watchdog(timeout_s=5.0)
        w.beat("vio", 0.0)
        w.beat("fusion", 4.0)
        self.assertEqual(w.silent(6.0), ["vio"])

    def test_rta_rejects_stale_jump_and_wide_protection(self):
        self.assertEqual(rta_check(step_m=0.5, step_limit_m=2.5, hpl_m=5, alert_limit_m=50,
                                   fused_age_s=0.1, max_age_s=1.0), (True, "NONE"))
        self.assertEqual(rta_check(step_m=18.2, step_limit_m=2.5, hpl_m=5, alert_limit_m=50,
                                   fused_age_s=0.1, max_age_s=1.0)[1], "DIVERGED")
        self.assertEqual(rta_check(step_m=0.5, step_limit_m=2.5, hpl_m=80, alert_limit_m=50,
                                   fused_age_s=0.1, max_age_s=1.0)[1], "WRONG_FIX_RISK")
        self.assertEqual(rta_check(step_m=0.5, step_limit_m=2.5, hpl_m=5, alert_limit_m=50,
                                   fused_age_s=9.0, max_age_s=1.0)[1], "NO_INPUT")


if __name__ == "__main__":
    unittest.main()

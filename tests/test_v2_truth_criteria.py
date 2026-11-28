"""Truth-based pass criteria (Session 2's finding, 28 Nov 2026). Each criterion must fail on its own, and a run that is
self-consistent but wrong (Session 2's A+B flight) must fail the criteria even though every flight event passes."""
import json, os, shutil, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.truth_criteria import evaluate, rows_from_split, route_distance, ROUTE  # noqa: E402


def row(t, te, tn, de=0.0, dn=0.0, pl=5.0, pub=True, agl=150.0):
    return {"t_s": t, "truth_e": te, "truth_n": tn, "agl": agl, "east_m": te + de, "north_m": tn + dn,
            "pl_m": pl, "published": pub, "phase": "flight"}


class TestCriteria(unittest.TestCase):
    def test_good_run_passes(self):
        rows = [row(t, 10.0, 10.0, de=1.0, pl=5.0) for t in range(10)]
        r = evaluate(rows)
        self.assertTrue(r["truth_passed"], r)

    def test_error_above_the_limit_fails_c1(self):
        rows = [row(t, 10.0, 10.0, de=30.0, pl=500.0) for t in range(10)]
        r = evaluate(rows)
        self.assertFalse(r["c1_err_ok"])
        self.assertFalse(r["truth_passed"])

    def test_route_deviation_fails_c2(self):
        rows = [row(t, 150.0, 90.0) for t in range(10)]          # 90 m north of the first leg: 90 m off route
        r = evaluate(rows)
        self.assertGreater(r["max_route_dev_m"], 25.0)
        self.assertFalse(r["c2_dev_ok"])

    def test_protection_level_below_the_error_fails_c3(self):
        rows = [row(t, 10.0, 10.0, de=8.0, pl=3.0) for t in range(10)]   # error 8 m, PL 3 m: PL does not bound the error
        r = evaluate(rows)
        self.assertEqual(r["pl_violations"], 10)
        self.assertFalse(r["c3_pl_ok"])

    def test_unpublished_ticks_do_not_count_as_pl_violations(self):
        rows = [row(t, 10.0, 10.0, de=8.0, pl=3.0, pub=False) for t in range(10)]
        self.assertEqual(evaluate(rows)["pl_violations"], 0)

    def test_route_distance_is_to_the_polyline(self):
        self.assertAlmostEqual(route_distance(150.0, 0.0, ROUTE), 0.0)
        self.assertAlmostEqual(route_distance(150.0, -40.0, ROUTE), 40.0)

    def test_no_data_is_a_fail_not_a_pass(self):
        self.assertFalse(evaluate([])["truth_passed"])


class TestSplitReader(unittest.TestCase):
    def test_truth_file_and_fused_state_are_matched_and_checked(self):
        d = tempfile.mkdtemp(prefix="vnav-truth-")
        try:
            with open(os.path.join(d, "truth.jsonl"), "w") as f:
                for i in range(20):
                    f.write(json.dumps({"t_s": i * 0.5, "e": 10.0, "n": 10.0, "agl": 150.0}) + "\n")
            os.makedirs(os.path.join(d, "flights", "f1"))
            with open(os.path.join(d, "flights", "f1", "part0000.jsonl"), "w") as f:
                for i in range(20):
                    f.write(json.dumps({"type": "FusedState", "t_s": i * 0.5, "east_m": 12.0, "north_m": 10.0,
                                        "pl_m": 5.0, "gps": {"lat": 1}}) + "\n")
                f.write(json.dumps({"type": "Heartbeat"}) + "\n")
            rows = rows_from_split(d)
            self.assertEqual(len(rows), 20)
            r = evaluate(rows)
            self.assertTrue(r["truth_passed"], r)
            self.assertAlmostEqual(r["max_err_m"], 2.0)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestSessionTwoFlight(unittest.TestCase):
    """Session 2's A+B flight (optAB_s7): the harness said PASS; the truth criteria must say FAIL with its own numbers."""
    PATH = "/srv/victim/algo_a_runs/optAB_s7/inputs_outputs.jsonl"

    @unittest.skipUnless(os.path.exists(PATH), "Session 2's record is not on this machine")
    def test_optab_fails_with_the_measured_error_and_deviation(self):
        from sim.v2.truth_criteria import rows_from_live
        r = evaluate(rows_from_live(self.PATH))
        self.assertFalse(r["truth_passed"])
        self.assertGreater(r["max_err_m"], 1000.0)
        self.assertGreater(r["max_route_dev_m"], 700.0)
        self.assertGreater(r["pl_violations"], 0)


if __name__ == "__main__":
    unittest.main()

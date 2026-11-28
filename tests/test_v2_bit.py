"""Pre-flight BIT (P2) without SITL: a healthy vehicle is a go; each injected fault is a no-go with its named reason;
a missing measurement is a failure (NO_INPUT), never a pass. The map checks use a real signed package."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.supervisor.bit import run_bit  # noqa: E402
from services.supervisor.core import PREFLIGHT_CHECKS  # noqa: E402
from services.map.core import file_checksums, write_metadata  # noqa: E402

KEY = b"k" * 32
PARAMS = {"EK3_SRC1_POSZ": 1, "EK3_SRC1_VELZ": 0, "GPS1_TYPE": 14, "GPS1_DELAY_MS": 85}
ROUTE = [(0.0, 0.0), (500.0, 300.0)]


def make_package(d, bounds=(-1000.0, 2000.0, -1000.0, 2000.0)):
    open(os.path.join(d, "tile.bin"), "wb").write(b"map tile bytes")
    meta = {"format": "2.0", "bounds": {"e_min": bounds[0], "e_max": bounds[1], "n_min": bounds[2], "n_max": bounds[3]},
            "files": file_checksums(d)}
    write_metadata(d, meta, KEY)


def healthy():
    return {
        "camera": {"age_s": 0.05, "gap_max": 0, "rate_ratio": 0.99, "usable_ratio": 1.0, "frozen": False},
        "imu": {"rate_ratio": 0.99, "clock_ok": True},
        "calibration": {"boresight_unc_deg": 0.2},
        "dem": {"present": True},
        "route": {"matchable_fraction": 0.98},
        "disk": {"free_gb": 40.0},
        "system": {"temp_c": 55.0, "power_mode": "MAXN"},
        "fc": {"timesync_rtt_ms": 4.0, "heartbeat_age_s": 0.2, "params": dict(PARAMS), "clients": 1},
        "gps": {"fc_fix_type": 3, "fc_sats": 10, "sent_fix_type": 3, "sent_sats": 10},
        "link": {"channel": 1},
        "map": {"takeoff": "PENDING"},
        "signing": {"signed_ack": True},
        "services": {n: "OK" for n in ("capture", "imu", "vio", "vps", "fusion", "fc_bridge", "map")},
    }


class TestPreflightBit(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-bit-map-")
        make_package(self.d)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_with(self, ctx, **kw):
        kw.setdefault("route_en", ROUTE)
        kw.setdefault("map_dir", self.d)
        kw.setdefault("map_key", KEY)
        kw.setdefault("required_params", PARAMS)
        return run_bit(ctx, **kw)

    def failed(self, rep):
        return {c.name: c.reason for c in rep.checks if not c.ok}

    def test_report_covers_every_p2_check(self):
        rep = self.run_with(healthy())
        self.assertEqual({c.name for c in rep.checks}, set(PREFLIGHT_CHECKS))

    def test_healthy_vehicle_is_a_go(self):
        rep = self.run_with(healthy())
        self.assertTrue(rep.go, self.failed(rep))

    def test_camera_stalled_is_no_go(self):
        ctx = healthy()
        ctx["camera"]["age_s"] = 2.0
        self.assertEqual(self.failed(self.run_with(ctx)), {"camera_stream": "STALE_INPUT"})

    def test_no_imu_is_no_go_with_no_input(self):
        ctx = healthy()
        del ctx["imu"]
        f = self.failed(self.run_with(ctx))
        self.assertEqual(f["imu_rate"], "NO_INPUT")
        self.assertEqual(f["imu_timestamps"], "NO_INPUT")

    def test_map_not_covering_route_is_no_go(self):
        self.d2 = tempfile.mkdtemp(prefix="vnav-bit-map2-")
        try:
            make_package(self.d2, bounds=(-100.0, 100.0, -100.0, 100.0))   # route reaches 500 m: not covered
            rep = self.run_with(healthy(), map_dir=self.d2)
            self.assertEqual(self.failed(rep).get("map_covers_route"), "COVERAGE")
            self.assertFalse(rep.go)
        finally:
            shutil.rmtree(self.d2, ignore_errors=True)

    def test_tampered_map_is_no_go(self):
        open(os.path.join(self.d, "tile.bin"), "wb").write(b"tampered")
        rep = self.run_with(healthy())
        self.assertEqual(self.failed(rep).get("map_signed"), "CHECKSUM")

    def test_wrong_ardupilot_parameter_is_no_go(self):
        ctx = healthy()
        ctx["fc"]["params"]["EK3_SRC1_POSZ"] = 3            # GPS height instead of barometer
        rep = self.run_with(ctx)
        self.assertEqual(self.failed(rep), {"fc_params_readback": "PARAM_WRONG"})

    def test_no_fc_link_is_no_go(self):
        ctx = healthy()
        ctx["fc"]["heartbeat_age_s"] = 10.0
        self.assertEqual(self.failed(self.run_with(ctx)), {"mavlink_link": "LINK_LOST"})

    def test_unhealthy_service_is_no_go(self):
        ctx = healthy()
        ctx["services"]["vps"] = "FAILED"
        self.assertEqual(self.failed(self.run_with(ctx)), {"services_healthy": "SERVICE_DOWN"})

    def test_wrong_gps_driver_is_no_go(self):
        ctx = healthy()
        ctx["gps"] = {"fc_fix_type": 1, "fc_sats": 3, "sent_fix_type": 3, "sent_sats": 10}   # u-blox still active
        self.assertEqual(self.failed(self.run_with(ctx)), {"gps_driver_active": "GPS_DRIVER_WRONG"})

    def test_wrong_signing_key_is_no_go(self):
        ctx = healthy()
        ctx["signing"] = {"signed_ack": False}
        self.assertEqual(self.failed(self.run_with(ctx)), {"signing_key": "KEY_MISMATCH"})

    def test_unexpected_client_is_no_go(self):
        ctx = healthy()
        ctx["fc"]["clients"] = 2
        self.assertEqual(self.failed(self.run_with(ctx)), {"single_fc_client": "UNEXPECTED_CLIENT"})

    def test_companion_on_channel_zero_is_no_go(self):
        ctx = healthy()
        ctx["link"] = {"channel": 0}
        self.assertEqual(self.failed(self.run_with(ctx)), {"companion_channel": "CHANNEL_ZERO"})

    def test_map_offset_at_takeoff_is_no_go(self):
        ctx = healthy()
        ctx["map"] = {"takeoff": "MAP_OFFSET"}
        self.assertEqual(self.failed(self.run_with(ctx)), {"map_takeoff": "MAP_OFFSET"})

    def test_pending_takeoff_check_is_not_a_failure(self):
        self.assertTrue(self.run_with(healthy()).go)

    def test_missing_gps_comparison_is_no_input(self):
        ctx = healthy()
        del ctx["gps"]
        self.assertEqual(self.failed(self.run_with(ctx)), {"gps_driver_active": "NO_INPUT"})

    def test_no_map_configured_is_a_named_failure_not_a_pass(self):
        rep = self.run_with(healthy(), map_dir=None, map_key=None)
        f = self.failed(rep)
        self.assertEqual(f["map_present"], "NO_INPUT")
        self.assertFalse(rep.go)

    def test_missing_disk_measurement_is_no_input(self):
        ctx = healthy()
        del ctx["disk"]
        self.assertEqual(self.failed(self.run_with(ctx)), {"disk_space": "NO_INPUT"})


if __name__ == "__main__":
    unittest.main()


class TestCameraFrozenBit(unittest.TestCase):
    """SR-12: a frozen camera is a named no-go, and a missing measurement is NO_INPUT (never a pass)."""

    def _ctx(self, frozen):
        from services.supervisor.bit import run_bit  # noqa: F401
        return {"camera": {"age_s": 0.05, "gap_max": 0, "rate_ratio": 0.99, "usable_ratio": 1.0, "frozen": frozen}}

    def test_frozen_camera_is_a_named_no_go(self):
        from services.supervisor.bit import run_bit
        rep = run_bit(self._ctx(True))
        row = [c for c in rep.checks if c.name == "camera_frozen"][0]
        self.assertFalse(row.ok)
        self.assertEqual(row.reason, "CAMERA_FROZEN")

    def test_clear_camera_passes_the_frozen_check(self):
        from services.supervisor.bit import run_bit
        rep = run_bit(self._ctx(False))
        row = [c for c in rep.checks if c.name == "camera_frozen"][0]
        self.assertTrue(row.ok)

    def test_missing_frozen_measurement_is_no_input_not_a_pass(self):
        from services.supervisor.bit import run_bit
        ctx = {"camera": {"age_s": 0.05, "gap_max": 0, "rate_ratio": 0.99, "usable_ratio": 1.0}}
        rep = run_bit(ctx)
        row = [c for c in rep.checks if c.name == "camera_frozen"][0]
        self.assertFalse(row.ok)
        self.assertEqual(row.reason, "NO_INPUT")

"""Supervisor (S3): the BIT is built from bus messages and the platform, published once a second, and each injected fault is a
no-go with its named reason. Synthetic signed map package; no SITL; fake bus."""
import json, os, shutil, sys, tempfile, time, unittest
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.map.core import file_checksums, write_metadata  # noqa: E402
from services.supervisor.runner import SupervisorBody  # noqa: E402

KEY = b"s" * 32
ROUTE = [(0.0, 0.0), (300.0, 0.0), (300.0, 200.0), (0.0, 200.0), (0.0, 0.0)]


class FakeBus:
    def __init__(self):
        self.inbox, self.out = [], []

    def receive(self, timeout_ms=0):
        return self.inbox.pop(0) if self.inbox else None

    def publish(self, msg_type, body, health=None, reason=None):
        self.out.append((msg_type, dict(body)))
        return len(self.out)

    def bits(self):
        return [b for t, b in self.out if t == "BitState"]


def make_package(d):
    rng = np.random.default_rng(3)
    tex = (rng.random((800, 1000)) * 255).astype(np.uint8)
    np.save(os.path.join(d, "map.npy"), tex)
    meta = {"format": "2.0", "m_per_px": 0.5,
            "bounds": {"e_min": -100.0, "e_max": 400.0, "n_min": -100.0, "n_max": 300.0},
            "files": file_checksums(d)}
    write_metadata(d, meta, KEY)


def healthy_bus(now_msgs=None):
    msgs = []
    t = time.monotonic()
    for n in ("capture", "imu", "vio", "vps", "map", "fusion", "fc_bridge", "flight_memory", "recorder", "gcs_status",
              "web_view"):
        msgs.append({"type": "Heartbeat", "service": n, "health": "OK", "reason": "NONE"})
    for _ in range(20):                       # 10 Hz frames: 20 in the 2 s window
        msgs.append({"type": "FrameReady", "usable": True, "gap": 0})
    for _ in range(400):                      # 200 Hz IMU: 400 in the 2 s window
        msgs.append({"type": "ImuState", "usable": True, "reason": "NONE"})
    msgs.append({"type": "MapState", "ok": True, "package_id": "p"})
    msgs.append({"type": "FcState", "gps_fix_type": 3, "gps_sats": 10, "sent_fix_type": 3, "sent_sats": 10,
                 "signed_ack_probe": True, "hb_age_s": 0.1, "timesync_rtt_ms": 4.0, "agl_m": 0.0,
                 "params": {"SIM_GPS1_ENABLE": 0, "GPS1_TYPE": 14, "GPS1_DELAY_MS": 85, "EK3_SRC1_POSZ": 1,
                            "EK3_SRC1_VELZ": 0, "EK3_SRC1_VELXY": 3}})
    return msgs


class TestSupervisorBit(unittest.TestCase):
    def setUp(self):
        os.environ["VNAV_FC_CHANNEL"] = "1"            # the companion on a non-zero channel (TELEM2 / SITL serial 1)
        self.d = tempfile.mkdtemp(prefix="vnav-sup-map-")
        make_package(self.d)
        self.body = SupervisorBody(self.d, KEY, ROUTE, log_dir=self.d, fc_port=None)
        self.body.setup()
        self.bus = FakeBus()
        self.body.attach(self.bus)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)
        os.environ.pop("VNAV_FC_CHANNEL", None)

    def run_once(self, msgs, clients=1):
        import services.supervisor.runner as sr
        real = sr.count_clients
        sr.count_clients = lambda port: clients
        try:
            self.body.fc_port = 5760
            self.bus.inbox = list(msgs)
            self.body.step(0)
            self.body.last_bit = None
            self.bus.inbox = []
            self.body.step(0)
        finally:
            sr.count_clients = real
        return self.bus.bits()[-1]

    def test_healthy_vehicle_is_a_go_with_declared_platform_values_labelled(self):
        b = self.run_once(healthy_bus())
        self.assertTrue(b["go"], b["failed"])
        self.assertEqual(b["declared"], ["temp_c", "power_mode", "dem_present", "map_margin_m"])

    def test_stalled_camera_is_no_go(self):
        msgs = [m for m in healthy_bus() if m["type"] != "FrameReady"]
        b = self.run_once(msgs)
        self.assertIn(("camera_stream", "STALE_INPUT"), [(f["name"], f["reason"]) for f in b["failed"]])

    def test_missing_service_is_no_go(self):
        msgs = [m for m in healthy_bus() if not (m["type"] == "Heartbeat" and m["service"] == "vps")]
        b = self.run_once(msgs)
        self.assertEqual([(f["name"], f["reason"]) for f in b["failed"]], [("services_healthy", "SERVICE_DOWN")])

    def test_unexpected_client_on_the_flight_link_is_no_go(self):
        b = self.run_once(healthy_bus(), clients=2)
        self.assertEqual([(f["name"], f["reason"]) for f in b["failed"]], [("single_fc_client", "UNEXPECTED_CLIENT")])

    def test_channel_zero_ack_alone_does_not_satisfy_the_signing_check(self):
        msgs = healthy_bus()
        for m in msgs:
            if m["type"] == "FcState":
                m.pop("signed_ack_probe", None)
                m["signed_ack"] = True                 # channel 0 accepts bad signatures: this proves nothing
        b = self.run_once(msgs)
        self.assertEqual([(f["name"], f["reason"]) for f in b["failed"]], [("signing_key", "NO_INPUT")])

    def test_wrong_signing_key_is_no_go(self):
        msgs = healthy_bus()
        for m in msgs:
            if m["type"] == "FcState":
                m["signed_ack_probe"] = False
        b = self.run_once(msgs)
        self.assertEqual([(f["name"], f["reason"]) for f in b["failed"]], [("signing_key", "KEY_MISMATCH")])

    def test_wrong_gps_driver_is_no_go(self):
        msgs = healthy_bus()
        for m in msgs:
            if m["type"] == "FcState":
                m["gps_fix_type"], m["gps_sats"] = 1, 3       # the u-blox receiver still active
        b = self.run_once(msgs)
        self.assertEqual([(f["name"], f["reason"]) for f in b["failed"]], [("gps_driver_active", "GPS_DRIVER_WRONG")])


if __name__ == "__main__":
    unittest.main()


class TestStaleFcState(unittest.TestCase):
    """Regression (28 Nov 2026, BIT no-FC fault): the last FcState was kept forever, so a stopped fc_bridge still passed the
    link check. Stale FC data must be NO_INPUT."""

    def test_stale_fc_state_is_no_input_not_the_last_value(self):
        import tempfile, shutil
        d = tempfile.mkdtemp(prefix="vnav-sup-stale-")
        try:
            make_package(d)
            body = SupervisorBody(d, KEY, ROUTE, log_dir=d, fc_port=None)
            body.setup()
            bus = FakeBus()
            body.attach(bus)
            body.fc = ({"hb_age_s": 0.1, "gps_fix_type": 3, "gps_sats": 10, "sent_fix_type": 3, "sent_sats": 10,
                        "signed_ack": True, "timesync_rtt_ms": 4.0, "params": {}}, time.monotonic() - 60.0)
            ctx = body._ctx(time.monotonic())
            self.assertNotIn("fc", ctx)
            self.assertNotIn("signing", ctx)
            self.assertNotIn("gps", ctx)
        finally:
            shutil.rmtree(d, ignore_errors=True)

"""Unit tests of the ten Stage B service bodies (capture, imu, flight_memory, recorder, supervisor, gcs_status, map,
vio, vps, web_view) without SITL and without sockets: a FakeBus replaces the ZeroMQ bus. Each test checks the normal
path, a named degradation, and clean shutdown where the service holds a resource."""
import json
import os
import shutil
import tempfile
import time
import unittest
from types import SimpleNamespace
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.health import Health  # noqa: E402
from services.common.bus import Publisher  # noqa: E402,F401
from services.capture.runner import CaptureBody  # noqa: E402
from services.imu.runner import ImuBody  # noqa: E402
from services.flight_memory.runner import FlightMemoryBody  # noqa: E402
from services.recorder.runner import RecorderBody  # noqa: E402
from services.supervisor.runner import SupervisorBody  # noqa: E402
from services.gcs_status.runner import GcsStatusBody  # noqa: E402
from services.map.runner import MapBody  # noqa: E402
from services.map.core import PackageError  # noqa: E402
from services.vio.runner import VioBody  # noqa: E402
from services.vps.runner import VpsBody  # noqa: E402
from services.vps.core import MatchResult  # noqa: E402
from services.web_view.runner import WebViewBody  # noqa: E402
from services.web_view.core import ConfigError  # noqa: E402


class FakeBus:
    def __init__(self, inbox=()):
        self.inbox = list(inbox)
        self.out = []

    def receive(self, timeout_ms=0):
        return self.inbox.pop(0) if self.inbox else None

    def publish(self, msg_type, body, health=None, reason=None):
        self.out.append((msg_type, dict(body), health, reason))
        return len(self.out)

    def of(self, t):
        return [m for m in self.out if m[0] == t]


class TestCapture(unittest.TestCase):
    def test_good_frames_are_usable_and_published(self):
        b = CaptureBody()
        bus = FakeBus([{"type": "SimCamera", "seq": i, "t_ns": i * 16_666_667, "mean_grey": 120} for i in range(5)])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(len(bus.of("CaptureVerdict")), 5)
        self.assertTrue(all(m[1]["usable"] for m in bus.of("CaptureVerdict")))
        self.assertEqual(b.assess()[0], Health.OK)

    def test_sequence_gap_degrades_with_reason(self):
        b = CaptureBody()
        bus = FakeBus([{"type": "SimCamera", "seq": 1, "t_ns": 0, "mean_grey": 120},
                       {"type": "SimCamera", "seq": 9, "t_ns": 16_666_667 * 8, "mean_grey": 120}])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(b.assess(), (Health.DEGRADED, "SEQ_GAP"))

    def test_no_frames_is_lost(self):
        b = CaptureBody()
        b.attach(FakeBus())
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(b.assess(), (Health.LOST, "NO_INPUT"))


class TestImu(unittest.TestCase):
    def test_sample_ok_and_saturation_degrades(self):
        b = ImuBody()
        bus = FakeBus([{"type": "SimImu", "t_ns": 1_000_000, "accel": [0, 0, 9.8], "gyro": [0, 0, 0]},
                       {"type": "SimImu", "t_ns": 6_000_000, "accel": [200, 0, 9.8], "gyro": [0, 0, 0]}])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(bus.of("ImuState")[0][2], "OK")
        self.assertEqual(b.assess(), (Health.DEGRADED, "SATURATED"))

    def test_clock_jump_is_lost(self):
        b = ImuBody()
        bus = FakeBus([{"type": "SimImu", "t_ns": 5, "accel": [0, 0, 9.8], "gyro": [0, 0, 0]},
                       {"type": "SimImu", "t_ns": 2, "accel": [0, 0, 9.8], "gyro": [0, 0, 0]}])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(b.assess()[0], Health.LOST)

    def test_no_input_is_lost(self):
        b = ImuBody()
        b.attach(FakeBus())
        b.setup()
        self.assertEqual(b.assess(), (Health.LOST, "NO_INPUT"))


class TestFlightMemory(unittest.TestCase):
    def test_keyframes_every_spacing_and_takeoff_first(self):
        b = FlightMemoryBody()
        bus = FakeBus([{"type": "FusedState", "east_m": e, "north_m": 0.0} for e in (0.0, 10.0, 40.0, 50.0)])
        b.attach(bus)
        b.setup()
        b.step(1_000_000_000)
        kfs = bus.of("KeyframeAdded")
        self.assertEqual(len(kfs), 2)          # take-off, then at 40 m (spacing 35 m)
        self.assertEqual(kfs[0][1]["idx"], 0)
        self.assertEqual(b.assess(), (Health.OK, "NONE"))

    def test_no_fused_state_is_degraded(self):
        b = FlightMemoryBody()
        b.attach(FakeBus())
        b.setup()
        self.assertEqual(b.assess(), (Health.DEGRADED, "NO_INPUT"))


class TestRecorder(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-rec-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_records_messages_and_marks_complete_on_clean_stop(self):
        b = RecorderBody(self.d, "flight-1")
        bus = FakeBus([{"type": "FusedState", "east_m": 1.0}, {"type": "VpsFix", "accepted": True}])
        b.attach(bus)
        b.setup()
        b.step(0)
        b.teardown()
        self.assertEqual(b.written, 2)
        self.assertTrue(os.path.isfile(os.path.join(self.d, "flight-1", "COMPLETE")))
        lines = open(os.path.join(self.d, "flight-1", "part0000.jsonl")).read().splitlines()
        self.assertEqual(json.loads(lines[0])["type"], "FusedState")
        self.assertEqual(b.assess(), (Health.OK, "NONE"))


class TestSupervisor(unittest.TestCase):
    def test_all_expected_heartbeats_means_no_silent_service(self):
        b = SupervisorBody(expected=["fusion", "vps"])
        bus = FakeBus([{"type": "Heartbeat", "service": "fusion", "health": "OK"},
                       {"type": "Heartbeat", "service": "vps", "health": "OK"}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertEqual(b.silent, [])
        self.assertEqual(b.assess(), (Health.OK, "NONE"))

    def test_missing_service_is_reported_silent(self):
        b = SupervisorBody(expected=["fusion", "vps"])
        bus = FakeBus([{"type": "Heartbeat", "service": "fusion", "health": "OK"}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertEqual(b.silent, ["vps"])
        self.assertEqual(b.assess(), (Health.DEGRADED, "NO_INPUT"))


class TestGcsStatus(unittest.TestCase):
    def test_statustext_sent_and_rate_limited(self):
        sent = []
        b = GcsStatusBody(sink=sent.append, min_interval_s=60.0)
        bus = FakeBus([{"type": "Heartbeat", "service": "vps", "health": "OFF", "reason": "ENVELOPE"},
                       {"type": "Heartbeat", "service": "vps", "health": "OFF", "reason": "ENVELOPE"}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertEqual(sent, ["VNAV vps OFF ENVELOPE"])
        self.assertEqual(b.suppressed, 1)
        self.assertTrue(all(len(s) <= 50 for s in sent))


class TestMap(unittest.TestCase):
    def test_missing_metadata_fails_with_named_reason_and_publishes_nothing(self):
        d = tempfile.mkdtemp(prefix="vnav-map-")
        try:
            b = MapBody(package_dir=d, key=b"k" * 32)
            bus = FakeBus()
            with self.assertRaises(PackageError):
                b.attach(bus)
                b.setup()
            self.assertEqual(b.assess(), (Health.FAILED, "NO_METADATA"))
            self.assertEqual(bus.of("MapState"), [])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestVio(unittest.TestCase):
    def test_flow_result_published_when_frames_and_agl_present(self):
        out = SimpleNamespace(ok=True, de_m=0.4, dn_m=-0.1)
        b = VioBody(read_pair=lambda: ("a", "b"), flow_fn=lambda p, c, agl, f, yaw: out,
                    agl_fn=lambda: 200.0, yaw_fn=lambda: 0.0, f_px=1000.0)
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertTrue(bus.of("VioSample")[0][1]["ok"])
        self.assertEqual(b.assess(), (Health.OK, "NONE"))

    def test_no_frames_never_guesses_a_displacement(self):
        b = VioBody(read_pair=lambda: None, flow_fn=lambda *a: None, agl_fn=lambda: 200.0,
                    yaw_fn=lambda: 0.0, f_px=1000.0)
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        b.step(0)
        msg = bus.of("VioSample")[0][1]
        self.assertFalse(msg["ok"])
        self.assertEqual((msg["de_m"], msg["dn_m"]), (0.0, 0.0))
        self.assertEqual(b.assess(), (Health.DEGRADED, "NO_INPUT"))


class TestVps(unittest.TestCase):
    def good(self):
        return MatchResult(inliers=60, total=80, scale=1.0, rotation_deg=0.5, skew=0.05,
                           shift_e_m=0.0, shift_n_m=0.0, sigma_m=3.0)

    def test_verified_match_is_accepted(self):
        b = VpsBody(matcher=lambda e, n, s: (self.good(), e + 1.0, n), agl_fn=lambda: 300.0,
                    grazing_fn=lambda: 60.0)
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertTrue(bus.of("VpsFix")[0][1]["accepted"])
        self.assertEqual(b.accepted, 1)

    def test_outside_band_is_off_not_fused(self):
        b = VpsBody(matcher=lambda e, n, s: None, agl_fn=lambda: 50.0, grazing_fn=lambda: 60.0)
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertEqual(b.assess(), (Health.OFF, "ENVELOPE"))
        self.assertEqual(bus.of("VpsFix"), [])

    def test_wrong_fix_far_from_prior_is_rejected(self):
        b = VpsBody(matcher=lambda e, n, s: (self.good(), e + 5000.0, n), agl_fn=lambda: 300.0,
                    grazing_fn=lambda: 60.0)
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertFalse(bus.of("VpsFix")[0][1]["accepted"])
        self.assertEqual(bus.of("VpsFix")[0][1]["reason"], "WRONG_FIX_RISK")


class TestWebView(unittest.TestCase):
    def test_starts_serves_and_stops_cleanly_on_loopback(self):
        b = WebViewBody(port=0, host="127.0.0.1", enabled=False)
        bus = FakeBus([{"type": "Heartbeat", "service": "fusion", "health": "OK", "reason": "NONE"}])
        b.attach(bus)
        b.setup()
        b.step(0)
        self.assertEqual(b.state["fusion"]["health"], "OK")
        b.teardown()
        self.assertFalse(b.thread.is_alive())

    def test_non_local_bind_without_enable_and_token_is_refused(self):
        b = WebViewBody(port=0, host="0.0.0.0", enabled=False, token=None)
        with self.assertRaises(ConfigError):
            b.attach(FakeBus())
            b.setup()


if __name__ == "__main__":
    unittest.main()

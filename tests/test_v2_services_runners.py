"""Unit tests of the ten Stage B service bodies (capture, imu, flight_memory, recorder, supervisor, gcs_status, map,
vio, vps, web_view) without SITL and without sockets: a FakeBus replaces the ZeroMQ bus. Each test checks the normal
path, a named degradation, and clean shutdown where the service holds a resource."""
import json
import os
import time
import shutil
import tempfile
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
from services.capture.runner import CaptureBody as _CB  # noqa: E402,F401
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
    def setUp(self):
        from services.common.frame_ring import FrameRing
        self.cam_name = f"vnav-tcap-cam-{os.getpid()}-{time.monotonic_ns() % 10**9}"
        self.out_name = self.cam_name + "-out"
        self.cam = FrameRing(self.cam_name, 8, 8, 8, 1)
        self.cam.open_writer()

    def tearDown(self):
        self.cam.close(unlink=True)

    def body(self, shape=(8, 8, 1)):
        b = CaptureBody(self.cam_name, self.out_name, shape)
        return b

    def test_good_frames_are_forwarded_usable_and_published(self):
        import numpy as np
        b = self.body()
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        for i in range(5):
            seq, ep, t = self.cam.write(np.full((8, 8, 1), 120, np.uint8), t_ns=time.monotonic_ns())
            bus.inbox.append({"type": "CameraFrame", "seq": seq, "epoch": ep})
        b.step(time.monotonic_ns())
        ready = bus.of("FrameReady")
        self.assertEqual(len(ready), 5)
        self.assertTrue(all(m[1]["usable"] for m in ready))
        self.assertEqual(b.assess()[0], Health.OK)
        b.teardown()

    def test_overwritten_camera_frame_is_reported_not_forwarded(self):
        import numpy as np
        b = self.body()
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        first = self.cam.write(np.full((8, 8, 1), 120, np.uint8), t_ns=time.monotonic_ns())
        for i in range(12):
            self.cam.write(np.full((8, 8, 1), 120, np.uint8), t_ns=time.monotonic_ns())
        bus.inbox.append({"type": "CameraFrame", "seq": first[0], "epoch": first[1]})
        b.step(time.monotonic_ns())
        m = bus.of("FrameReady")[0]
        self.assertFalse(m[1]["usable"])
        self.assertEqual(m[3], "OVERWRITTEN")
        b.teardown()

    def test_missing_camera_fails_setup_by_name(self):
        b = CaptureBody("vnav-does-not-exist-xyz", self.out_name, (8, 8, 1))
        b.cam_wait_s = 0.2
        with self.assertRaises(FileNotFoundError):
            b.setup()

    def test_no_frames_is_lost(self):
        b = self.body()
        b.attach(FakeBus())
        b.setup()
        self.assertEqual(b.assess(), (Health.LOST, "NO_INPUT"))
        b.teardown()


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
    def setUp(self):
        from services.common.frame_ring import FrameRing
        self.name = f"vnav-tvio-{os.getpid()}-{time.monotonic_ns() % 10**9}"
        self.ring = FrameRing(self.name, 8, 8, 8, 1)
        self.ring.open_writer()

    def tearDown(self):
        self.ring.close(unlink=True)

    def test_flow_published_for_consecutive_usable_frames(self):
        import numpy as np
        out = SimpleNamespace(ok=True, de_m=0.4, dn_m=-0.1, features=40, health="OK", reason="NONE")
        b = VioBody(self.name, (8, 8, 1), f_px=1000.0, flow_fn=lambda p, c, agl, f, yaw: out)
        bus = FakeBus([{"type": "SimState", "agl_m": 200.0, "yaw_rad": 0.0}])
        b.attach(bus)
        b.setup()
        for i in range(3):
            seq, ep, t = self.ring.write(np.full((8, 8, 1), 50 + i, np.uint8), t_ns=time.monotonic_ns())
            bus.inbox.append({"type": "FrameReady", "usable": True, "seq": seq, "epoch": ep, "t_ns": t})
        b.step(time.monotonic_ns())
        samples = bus.of("VioSample")
        # the first frame has no pair yet: an explicit ok=False sample, never a guessed displacement
        self.assertEqual(len(samples), 3)
        self.assertFalse(samples[0][1]["ok"])
        self.assertTrue(samples[1][1]["ok"])
        self.assertEqual(b.assess()[0], Health.OK)
        b.teardown()

    def test_no_agl_never_guesses_a_displacement(self):
        import numpy as np
        b = VioBody(self.name, (8, 8, 1), f_px=1000.0, flow_fn=lambda *a: None)
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        for i in range(2):
            seq, ep, t = self.ring.write(np.full((8, 8, 1), 50, np.uint8), t_ns=time.monotonic_ns())
            bus.inbox.append({"type": "FrameReady", "usable": True, "seq": seq, "epoch": ep, "t_ns": t})
        b.step(time.monotonic_ns())
        for m in bus.of("VioSample"):
            self.assertFalse(m[1]["ok"])
            self.assertEqual((m[1]["de_m"], m[1]["dn_m"]), (0.0, 0.0))
        b.teardown()


class TestVps(unittest.TestCase):
    def setUp(self):
        from services.common.frame_ring import FrameRing
        self.name = f"vnav-tvps-{os.getpid()}-{time.monotonic_ns() % 10**9}"
        self.ring = FrameRing(self.name, 8, 8, 8, 1)
        self.ring.open_writer()

    def tearDown(self):
        self.ring.close(unlink=True)

    def good(self):
        return MatchResult(inliers=60, total=80, scale=1.0, rotation_deg=0.5, skew=0.05,
                           shift_e_m=0.0, shift_n_m=0.0, sigma_m=3.0)

    def frame_msg(self, v=50):
        import numpy as np
        seq, ep, t = self.ring.write(np.full((8, 8, 1), v, np.uint8), t_ns=time.monotonic_ns())
        return {"type": "FrameReady", "usable": True, "seq": seq, "epoch": ep, "t_ns": t}

    def test_verified_match_is_accepted(self):
        b = VpsBody(self.name, (8, 8, 1), matcher=lambda img, e, n, s, agl: (self.good(), e + 1.0, n))
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                       {"type": "SimState", "agl_m": 300.0, "grazing_deg": 60.0}, {"type": "MapState", "ok": True, "package_id": "p"}, self.frame_msg()])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertTrue(bus.of("VpsFix")[0][1]["accepted"])
        self.assertEqual(b.accepted, 1)
        b.teardown()

    def test_no_matching_before_the_map_service_confirms_the_package(self):
        calls = []
        b = VpsBody(self.name, (8, 8, 1), matcher=lambda *a: calls.append(a))
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                       {"type": "SimState", "agl_m": 300.0, "grazing_deg": 60.0}, self.frame_msg()])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(calls, [])
        self.assertEqual(b.assess(), (Health.DEGRADED, "NO_INPUT"))
        b.teardown()

    def test_a_rejected_fix_is_degraded_with_its_reason_never_ok(self):
        from services.common.health import Status
        b = VpsBody(self.name, (8, 8, 1), matcher=lambda img, e, n, s, agl: None)
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                       {"type": "SimState", "agl_m": 300.0, "grazing_deg": 60.0},
                       {"type": "MapState", "ok": True, "package_id": "p"}, self.frame_msg()])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        health, reason = b.assess()
        self.assertEqual((health, reason), (Health.DEGRADED, "NO_MATCH"))
        Status("vps", health, reason)                  # must construct: OK with a reason would raise
        b.teardown()

    def test_outside_band_is_off_and_no_frame_is_matched(self):
        calls = []
        b = VpsBody(self.name, (8, 8, 1), matcher=lambda *a: calls.append(a))
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                       {"type": "SimState", "agl_m": 50.0, "grazing_deg": 60.0}, {"type": "MapState", "ok": True, "package_id": "p"}, self.frame_msg()])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertEqual(b.assess(), (Health.OFF, "ENVELOPE"))
        self.assertEqual(calls, [])
        b.teardown()

    def test_wrong_fix_far_from_prior_is_rejected(self):
        b = VpsBody(self.name, (8, 8, 1), matcher=lambda img, e, n, s, agl: (self.good(), e + 5000.0, n))
        bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                       {"type": "SimState", "agl_m": 300.0, "grazing_deg": 60.0}, {"type": "MapState", "ok": True, "package_id": "p"}, self.frame_msg()])
        b.attach(bus)
        b.setup()
        b.step(time.monotonic_ns())
        self.assertFalse(bus.of("VpsFix")[0][1]["accepted"])
        self.assertEqual(bus.of("VpsFix")[0][1]["reason"], "WRONG_FIX_RISK")
        b.teardown()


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


class TestNadirGrazing(unittest.TestCase):
    """Regression (S2h, 28 Nov 2026): the vps passed grazing 0 deg to verify(), which rejects anything below 25 deg, so every
    verified match was NO_MATCH. The nadir camera profile is 90 deg. This test fails if the value passed to verify() changes."""

    def test_the_gate_gets_ninety_degrees_for_the_nadir_camera(self):
        import services.vps.runner as vr
        seen = []
        real = vr.verify

        def spy(m, agl, grazing, *a, **k):
            seen.append(grazing)
            return real(m, agl, grazing, *a, **k)

        vr.verify = spy
        try:
            tests = TestVps()
            tests.setUp()
            b = VpsBody(tests.name, (8, 8, 1), matcher=lambda img, e, n, s, agl: (tests.good(), e + 1.0, n))
            bus = FakeBus([{"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 20.0},
                           {"type": "MapState", "ok": True, "package_id": "p"},
                           {"type": "FcState", "agl_m": 300.0}, tests.frame_msg()])
            b.attach(bus)
            b.setup()
            b.step(time.monotonic_ns())
            tests.tearDown()
            self.assertEqual(seen, [90.0])
            self.assertTrue(bus.of("VpsFix")[0][1]["accepted"])
        finally:
            vr.verify = real

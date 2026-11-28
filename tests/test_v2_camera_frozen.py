"""CAMERA_FROZEN (SR-41, F23; Session 3's camera-stall finding, 28 Nov 2026). A frozen camera repeats its content. VIO that
reads repeated frames as zero motion reports a valid stationary vehicle while the vehicle moves. A frozen frame must be
unusable with reason CAMERA_FROZEN (so VIO reports not OK), and the BIT must name it. Real sensor noise makes frames differ."""
import os, sys, time, unittest
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.capture.core import FROZEN_WINDOW, FrozenDetector  # noqa: E402


def noisy(rng, shape=(8, 8, 1)):
    base = rng.integers(60, 190, shape).astype(int)
    return np.clip(base + rng.integers(-3, 4, shape), 0, 255).astype(np.uint8)


class TestFrozenDetector(unittest.TestCase):
    def test_bit_identical_repeat_is_frozen_at_once_whatever_the_speed(self):
        d = FrozenDetector()
        img = noisy(np.random.default_rng(1))
        self.assertFalse(d.feed(img, speed_mps=0.0))
        self.assertTrue(d.feed(img, speed_mps=0.0))          # second identical frame, vehicle still: frozen at once

    def test_near_identical_while_still_is_not_a_camera_fault(self):
        """The noise floor: near-identical frames with no motion evidence are not a fault (the gate, for below-floor noise)."""
        d = FrozenDetector()
        rng = np.random.default_rng(5)
        base = noisy(rng)
        flags = [d.feed(base + rng.integers(0, 2, base.shape).astype(np.uint8), speed_mps=0.0) for _ in range(FROZEN_WINDOW + 5)]
        self.assertFalse(any(flags))

    def test_near_identical_while_moving_is_frozen_after_the_window(self):
        d = FrozenDetector()
        base = noisy(np.random.default_rng(6))
        flags = [d.feed(base + (i % 2), speed_mps=5.0) for i in range(FROZEN_WINDOW + 5)]
        self.assertTrue(flags[-1])

    def test_unknown_speed_counts_as_moving(self):
        d = FrozenDetector()
        base = noisy(np.random.default_rng(7))
        flags = [d.feed(base + (i % 2), speed_mps=None) for i in range(FROZEN_WINDOW + 5)]
        self.assertTrue(flags[-1])

    def test_moving_noisy_frames_are_never_frozen(self):
        rng = np.random.default_rng(2)
        d = FrozenDetector()
        self.assertFalse(any(d.feed(noisy(rng), speed_mps=8.0) for _ in range(200)))

    def test_recovery_clears_the_flag(self):
        rng = np.random.default_rng(3)
        d = FrozenDetector()
        img = noisy(rng)
        for _ in range(3):
            d.feed(img, speed_mps=8.0)
        self.assertFalse(d.feed(noisy(rng), speed_mps=8.0))


class TestSimulatedSensorNoise(unittest.TestCase):
    """The simulated camera adds noise, so a live (not frozen) static scene is never bit-identical from frame to frame."""

    def test_noise_makes_consecutive_static_frames_differ_above_the_floor(self):
        from sim.v2.world import add_sensor_noise
        rng = np.random.default_rng(9)
        view = np.full((40, 64), 120, np.uint8)
        a = add_sensor_noise(view, rng)
        b = add_sensor_noise(view, rng)
        self.assertFalse(np.array_equal(a, b))
        self.assertGreater(float(np.mean(np.abs(a.astype(float) - b.astype(float)))), 1.0)

    def test_static_noisy_scene_is_not_flagged(self):
        from sim.v2.world import add_sensor_noise
        rng = np.random.default_rng(10)
        view = np.full((40, 64), 120, np.uint8)
        d = FrozenDetector()
        self.assertFalse(any(d.feed(add_sensor_noise(view, rng), speed_mps=0.0) for _ in range(300)))


class TestCaptureRunnerFrozen(unittest.TestCase):
    def setUp(self):
        from services.common.frame_ring import FrameRing
        self.name = f"vnav-frozen-cam-{os.getpid()}-{time.monotonic_ns() % 10**9}"
        self.cam = FrameRing(self.name, 8, 8, 8, 1)
        self.cam.open_writer()

    def tearDown(self):
        self.cam.close(unlink=True)

    def test_frozen_frames_are_never_usable_and_carry_the_reason(self):
        from services.capture.runner import CaptureBody
        from tests.test_v2_services_runners import FakeBus
        b = CaptureBody(self.name, self.name + "-out", (8, 8, 1))
        bus = FakeBus()
        b.attach(bus)
        b.setup()
        img = noisy(np.random.default_rng(4))
        for _ in range(FROZEN_WINDOW + 3):
            seq, ep, _t = self.cam.write(img, t_ns=time.monotonic_ns())
            bus.inbox.append({"type": "CameraFrame", "seq": seq, "epoch": ep})
        b.step(time.monotonic_ns())
        ready = bus.of("FrameReady")
        self.assertTrue(ready[0][1]["usable"])                      # the first frames are fine
        last = ready[-1]
        self.assertFalse(last[1]["usable"])
        self.assertEqual(last[3], "CAMERA_FROZEN")
        b.teardown()


if __name__ == "__main__":
    unittest.main()


class TestSimCameraFreezeFault(unittest.TestCase):
    """The simulated camera's freeze fault repeats its last view between the freeze window, and renders again after it."""

    def test_frames_repeat_inside_the_window_and_recover_after_it(self):
        import types
        import sim.v2.split.sim_camera as sc
        renders = []

        def fake_render(world, e, n, agl, f, size=None, **kw):
            renders.append((e, n))
            return np.full(size, len(renders) % 200 + 20, np.uint8)

        sc_render, sc.render_view = sc.render_view, fake_render
        try:
            body = sc.SimCameraBody.__new__(sc.SimCameraBody)
            body.freeze_from_s, body.freeze_until_s = 10.0, 20.0
            body._last_view = None
            body._noise_rng = np.random.default_rng(1)
            body.world = None
            writes = []
            body.ring = types.SimpleNamespace(write=lambda v, t_ns: (writes.append(v.copy()) or (len(writes), 0, t_ns)))
            body.frames = 0
            body.publish = lambda *a, **k: None
            msgs = []
            for t in (1.0, 9.0, 12.0, 15.0, 25.0):
                msgs.append({"type": "SimTruth", "agl": 150.0, "e": t * 3.0, "n": 0.0, "t_s": t})
            body.receive = lambda timeout_ms=0: msgs.pop(0) if msgs else None
            body.step(0)
        finally:
            sc.render_view = sc_render
        self.assertEqual(len(writes), 5)
        self.assertEqual(len(renders), 3)                      # rendered at 1, 9 and 25; frozen at 12 and 15
        self.assertTrue(np.array_equal(writes[2], writes[1]))  # frozen frames repeat the last view
        self.assertTrue(np.array_equal(writes[3], writes[1]))
        self.assertFalse(np.array_equal(writes[4], writes[3]))  # recovered

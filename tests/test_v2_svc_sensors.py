"""Capture and IMU checker tests: drops, duplicates, clock jumps, rate, saturation, non-finite values."""
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.capture.core import CaptureChecker, CaptureParams  # noqa: E402
from services.imu.core import ImuChecker, ImuParams  # noqa: E402

DT = int(1e9 / 60)


class TestCapture(unittest.TestCase):
    def test_clean_stream_is_ok(self):
        c = CaptureChecker(CaptureParams())
        for i in range(10):
            v = c.check(i, i * DT, mean_grey=120.0, sharpness=10.0)
        self.assertEqual((v.usable, v.health, v.reason), (True, "OK", "NONE"))

    def test_gap_counts_dropped_frames(self):
        c = CaptureChecker(CaptureParams(max_gap_frames=2))
        c.check(0, 0)
        v = c.check(4, 4 * DT)
        self.assertEqual(v.gap, 3)
        self.assertEqual(v.reason, "SEQ_GAP")
        self.assertEqual(c.dropped, 3)

    def test_small_gap_is_tolerated(self):
        c = CaptureChecker(CaptureParams(max_gap_frames=2))
        c.check(0, 0)
        v = c.check(2, 2 * DT)
        self.assertEqual(v.reason, "NONE")
        self.assertTrue(v.usable)

    def test_duplicate_frame_rejected(self):
        c = CaptureChecker(CaptureParams())
        c.check(5, 5 * DT)
        self.assertEqual(c.check(5, 5 * DT).reason, "DUPLICATE")

    def test_backwards_time_is_clock_jump(self):
        c = CaptureChecker(CaptureParams())
        c.check(1, 10 * DT)
        v = c.check(2, 5 * DT)
        self.assertEqual((v.health, v.reason), ("LOST", "CLOCK_JUMP"))

    def test_slow_frames_flag_rate_low(self):
        c = CaptureChecker(CaptureParams(nominal_fps=60.0, min_fps_ratio=0.8))
        c.check(0, 0)
        v = c.check(1, int(1e9 / 30))   # 30 fps interval
        self.assertEqual(v.reason, "RATE_LOW")

    def test_saturated_and_dark_frames_unusable(self):
        c = CaptureChecker(CaptureParams(bright_max=247, bright_min=8))
        self.assertEqual(c.check(0, 0, mean_grey=250).reason, "SATURATED")
        c2 = CaptureChecker(CaptureParams(bright_min=8))
        self.assertEqual(c2.check(0, 0, mean_grey=3).reason, "BLUR")

    def test_stale_detection(self):
        c = CaptureChecker(CaptureParams(stale_s=0.5))
        self.assertTrue(c.stale(0))
        c.check(0, 0)
        self.assertFalse(c.stale(int(0.2e9)))
        self.assertTrue(c.stale(int(0.9e9)))


class TestImu(unittest.TestCase):
    def test_clean_sample_ok(self):
        c = ImuChecker(ImuParams())
        self.assertEqual(c.check(0, (0, 0, 9.8), (0, 0, 0)).reason, "NONE")

    def test_non_finite_rejected(self):
        c = ImuChecker(ImuParams())
        v = c.check(0, (float("nan"), 0, 9.8), (0, 0, 0))
        self.assertFalse(v.usable)
        self.assertEqual(c.bad_values, 1)

    def test_duplicate_timestamp_rejected(self):
        c = ImuChecker(ImuParams())
        c.check(1000, (0, 0, 9.8), (0, 0, 0))
        self.assertEqual(c.check(1000, (0, 0, 9.8), (0, 0, 0)).reason, "DUPLICATE")
        self.assertEqual(c.dupes, 1)

    def test_backwards_time_is_clock_jump(self):
        c = ImuChecker(ImuParams())
        c.check(5000, (0, 0, 9.8), (0, 0, 0))
        self.assertEqual(c.check(4000, (0, 0, 9.8), (0, 0, 0)).reason, "CLOCK_JUMP")

    def test_saturation_is_flagged_but_usable_with_degraded_health(self):
        c = ImuChecker(ImuParams(gyro_range_radps=34.9))
        v = c.check(0, (0, 0, 9.8), (40.0, 0, 0))
        self.assertEqual((v.health, v.reason), ("DEGRADED", "SATURATED"))
        self.assertEqual(c.saturated, 1)

    def test_rate_low_when_gap_too_long(self):
        c = ImuChecker(ImuParams(nominal_hz=200.0, min_rate_ratio=0.8))
        c.check(0, (0, 0, 9.8), (0, 0, 0))
        self.assertEqual(c.check(int(0.05e9), (0, 0, 9.8), (0, 0, 0)).reason, "RATE_LOW")


if __name__ == "__main__":
    unittest.main()

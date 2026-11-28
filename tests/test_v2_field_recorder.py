"""Field recording mode (Session 1, 28 Nov 2026): lossless frames with their timestamps, one clock, and the post-landing quality check.
SITL test only: synthetic streams with the SITL-like rates; the real sensor rates are measured on the Jetson."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.field_recorder.core import FieldRecorder, quality_check  # noqa: E402


def record(root, imu_hz=200.0, frame_skip=None, sync_drift_ms=0.0, n_frames=30):
    rec = FieldRecorder(root)
    for k in range(n_frames):
        if frame_skip and k == frame_skip:
            continue                                   # drop frames: a gap in the frame numbers
        img = (np.arange(400 * 640).reshape(400, 640) % 251).astype(np.uint8)
        rec.frame(img, sensor_t_ns=int(k * 1e8), exposure_us=1500.0, frame_no=k)
    for k in range(int(imu_hz * 3)):
        rec.sample("imu", int(k * 1e9 / imu_hz), accel=[0.0, 0.0, 9.8])
    for k in range(15):
        rec.sample("gps", int(k * 2e8), lat=-35.36, lon=149.16, fix=3)
        rec.sample("rangefinder", int(k * 2e8), m=120.0)
        rec.sample("timesync", int(k * 2e8), fc_minus_companion_ms=12.0 + sync_drift_ms * k / 14.0)
    rec.close()


class TestFieldRecorder(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="vnav-field-")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_clean_recording_passes_and_frames_are_lossless(self):
        d = os.path.join(self.root, "clean")
        record(d)
        rep = quality_check(d)
        self.assertTrue(rep["pass"], rep)
        f = np.load(os.path.join(d, "frames", "00000000.npy"))
        self.assertEqual(f.dtype, np.uint8)
        self.assertEqual(f.shape, (400, 640))
        idx = [json.loads(line) for line in open(os.path.join(d, "frames.jsonl"))]
        self.assertEqual(idx[3]["sensor_t_ns"], 3 * int(1e8))
        self.assertEqual(idx[3]["exposure_us"], 1500.0)

    def test_slow_imu_fails_the_200_hz_check(self):
        d = os.path.join(self.root, "slow")
        record(d, imu_hz=100.0)
        self.assertFalse(quality_check(d)["pass"])

    def test_frame_gap_is_reported(self):
        d = os.path.join(self.root, "gap")
        record(d, frame_skip=5, n_frames=12)
        rep = quality_check(d)
        self.assertEqual(rep["frame_gap_max"], 1)
        self.assertTrue(rep["pass"])                   # a one-frame gap is within the limit
        d2 = os.path.join(self.root, "gap2")
        rec = FieldRecorder(d2)
        for k in range(10):
            if k in (3, 4, 5, 6):
                continue                               # a four-frame gap: over the limit
            rec.frame(np.zeros((4, 4), np.uint8), sensor_t_ns=k, frame_no=k)
        rec.close()
        rep2 = quality_check(d2)
        self.assertGreater(rep2["frame_gaps_over_limit"], 0)
        self.assertFalse(rep2["pass"])

    def test_time_sync_drift_fails(self):
        d = os.path.join(self.root, "drift")
        record(d, sync_drift_ms=20.0)
        rep = quality_check(d)
        self.assertGreater(rep["timesync_spread_ms"], 5.0)
        self.assertFalse(rep["pass"])


if __name__ == "__main__":
    unittest.main()

"""The TensorRT backend must report itself unavailable on the VPS (no tensorrt / cuda-python), not crash."""
import os
import sys
import unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from services.vps.backends import BackendUnavailable, pick_backend  # noqa: E402


class TestTrtUnavailable(unittest.TestCase):
    def test_raises_backend_unavailable_on_vps(self):
        from services.vps.trt_aliked import AlikedLightGlueTrt
        with self.assertRaises(BackendUnavailable):
            AlikedLightGlueTrt("/nonexistent")

    def test_pick_backend_falls_back_to_sift(self):
        b = pick_backend(["tensorrt", "sift"], "/nonexistent")
        self.assertEqual(b.name, "sift")


if __name__ == "__main__":
    unittest.main()

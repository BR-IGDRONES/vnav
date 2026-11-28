"""The default VPS matcher is SIFT (Session 1 rule, 28 Nov 2026). The optional backends from the algorithm branch (ONNX,
TensorRT) are reachable only through an explicit choice, never by default."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.backends import SiftBackend, pick_backend  # noqa: E402
from services.vps.matcher import SiftTileMatcher  # noqa: E402


class TestDefaultMatcher(unittest.TestCase):
    def test_tile_matcher_default_backend_is_sift(self):
        m = SiftTileMatcher(tiles=None, f_px=933.3)
        self.assertIsInstance(m.backend, SiftBackend)

    def test_pick_backend_falls_back_to_sift_without_a_model(self):
        self.assertIsInstance(pick_backend(["tensorrt", "onnx"], model_dir=None), SiftBackend)

    def test_pick_backend_sift_is_first_by_default_order(self):
        self.assertIsInstance(pick_backend(["sift"]), SiftBackend)


if __name__ == "__main__":
    unittest.main()

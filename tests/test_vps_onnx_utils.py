"""Unit tests for the numpy parts of the ALIKED+LightGlue ONNX matcher (runtime venv: no torch needed).
The model-dependent test is skipped when the weights are not present (they are not in git)."""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from services.vps import onnx_aliked as oa  # noqa: E402


class TestSelectKeypoints(unittest.TestCase):
    def test_peaks_are_selected_with_subpixel_offset(self):
        s = np.zeros((60, 60), np.float32)
        s[20, 30] = 1.0   # (y, x)
        s[40, 10] = 0.9
        k = oa.select_keypoints(s, n=2)
        self.assertEqual(k.shape, (2, 2))
        self.assertTrue(np.allclose(k[0], [30, 20], atol=0.5))
        self.assertTrue(np.allclose(k[1], [10, 40], atol=0.5))

    def test_nms_suppresses_neighbours_within_radius(self):
        s = np.zeros((20, 20), np.float32)
        s[10, 10] = 1.0
        s[10, 11] = 0.9        # inside radius 2: suppressed
        nms = oa.simple_nms(s, 2)
        self.assertEqual(nms[10, 10], 1.0)
        self.assertEqual(nms[10, 11], 0.0)

    def test_border_removed(self):
        s = np.zeros((30, 30), np.float32)
        s[0, 0] = 1.0
        s[15, 15] = 0.5
        k = oa.select_keypoints(s, n=1)
        self.assertTrue(np.allclose(k[0], [15, 15], atol=0.5))


class TestFilterMatches(unittest.TestCase):
    def test_mutual_best_only(self):
        # 3x3 assignment with dustbin row/col; rows 0 and 1 both prefer column 0, only row 0 is mutual
        S = np.full((4, 4), -20.0, np.float32)
        S[0, 0] = 0.0
        S[1, 0] = -0.0
        S[1, 1] = -5.0
        S[2, 2] = 0.0
        i0, i1 = oa.filter_matches(S, th=0.1)
        pairs = set(zip(i0.tolist(), i1.tolist()))
        self.assertIn((0, 0), pairs)
        self.assertIn((2, 2), pairs)
        self.assertNotIn((1, 0), pairs)


class TestModelDependent(unittest.TestCase):
    @unittest.skipUnless(os.path.isfile(os.path.join("/srv/victim/models/vnav-matchers",
                                                     oa.MODEL_FILES["lightglue"])),
                         "ONNX models not present")
    def test_identical_images_match(self):
        from services.vps.onnx_aliked import AlikedLightGlueOnnx
        m = AlikedLightGlueOnnx("/srv/victim/models/vnav-matchers")
        rng = np.random.default_rng(0)
        img = (rng.random((300, 300)) * 255).astype(np.uint8)
        img = np.clip(np.convolve(img.ravel(), np.ones(3) / 3, "same").reshape(300, 300) * 1.0, 0, 255).astype(np.uint8)
        out = m.match(img[50:200, 60:230], img)
        self.assertIsNotNone(out)
        self.assertGreater(out.inliers, 25)


if __name__ == "__main__":
    unittest.main()

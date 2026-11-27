"""VPS verification and matcher tests, and map package checksum/signature/coverage tests."""
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.vps.core import MatchResult, VpsParams, verify, envelope, search_radius  # noqa: E402
from services.vps.backends import SiftBackend, geometry_from_homography, pick_backend  # noqa: E402
from services.map.core import PackageError, verify_package, write_metadata, file_checksums  # noqa: E402

KEY = b"k" * 32


def good_match(**kw):
    base = dict(inliers=60, total=80, scale=1.0, rotation_deg=0.5, skew=0.05, shift_e_m=0, shift_n_m=0, sigma_m=1)
    base.update(kw)
    return MatchResult(**base)


class TestVerify(unittest.TestCase):
    def setUp(self):
        self.p = VpsParams()

    def v(self, m=None, agl=300.0, graze=45.0, pe=0.0, pn=0.0, ps=5.0, fe=1.0, fn=1.0):
        return verify(m or good_match(), agl, graze, pe, pn, ps, fe, fn, self.p)

    def test_good_fix_accepted(self):
        self.assertTrue(self.v().accepted)

    def test_outside_envelope_is_off_not_wrong(self):
        r = self.v(agl=50.0)
        self.assertEqual((r.health, r.reason), ("OFF", "ENVELOPE"))

    def test_too_few_inliers_rejected(self):
        self.assertEqual(self.v(m=good_match(inliers=5)).reason, "NO_MATCH")

    def test_bad_homography_rejected(self):
        self.assertEqual(self.v(m=good_match(scale=1.6)).reason, "NO_MATCH")
        self.assertEqual(self.v(m=good_match(rotation_deg=30)).reason, "NO_MATCH")

    def test_grazing_rejected(self):
        self.assertEqual(self.v(graze=5.0).reason, "NO_MATCH")

    def test_fix_far_from_prior_is_wrong_fix_risk(self):
        self.assertEqual(self.v(fe=500.0, fn=500.0, ps=2.0).reason, "WRONG_FIX_RISK")

    def test_non_finite_rejected(self):
        self.assertFalse(self.v(m=good_match(scale=float("nan"))).accepted)

    def test_envelope_bounds_inclusive(self):
        self.assertIsNone(envelope(self.p.band_min_agl_m, self.p))
        self.assertIsNotNone(envelope(self.p.band_max_agl_m + 1, self.p))

    def test_search_radius_clamped(self):
        self.assertEqual(search_radius(0.0, 0.0, self.p), 10.0)
        self.assertEqual(search_radius(1e6, 1e6, self.p), 2000.0)


class TestSiftBackend(unittest.TestCase):
    def test_recovers_known_shift_on_textured_map(self):
        rng = np.random.default_rng(4)
        world = (rng.random((600, 600)) * 255).astype(np.uint8)
        import cv2
        world = cv2.GaussianBlur(world, (3, 3), 0.8)
        window = world[100:500, 100:500]
        query = world[160:400, 180:420]          # query is a sub-window of the window
        b = SiftBackend()
        res = b.match(query, window)
        self.assertIsNotNone(res)
        self.assertGreater(res.inliers, 25)
        # query origin (0,0) maps to window pixel (80,60): query (0,0)->window (80,60)
        pt = res.H @ np.array([0.0, 0.0, 1.0])
        pt = pt[:2] / pt[2]
        self.assertLess(abs(pt[0] - 80) + abs(pt[1] - 60), 6.0)

    def test_no_texture_returns_none(self):
        flat = np.full((200, 200), 128, np.uint8)
        self.assertIsNone(SiftBackend().match(flat, flat))

    def test_geometry_identity(self):
        g = geometry_from_homography(np.eye(3), 1.0, 0.5)
        self.assertAlmostEqual(g["scale"], 1.0)
        self.assertAlmostEqual(g["rotation_deg"], 0.0)

    def test_pick_backend_falls_back_to_sift(self):
        self.assertEqual(pick_backend(["onnx", "tensorrt"], model_dir=None).name, "sift")


class TestMapPackage(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "tiles"))
        with open(os.path.join(self.d, "tiles", "t0.png"), "wb") as f:
            f.write(b"tile-bytes")
        self.meta = {"format": "2.0", "name": "test", "version": "1.0.0", "bounds":
                     {"e_min": 0.0, "e_max": 5000.0, "n_min": 0.0, "n_max": 5000.0},
                     "files": file_checksums(self.d), "licence_notices": ["Copernicus Sentinel data 2026"]}
        write_metadata(self.d, self.meta, KEY)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_valid_package_verifies(self):
        m = verify_package(self.d, KEY)
        self.assertEqual(m["version"], "1.0.0")

    def test_wrong_key_rejected(self):
        with self.assertRaises(PackageError) as c:
            verify_package(self.d, b"x" * 32)
        self.assertEqual(str(c.exception), "CHECKSUM")

    def test_altered_tile_rejected(self):
        with open(os.path.join(self.d, "tiles", "t0.png"), "ab") as f:
            f.write(b"!")
        with self.assertRaises(PackageError):
            verify_package(self.d, KEY)

    def test_added_file_rejected(self):
        with open(os.path.join(self.d, "tiles", "extra.png"), "wb") as f:
            f.write(b"x")
        with self.assertRaises(PackageError):
            verify_package(self.d, KEY)

    def test_route_outside_coverage_is_no_go(self):
        with self.assertRaises(PackageError) as c:
            verify_package(self.d, KEY, route_en=[(100.0, 100.0), (4900.0, 100.0)], margin_m=500.0)
        self.assertEqual(str(c.exception), "COVERAGE")

    def test_route_inside_coverage_passes(self):
        verify_package(self.d, KEY, route_en=[(1000.0, 1000.0), (2000.0, 2000.0)], margin_m=500.0)

    def test_missing_metadata(self):
        os.remove(os.path.join(self.d, "metadata.json"))
        with self.assertRaises(PackageError):
            verify_package(self.d, KEY)


if __name__ == "__main__":
    unittest.main()

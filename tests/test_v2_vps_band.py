"""VPS altitude band: derived from the map's pixel size (product rule), with the reference default and an explicit override."""
import os
import sys
import unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.core import BAND_MIN_PER_GSD, VpsParams, band_for_map  # noqa: E402
from services.vps.__main__ import band_params  # noqa: E402


class TestVpsBand(unittest.TestCase):
    def test_reference_map_reproduces_the_reference_band(self):
        lo, hi = band_for_map(0.5, 933.3)
        self.assertAlmostEqual(lo, 145.8, places=1)
        self.assertAlmostEqual(hi, 466.7, delta=0.1)

    def test_ten_metre_map_gives_three_to_nine_km(self):
        lo, hi = band_for_map(10.0, 933.3)
        self.assertAlmostEqual(lo, 2916.0, places=0)
        self.assertAlmostEqual(hi, 9333.0, places=0)

    def test_default_is_the_reference_band_unchanged(self):
        p = band_params("reference", 0.3, 933.3)
        self.assertEqual((p.band_min_agl_m, p.band_max_agl_m), (VpsParams().band_min_agl_m, VpsParams().band_max_agl_m))

    def test_auto_follows_the_map(self):
        p = band_params("auto", 0.3, 933.3)
        self.assertAlmostEqual(p.band_max_agl_m, 0.3 * 933.3, places=3)
        self.assertAlmostEqual(p.band_min_agl_m, BAND_MIN_PER_GSD * 0.3, places=3)

    def test_explicit_override_and_refusals(self):
        p = band_params("100,200", 0.3, 933.3)
        self.assertEqual((p.band_min_agl_m, p.band_max_agl_m), (100.0, 200.0))
        with self.assertRaises(ValueError):
            band_params("200,100", 0.3, 933.3)
        with self.assertRaises(ValueError):
            band_for_map(0.0, 933.3)


if __name__ == "__main__":
    unittest.main()

"""VPS map-window sizing (Session 3, 28 Nov 2026): the window covers the camera footprint at the current AGL plus 6 sigma of the
prior. The 160 m reference window is unchanged; at 3 km the window covers the footprint (zero acceptance was a window that was too
small)."""
import os, sys, unittest
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.matcher import SiftTileMatcher, WINDOW_CAP_M  # noqa: E402


class _Tiles:
    mpp = 0.5


def _old(sigma):
    return min(max(3.0 * max(sigma, 1.0) + 109.0, 60.0), 400.0)


class TestWindowSizing(unittest.TestCase):
    def setUp(self):
        self.m = SiftTileMatcher(_Tiles(), f_px=933.3)

    def test_reference_altitude_keeps_the_old_window_exactly(self):
        """Measured in the reference run (d25_n7, AGL above 145 m): sigma_h_m 0.88 to 2.27 m. The footprint term takes over at
        160 m only above sigma of about 18 m (54.9 + 6 sigma > 3 sigma + 109), so the reference window is unchanged."""
        for sigma in (0.88, 0.99, 1.0, 2.0, 2.27, 10.0, 17.0):
            self.assertEqual(self.m.window_half_m(sigma, 160.0, 640), _old(sigma), sigma)

    def test_window_covers_the_footprint_at_3_km(self):
        half = self.m.window_half_m(3.0, 3000.0, 640)
        footprint_half = 3000.0 * (640 / 2) / 933.3
        self.assertGreaterEqual(half, footprint_half + 6.0 * 3.0)

    def test_old_window_was_smaller_than_the_footprint_at_3_km(self):
        footprint_half = 3000.0 * (640 / 2) / 933.3
        self.assertLess(_old(3.0), footprint_half)            # the cause of zero acceptance

    def test_cap_is_respected(self):
        self.assertLessEqual(self.m.window_half_m(500.0, 100000.0, 640), WINDOW_CAP_M)

    def test_sigma_term_grows_the_window_when_the_prior_is_poor(self):
        self.assertGreater(self.m.window_half_m(40.0, 160.0, 640), self.m.window_half_m(2.0, 160.0, 640))

    def test_call_without_geometry_is_the_old_window(self):
        self.assertEqual(self.m.window_half_m(2.0), _old(2.0))


if __name__ == "__main__":
    unittest.main()


class TestSharedWindowFunction(unittest.TestCase):
    """The reference harness and the VPS body use one function. At 160 m with the reference prior sigma it is the old window."""

    def test_shared_function_matches_the_old_window_at_160_m(self):
        from services.vps.matcher import map_window_half_m
        for sigma in (0.88, 1.0, 2.27, 10.0):
            self.assertEqual(map_window_half_m(sigma, 160.0, 640, 933.3), _old(sigma), sigma)

    def test_shared_function_covers_the_footprint_at_3_km(self):
        from services.vps.matcher import map_window_half_m
        self.assertGreaterEqual(map_window_half_m(3.0, 3000.0, 640, 933.3), 3000.0 * 320 / 933.3 + 18.0)

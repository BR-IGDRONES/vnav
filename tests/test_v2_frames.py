"""Unit tests for libs/vnav_core/frames.py (v2). Parity with the v1 module src/vnav_geo.py."""
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "libs"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vnav_core import frames as F  # noqa: E402
import vnav_geo as V1  # noqa: E402


class TestFrames(unittest.TestCase):
    def test_ecef_round_trip(self):
        for lat, lon, h in [(0, 0, 0), (-35.363261, 149.165230, 584.0), (28.6, 77.2, 216.0), (60, -150, 3000.0)]:
            x, y, z = F.geodetic_to_ecef(lat, lon, h)
            la, lo, hh = F.ecef_to_geodetic(x, y, z)
            self.assertAlmostEqual(la, lat, places=9)
            self.assertAlmostEqual(lo, lon, places=9)
            self.assertAlmostEqual(hh, h, places=4)

    def test_known_scale_one_degree_latitude_about_111km(self):
        e, n, u = F.LocalENU(0.0, 0.0).to_enu(1.0, 0.0)
        self.assertAlmostEqual(n, 110574.0, delta=50.0)   # meridian degree at the equator
        self.assertAlmostEqual(e, 0.0, places=6)

    def test_enu_round_trip(self):
        origin = F.LocalENU(28.6139, 77.2090, 216.0)
        for e, n, u in [(0, 0, 0), (1500.0, -820.0, 35.0), (-4000.0, 9000.0, 300.0)]:
            lat, lon, h = origin.to_geodetic(e, n, u)
            e2, n2, u2 = origin.to_enu(lat, lon, h)
            self.assertAlmostEqual(e2, e, places=4)
            self.assertAlmostEqual(n2, n, places=4)
            self.assertAlmostEqual(u2, u, places=4)

    def test_parity_with_v1_geo(self):
        """The v2 frames module must agree with the v1 conversion within 1 mm over a 10 km area."""
        lat0, lon0 = -35.363261, 149.165230
        v2 = F.LocalENU(lat0, lon0, 584.0)
        v1 = V1.LocalENU(lat0, lon0, 584.0)
        for dlat, dlon in [(0.05, 0.02), (-0.04, 0.09), (0.1, -0.1)]:
            lat, lon = lat0 + dlat, lon0 + dlon
            e2, n2, u2 = v2.to_enu(lat, lon, 600.0)
            e1, n1, u1 = v1.from_geodetic(lat, lon, 600.0)
            self.assertAlmostEqual(e2, e1, delta=1e-3)
            self.assertAlmostEqual(n2, n1, delta=1e-3)
            self.assertAlmostEqual(u2, u1, delta=1e-3)

    def test_rotations_are_orthonormal(self):
        for R in (F.rot_x(0.3), F.rot_y(-0.7), F.rot_z(2.1)):
            RRt = F.matmul(R, [list(col) for col in zip(*R)])
            for i in range(3):
                for j in range(3):
                    self.assertAlmostEqual(RRt[i][j], 1.0 if i == j else 0.0, places=12)

    def test_wrap_deg(self):
        self.assertAlmostEqual(F.wrap_deg(190), -170.0)
        self.assertAlmostEqual(F.wrap_deg(-190), 170.0)
        self.assertAlmostEqual(F.wrap_deg(0), 0.0)
        self.assertLess(F.wrap_deg(179.999), 180.0)
        self.assertGreaterEqual(F.wrap_deg(-180.0), -180.0)


if __name__ == "__main__":
    unittest.main()

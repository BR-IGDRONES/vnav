import math, os, sys, random, unittest
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_geo as g


class TestGeodetic(unittest.TestCase):
    def test_equator_prime_meridian(self):
        x, y, z = g.geodetic_to_ecef(0, 0, 0)
        self.assertAlmostEqual(x, g.A, places=6); self.assertAlmostEqual(y, 0, places=6); self.assertAlmostEqual(z, 0, places=6)

    def test_north_pole_minor_axis(self):
        x, y, z = g.geodetic_to_ecef(90, 0, 0)
        self.assertAlmostEqual(z, g.B, places=3)            # 6356752.314 m
        self.assertAlmostEqual(g.B, 6356752.314245, places=3)

    def test_round_trip_random_points(self):
        rnd = random.Random(1)
        worst_m = 0.0; worst_deg = 0.0
        for _ in range(500):
            lat = rnd.uniform(-89, 89); lon = rnd.uniform(-180, 180); h = rnd.uniform(-400, 9000)
            x, y, z = g.geodetic_to_ecef(lat, lon, h)
            la, lo, hh = g.ecef_to_geodetic(x, y, z)
            worst_deg = max(worst_deg, abs(la - lat), abs(((lo - lon + 180) % 360) - 180))
            worst_m = max(worst_m, abs(hh - h))
        self.assertLess(worst_deg, 1e-9)   # about 0.1 mm
        self.assertLess(worst_m, 1e-4)


class TestENU(unittest.TestCase):
    def setUp(self):
        self.enu = g.LocalENU(12.9716, 77.5946, 920.0)     # reference origin (arbitrary test point)

    def test_origin_maps_to_zero(self):
        e, n, u = self.enu.from_geodetic(12.9716, 77.5946, 920.0)
        self.assertAlmostEqual(e, 0, places=6); self.assertAlmostEqual(n, 0, places=6); self.assertAlmostEqual(u, 0, places=6)

    def test_north_one_degree_at_equator(self):
        enu = g.LocalENU(0.0, 0.0, 0.0)
        e, n, u = enu.from_geodetic(1.0, 0.0, 0.0)
        self.assertAlmostEqual(e, 0, delta=1e-3)
        self.assertAlmostEqual(n, 110574.4, delta=150)      # meridional arc, 1 deg at equator is about 110.6 km
        # the point lies below the tangent plane at the origin by about d^2 / (2R): a real curvature effect
        d = n
        self.assertAlmostEqual(u, -d * d / (2 * g.A), delta=10.0)   # first-order approximation; higher terms are about 7 m here

    def test_east_one_degree_at_equator(self):
        enu = g.LocalENU(0.0, 0.0, 0.0)
        e, n, u = enu.from_geodetic(0.0, 1.0, 0.0)
        self.assertAlmostEqual(e, 111319.5, delta=50)       # 1 deg at equator is about 111.32 km
        self.assertAlmostEqual(n, 0, delta=1e-3)

    def test_east_one_degree_at_60N_uses_prime_vertical_radius(self):
        enu = g.LocalENU(60.0, 0.0, 0.0)
        e, _, _ = enu.from_geodetic(60.0, 1.0, 0.0)
        phi = math.radians(60.0)
        N = g.A / math.sqrt(1.0 - g.E2 * math.sin(phi) ** 2)       # prime-vertical radius at 60 deg
        self.assertAlmostEqual(e, N * math.cos(phi) * math.radians(1.0), delta=5.0)   # first-order approximation (about 3 m here)

    def test_up_is_height(self):
        e, n, u = self.enu.from_geodetic(12.9716, 77.5946, 1020.0)
        self.assertAlmostEqual(u, 100.0, places=3)
        self.assertAlmostEqual(e, 0, places=3); self.assertAlmostEqual(n, 0, places=3)

    def test_round_trip_within_20km(self):
        rnd = random.Random(2)
        worst = 0.0
        for _ in range(300):
            e = rnd.uniform(-20000, 20000); n = rnd.uniform(-20000, 20000); u = rnd.uniform(-100, 500)
            lat, lon, h = self.enu.to_geodetic(e, n, u)
            e2, n2, u2 = self.enu.from_geodetic(lat, lon, h)
            worst = max(worst, abs(e2 - e), abs(n2 - n), abs(u2 - u))
        self.assertLess(worst, 1e-4)     # 0.1 mm over 20 km

    def test_enu_is_orthonormal(self):
        R = self.enu._R
        for i in range(3):
            for j in range(3):
                dot = sum(R[i][k] * R[j][k] for k in range(3))
                self.assertAlmostEqual(dot, 1.0 if i == j else 0.0, places=12)


if __name__ == "__main__":
    unittest.main()

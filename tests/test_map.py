import os, sys, json, shutil, tempfile, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_map as vm
import vnav_world as vw


class TestMapPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world, _ = vw.make_world(size_px=(1500, 1200), r_m_per_px=0.5, seed=4)     # SYNTHETIC
        cls.frame = vm.MapFrame(12.9716, 77.5946, -375.0, 300.0, 0.5)
        cls.tmp = tempfile.mkdtemp()
        cls.meta = vm.build_package(cls.world, cls.frame, cls.tmp, "SYNTHETIC world (test)", "synthetic, not licensed", True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_tiles_cover_raster_exactly(self):
        raster = vm.load_raster(self.tmp, self.meta)
        self.assertTrue(np.array_equal(raster, self.world))

    def test_metadata_fields(self):
        for k in ("projection", "origin_lat_deg", "metres_per_px", "tiles", "imagery_source", "licence", "synthetic"):
            self.assertIn(k, self.meta)
        self.assertTrue(self.meta["synthetic"])
        self.assertGreater(len(self.meta["tiles"]), 4)

    def test_load_checks_checksums_and_detects_tampering(self):
        meta, frame = vm.load_package(self.tmp)
        self.assertEqual(meta["metres_per_px"], 0.5)
        f = os.path.join(self.tmp, self.meta["tiles"][0]["file"])
        with open(f, "rb") as fh:
            orig = fh.read()
        try:
            with open(f, "wb") as fh:
                fh.write(orig + b"x")
            with self.assertRaises(ValueError):
                vm.load_package(self.tmp)
        finally:
            with open(f, "wb") as fh:
                fh.write(orig)

    def test_pixel_wgs84_round_trip_under_one_pixel(self):
        rng = np.random.default_rng(0)
        worst = 0.0
        for _ in range(200):
            x = rng.uniform(0, 1500); y = rng.uniform(0, 1200)
            lat, lon = self.frame.px_to_wgs84(x, y)
            x2, y2 = self.frame.wgs84_to_px(lat, lon)
            worst = max(worst, float(np.hypot(x2 - x, y2 - y)))
        self.assertLess(worst, 1.0)

    def test_matchability_textured_vs_blank(self):
        blank = np.full_like(self.world, 128)
        route = [(-300.0, -200.0), (0.0, -200.0), (200.0, 100.0)]
        s_tex = vm.score_route(self.world, self.frame, route, footprint_m=60.0)
        s_blank = vm.score_route(blank, self.frame, route, footprint_m=60.0)
        self.assertGreater(s_tex["overall_share_ok"], 0.5)
        self.assertLess(s_blank["overall_share_ok"], 0.05)


if __name__ == "__main__":
    unittest.main()

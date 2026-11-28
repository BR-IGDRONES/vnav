"""Harness options (Session 3 request, 28 Nov 2026): the defaults are the reference constants; the raster world has the same
interface as the synthetic world; a mismatched raster origin is refused."""
import os, shutil, sys, tempfile, unittest, json
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.world import World, render_view  # noqa: E402
from sim.v2.world_raster import RasterWorld  # noqa: E402


class TestDefaultsAreTheReference(unittest.TestCase):
    def test_profile_defaults_are_the_reference_constants(self):
        from sim.v2.live import PROFILES
        self.assertEqual(PROFILES["ov9281-2p8"]["f_px"], 933.3)
        self.assertEqual(PROFILES["ov9281-2p8"]["band"], (145.8, 466.7))

    def test_default_synthetic_map_pixel_is_half_a_metre(self):
        self.assertEqual(World(seed=7, map_r=0.5).r, 0.5)
        self.assertEqual(World(seed=7).r, 0.5)

    def test_ar0234_profiles_need_an_explicit_vps_band(self):
        from sim.v2.live import PROFILES
        self.assertIsNone(PROFILES["ar0234-6"]["band"])
        self.assertAlmostEqual(PROFILES["ar0234-6"]["f_px"], 2000.0)


class TestRasterWorld(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-raster-")
        rng = np.random.default_rng(2)
        cam = (rng.random((300, 400)) * 255).astype(np.uint8)
        mp = (rng.random((150, 200)) * 255).astype(np.uint8)
        np.save(os.path.join(self.d, "cam.npy"), cam)
        np.save(os.path.join(self.d, "map.npy"), mp)
        g = {"pixel_m": 10.0, "x_min": 500000.0, "y_max": 3000000.0}
        json.dump(g, open(os.path.join(self.d, "cam.json"), "w"))
        json.dump(dict(g, pixel_m=20.0), open(os.path.join(self.d, "map.json"), "w"))
        self.cam_npy, self.cam_grid = os.path.join(self.d, "cam.npy"), os.path.join(self.d, "cam.json")
        self.map_npy, self.map_grid = os.path.join(self.d, "map.npy"), os.path.join(self.d, "map.json")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_takeoff_defaults_to_the_centre_and_the_map_pixel_comes_from_its_grid(self):
        w = RasterWorld(self.cam_npy, self.cam_grid, self.map_npy, self.map_grid)
        self.assertEqual((w.E0, w.N_top), (-2000.0, 1500.0))         # the take-off point is the centre (0, 0)
        self.assertEqual(w.r, 20.0)
        self.assertEqual(w.fine_r, 10.0)

    def test_map_window_and_render_work_like_the_synthetic_world(self):
        w = RasterWorld(self.cam_npy, self.cam_grid, self.map_npy, self.map_grid)
        crop, (px, py) = w.map_window(0.0, 0.0, 200.0)
        self.assertEqual(crop.shape[0], crop.shape[1])
        v = render_view(w, 0.0, 0.0, 1000.0, 933.3, size=(120, 160))
        self.assertEqual(v.shape, (120, 160))

    def test_mismatched_origin_is_refused(self):
        bad = os.path.join(self.d, "bad.json")
        json.dump({"pixel_m": 20.0, "x_min": 500100.0, "y_max": 3000000.0}, open(bad, "w"))
        with self.assertRaises(ValueError):
            RasterWorld(self.cam_npy, self.cam_grid, self.map_npy, bad)


if __name__ == "__main__":
    unittest.main()

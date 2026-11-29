"""Tests for the high-fidelity world builder, camera models and conditions (Session 3, offline; no Gazebo needed)."""
import hashlib, json, os, sys, tempfile, unittest
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "sim_worlds"))
import build_world as bw  # noqa: E402
from camera_models import PROFILES, apply_camera  # noqa: E402
import conditions_sim as cs  # noqa: E402


class TestWorld(unittest.TestCase):
    def test_heightmap_size_rule(self):
        self.assertTrue(bw.square_size_ok(513))
        self.assertTrue(bw.square_size_ok(257))
        self.assertFalse(bw.square_size_ok(512))

    def test_build_from_synthetic_inputs(self):
        d = tempfile.mkdtemp()
        dem = np.linspace(100, 150, 600 * 600, dtype=np.float32).reshape(600, 600)
        img = np.full((600, 600), 90, np.uint8)
        np.save(os.path.join(d, "dem.npy"), dem)
        json.dump({"source": "test", "kind": "DSM test"}, open(os.path.join(d, "dem.json"), "w"))
        np.save(os.path.join(d, "img_gray.npy"), img)
        json.dump({"scene": "test", "pixel_m": 10.0, "shape_rows_cols": [600, 600], "x_min": 0, "y_max": 0, "crs": "EPSG:32643"},
                  open(os.path.join(d, "img_grid.json"), "w"))
        out = os.path.join(d, "world")
        man = bw.build(os.path.join(d, "dem.npy"), os.path.join(d, "img_gray.npy"), out, size=257, texture_m=10.0)
        for f, digest in man["files"].items():
            self.assertEqual(hashlib.sha256(open(os.path.join(out, f), "rb").read()).hexdigest(), digest)
        self.assertTrue(man["untested_in_gazebo"])
        sdf_text = open(os.path.join(out, "world.sdf")).read()
        self.assertNotIn("model://", sdf_text)                 # no unresolved includes (Session 1 report)
        self.assertIn('type="directional"', sdf_text)
        import xml.etree.ElementTree as ET
        root = ET.parse(os.path.join(out, "world.sdf")).getroot()
        wld = root.find("world")
        got = {p.get("filename"): p for p in wld.findall("plugin")}
        for fname, pname, _ in bw.STOCK_PLUGINS:
            self.assertIn(fname, got, f"missing system plugin {fname}")
            self.assertEqual(got[fname].get("name"), pname)
        self.assertEqual(got["gz-sim-sensors-system"].findtext("render_engine"), "ogre2")
        self.assertIsNotNone(wld.find("physics"))
        stock = "/srv/victim/src/ardupilot_gazebo/worlds/iris_runway.sdf"
        if os.path.exists(stock):
            st = {p.get("filename") for p in ET.parse(stock).getroot().find("world").findall("plugin")}
            self.assertTrue({f for f, _, _ in bw.STOCK_PLUGINS} <= st)
        self.assertIn("Copernicus", " ".join(man["licence_notices"]))

    def test_refuses_bad_size(self):
        with self.assertRaises(SystemExit):
            bw.build("x.npy", "y.npy", "/tmp/none", size=512)


class TestCamera(unittest.TestCase):
    def test_every_profile_labels_every_assumption(self):
        for name, p in PROFILES.items():
            for key in ("width/height", "pitch", "focal", "k1/k2", "full_well/read_noise", "blur", "vignetting"):
                self.assertIn(key, p.labels, f"{name} missing label {key}")

    def test_ar0234_pitch_is_flagged_unverified(self):
        for n in ("ar0234-6", "ar0234-12", "ar0234-25"):
            self.assertIn("UNVERIFIED", PROFILES[n].labels["pitch"])

    def test_ov9281_focal_pixels(self):
        self.assertAlmostEqual(PROFILES["ov9281-2p8"].f_px, 933.33, places=1)

    def test_apply_camera_shape_and_range(self):
        p = PROFILES["ov9281-2p8"]
        img = np.full((800, 1280), 128, np.uint8)
        out = apply_camera(img, p, np.random.default_rng(0), exposure_ms=2.0, speed_mps=10.0, agl_m=300.0)
        self.assertEqual(out.shape, (800, 1280))
        self.assertEqual(out.dtype, np.uint8)


class TestConditions(unittest.TestCase):
    def test_haze_reduces_contrast(self):
        img = (np.arange(100 * 100).reshape(100, 100) % 256).astype(np.uint8)
        self.assertLess(cs.haze(img, 0.5).std(), img.std())

    def test_repeating_field_is_periodic_inside_window(self):
        img = (np.arange(200 * 300).reshape(200, 300) % 251).astype(np.uint8)
        out = cs.repeating_field(img, 40, 50, 250)
        self.assertTrue(np.array_equal(out[:, 50:90], out[:, 90:130]))

    def test_season_swap_replaces_some_pixels(self):
        img = np.full((100, 100), 10, np.uint8); alt = np.full((100, 100), 200, np.uint8)
        out = cs.season_swap(img, alt, np.random.default_rng(1), frac=0.2)
        frac = float((out == 200).mean())
        self.assertGreater(frac, 0.1); self.assertLess(frac, 0.3)


if __name__ == "__main__":
    unittest.main()

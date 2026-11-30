import os, sys, unittest, tempfile, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
import vnav_profile as vp


class TestProfile(unittest.TestCase):
    def test_active_profile_loads(self):
        p = vp.load_profile()
        self.assertEqual(p["profile_id"], vp.active_profile_id())
        self.assertEqual(p["profile_id"], "OV9281_hw_lens_pending")
        self.assertEqual(p["capture"]["backend"], "v4l2")
        self.assertEqual(p["capture"]["device"], "/dev/video0")
        self.assertEqual(p["capture"]["width"], 1280)
        self.assertEqual(p["capture"]["height"], 800)
        self.assertEqual(p["capture"]["pixel_format"], "GREY (GRAY8, 8-bit)")
        self.assertIn("uncalibrated", p["approval_level"])

    def test_nominal_focal_length_matches_formula(self):
        p = vp.load_profile("imx477_35mm_nominal_f3m_F4")
        f_px = p["lens"]["focal_mm_nominal"] / p["config"]["pixel_pitch_mm_effective"]
        self.assertAlmostEqual(f_px, 35.0 / 0.0031, places=3)

    def test_id_mismatch_raises(self):
        pid = vp.active_profile_id()
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "x"))
            import shutil as sh
            sh.copy(os.path.join(vp.PROFILES, pid, "profile.yaml"), os.path.join(tmp, "x", "profile.yaml"))
            old = vp.PROFILES
            vp.PROFILES = tmp
            try:
                with self.assertRaises(ValueError):
                    vp.load_profile("x")
            finally:
                vp.PROFILES = old
        finally:
            shutil.rmtree(tmp)

    def test_static_mask_empty_is_none(self):
        p = vp.load_profile("imx477_35mm_nominal_f3m_F4")
        self.assertIsNone(vp.static_mask(dict(p, static_mask={"polygons_full_res_px": []}), (540, 960)))

    def test_static_mask_scales_to_tracking_resolution(self):
        p = vp.load_profile("imx477_35mm_nominal_f3m_F4")
        q = dict(p, static_mask={"polygons_full_res_px": [[[1000, 300], [1200, 300], [1200, 500], [1000, 500]]]})
        m = vp.static_mask(q, (540, 960))
        self.assertEqual(m.shape, (540, 960))
        self.assertEqual(int(m[200, 550]), 1)      # inside (full-res 1100, 400 -> half-res 550, 200)
        self.assertEqual(int(m[10, 10]), 0)        # outside
        self.assertTrue(abs(int(m.sum()) - 100 * 100) <= 201)   # fillPoly includes both edges: 101 x 101


if __name__ == "__main__":
    unittest.main()

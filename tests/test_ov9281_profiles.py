"""OV9281 calculated profiles: focal length source (MoP v2.0 decision C2) and both map-resolution bands (C3).
CALCULATED from nominal values. Not hardware."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_profile as vpf
import vnav_vps as vp

class TestOv9281Profiles(unittest.TestCase):
    def test_fov_based_focal_lengths(self):
        p13 = vpf.load_profile("OV9281_1p3mm_calculated")
        p22 = vpf.load_profile("OV9281_2p2mm_calculated")
        self.assertAlmostEqual(p13["intrinsics"]["fx_px"], 448.1, delta=0.2)     # 110 deg vendor FOV
        self.assertAlmostEqual(p22["intrinsics"]["fx_px"], 723.4, delta=0.2)     # 83 deg vendor FOV
        self.assertIn("vendor horizontal FOV", p13["intrinsics"]["fx_source"])

    def test_bands_match_mop_table_for_both_resolutions(self):
        p13 = vpf.load_profile("OV9281_1p3mm_calculated")
        lo, hi05, _ = vp.vps_band(p13, 0.5)
        self.assertAlmostEqual(lo, 70.0, delta=0.5)
        self.assertAlmostEqual(hi05, 224.0, delta=0.5)
        lo1, hi1, _ = vp.vps_band(p13, 1.0)
        self.assertAlmostEqual(hi1, 448.0, delta=0.5)
        p28 = vpf.load_profile("OV9281_2p8mm_calculated")
        self.assertAlmostEqual(vp.vps_band(p28, 0.5)[0], 146.0, delta=0.5)
        self.assertAlmostEqual(vp.vps_band(p28, 0.5)[1], 467.0, delta=0.5)

if __name__ == "__main__":
    unittest.main()

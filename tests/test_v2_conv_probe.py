"""Pixel-convention probe (28 Nov 2026): with zero boresight error at 3,300 m on the Sentinel-2 raster world, the matched centre is
about 0.36 map pixels (3.6 m east, 2.0 m north) from the truth with the harness's own conversion. The two candidate index
corrections ((W-1)/2 for the query centre, +0.5 for the window index) cancel each other; neither removes the bias. So the
half-pixel term is kept in the bias allowance (conservative), and this test records the measured bias and its bound."""
import os, subprocess, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = "/srv/victim/data/sentinel2"


@unittest.skipUnless(os.path.exists(os.path.join(DATA, "S2C_43RGM_20251224_0_L2A_gray.npy")), "Sentinel-2 data not on this machine")
class TestConventionProbe(unittest.TestCase):
    def test_zero_boresight_bias_at_3300_m_is_below_one_map_pixel(self):
        out = subprocess.run([sys.executable, os.path.join(ROOT, "sim", "v2", "conv_probe.py"), "3300"], cwd=ROOT,
                             capture_output=True, text=True, timeout=900)
        last = [l for l in out.stdout.splitlines() if l.startswith("mean east error")]
        self.assertTrue(last, out.stdout + out.stderr)
        parts = last[0].split()
        east, north = float(parts[3]), float(parts[5])
        self.assertLess(abs(east), 10.0)      # below one map pixel (10 m) in each axis: recorded, bounded, not removed
        self.assertLess(abs(north), 10.0)


if __name__ == "__main__":
    unittest.main()

"""Tests for the 25 Nov filter changes (vnav_pf_v4): posterior floor and coast spread. SYNTHETIC."""
import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_pf_v4 as pf4


class TestFloorAndCoast(unittest.TestCase):
    def test_floor_raises_spread_to_measured_error(self):
        f = pf4.ParticleFilter(n=2000, init_EN=(0, 0), init_sigma_m=0.2, seed=1)
        f.apply_floor(0.9)
        e = f.estimate(0)
        per_axis = np.sqrt(np.diag(e.cov))
        self.assertGreater(per_axis[0], 0.8)
        self.assertGreater(per_axis[1], 0.8)
        self.assertLess(per_axis[0], 1.05)

    def test_floor_does_not_shrink_wide_spread(self):
        f = pf4.ParticleFilter(n=2000, init_EN=(0, 0), init_sigma_m=5.0, seed=2)
        before = np.sqrt(np.diag(f.estimate(0).cov))
        f.apply_floor(0.9)
        after = np.sqrt(np.diag(f.estimate(0).cov))
        self.assertTrue(np.allclose(before, after, rtol=0.05))

    def test_coast_spread_grows_with_max_speed(self):
        f = pf4.ParticleFilter(n=2000, init_EN=(0, 0), init_sigma_m=0.5, seed=3)
        s0 = np.sqrt(np.diag(f.estimate(0).cov))[0]
        for _ in range(100):                       # 10 s at 10 Hz with max speed 10 m/s
            f.coast_diffuse(10.0, 0.1)
        s1 = np.sqrt(np.diag(f.estimate(0).cov))[0]
        self.assertGreater(s1, s0 + 3.0)           # expected about 5.8 m sd after 10 s


if __name__ == "__main__":
    unittest.main()

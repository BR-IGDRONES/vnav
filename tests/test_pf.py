import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_pf as pf

S = 1_000_000_000

class TestPoseBuffer(unittest.TestCase):
    def test_interpolate_and_bounds(self):
        b = pf.PoseBuffer(max_seconds=5)
        for k in range(11):
            b.add(k * S // 10, 10.0 * k / 10, 0.0)        # 10 m/s east
        self.assertAlmostEqual(b.at(S // 2)[0], 5.0, places=6)
        self.assertIsNone(b.at(2 * S))                   # outside buffer (after end)

class TestDelayedFix(unittest.TestCase):
    def test_fix_is_shifted_to_now_with_vio_motion(self):
        buf = pf.PoseBuffer()
        for k in range(21):
            buf.add(k * S // 10, 10.0 * k / 10, 0.0)      # VIO: 10 m/s east
        filt = pf.ParticleFilter(n=200, init_EN=(1.0, 0.0), init_sigma_m=1.0, seed=1)
        filt.predict(10.0, 0.0)          # VIO motion from t=1 s to t=2 s, as in real operation
        status, sE, sN = filt.apply_fix(2 * S, fix_E=1.0, fix_N=0.0, fix_sigma_m=2.0, t_fix_ns=1 * S, pose_buffer=buf)
        self.assertEqual(status, "accepted")
        self.assertAlmostEqual(sE, 1.0 + (20.0 - 10.0), places=6)   # fix taken at t=1 s, moved to t=2 s by 10 m

    def test_stale_fix_rejected(self):
        buf = pf.PoseBuffer(max_seconds=1.0)
        for k in range(30):
            buf.add(k * S // 10, 0.0, 0.0)
        filt = pf.ParticleFilter(n=100, seed=2)
        status, _, _ = filt.apply_fix(3 * S, 0.0, 0.0, 2.0, 0 * S, buf)
        self.assertEqual(status, "stale")

class TestFilter(unittest.TestCase):
    def test_converges_to_consistent_fixes(self):
        buf = pf.PoseBuffer()
        filt = pf.ParticleFilter(n=500, init_EN=(0.0, 0.0), init_sigma_m=40.0, seed=3)
        rng = np.random.default_rng(4)
        truth = np.zeros(2); t = 0
        for k in range(1, 200):
            t = k * S // 10
            move = np.array([1.0, 0.5])
            truth = truth + move
            buf.add(t, truth[0], truth[1])
            filt.predict(move[0], move[1])
            if k % 10 == 0:
                fx = truth + rng.normal(0, 3.0, 2)
                filt.apply_fix(t, fx[0], fx[1], 3.0, t, buf)
        est = filt.estimate(t)
        self.assertLess(np.hypot(est.E - truth[0], est.N - truth[1]), 8.0)
        self.assertLess(est.sigma_m, 20.0)

    def test_outlier_fix_is_gated(self):
        buf = pf.PoseBuffer()
        filt = pf.ParticleFilter(n=400, init_EN=(0.0, 0.0), init_sigma_m=2.0, seed=5)
        for k in range(0, 31):
            buf.add(k * S // 10, 0.0, 0.0)
        status, _, _ = filt.apply_fix(3 * S, 500.0, 500.0, 3.0, 3 * S, buf)     # 700 m away, tight sigma
        self.assertEqual(status, "gated")
        est = filt.estimate(3 * S)
        self.assertLess(np.hypot(est.E, est.N), 5.0)

    def test_coasting_grows_uncertainty(self):
        filt = pf.ParticleFilter(n=300, seed=6)
        s0 = filt.estimate(0).sigma_m
        for _ in range(100):
            filt.predict(1.0, 0.0)
        self.assertGreater(filt.estimate(0).sigma_m, s0)

    def test_resampling_keeps_mean(self):
        filt = pf.ParticleFilter(n=300, init_sigma_m=5.0, seed=7)
        filt.w = np.random.default_rng(8).random(300); filt.w /= filt.w.sum()
        before = np.average(filt.p, axis=0, weights=filt.w)
        filt.resample()
        after = filt.p.mean(axis=0)
        self.assertLess(np.hypot(*(after - before)), 1.5)

if __name__ == "__main__":
    unittest.main()

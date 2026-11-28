"""Fix uncertainty at altitude (28 Nov 2026). Terms from Session 3's decomposition (algo_b_results.md): boresight residual x AGL,
map georeferencing (about 3 m for the Sentinel-2 pair, 0 synthetic), half-pixel 0.5 x GSD. The protection level includes the bias
allowance (the systematic part), so it covers the 3,300 m error of about 19.6 m east (synthetic biased fixes stay inside the PL)."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.core import fix_uncertainty  # noqa: E402
from services.fusion.core import Fusion, FusionParams  # noqa: E402


class TestTerms(unittest.TestCase):
    def test_160_m_reference_terms_are_small(self):
        sigma, bias = fix_uncertainty(1.0, 160.0, 0.2, 0.5, 0.0)
        self.assertLess(bias, 1.0)                 # about 0.8 m: within tolerance of the reference
        self.assertAlmostEqual(sigma, 2.07, delta=0.1)

    def test_3300_m_on_a_10_m_map_carries_the_session_3_terms(self):
        sigma, bias = fix_uncertainty(2.0, 3226.0, 0.2, 10.0, 3.0)
        self.assertAlmostEqual(bias, 11.26 + 3.0 + 5.0, delta=0.2)     # boresight + registration + half pixel
        self.assertAlmostEqual(sigma, (4.0 + 11.26 ** 2 + 3.0 ** 2 + 5.0 ** 2) ** 0.5, delta=0.1)

    def test_terms_add_in_quadrature_for_sigma(self):
        s0, _ = fix_uncertainty(2.0, 0.0, 0.0, 0.0, 0.0)
        s1, _ = fix_uncertainty(2.0, 0.0, 0.0, 0.0, 3.0)
        self.assertAlmostEqual((s1 ** 2 - s0 ** 2) ** 0.5, 3.0, places=6)


class TestProtectionLevelBound(unittest.TestCase):
    def test_protection_level_includes_the_bias_allowance(self):
        f = Fusion(FusionParams(seed=3, n_particles=200), init_en=(0.0, 0.0))
        f.fix(0.0, 0.0, 0.0, 2.0, bias_m=19.3)
        out = f.step(0.5)
        self.assertGreaterEqual(out.protection_level_m, 19.3)

    def test_zero_bias_leaves_the_protection_level_unchanged(self):
        a = Fusion(FusionParams(seed=3, n_particles=200), init_en=(0.0, 0.0))
        b = Fusion(FusionParams(seed=3, n_particles=200), init_en=(0.0, 0.0))
        a.fix(0.0, 0.0, 0.0, 2.0)
        b.fix(0.0, 0.0, 0.0, 2.0, bias_m=0.0)
        self.assertEqual(a.step(0.5).protection_level_m, b.step(0.5).protection_level_m)

    def test_biased_fixes_at_3300_m_stay_inside_the_protection_level(self):
        """Synthetic: every fix is biased east by the measured 19.6 m (the decomposition's systematic error) with 2 m scatter.
        The reported protection level must cover the error at every tick."""
        import random
        rnd = random.Random(4)
        sigma, bias = fix_uncertainty(2.0, 3226.0, 0.2, 10.0, 3.0)
        f = Fusion(FusionParams(seed=5, n_particles=400), init_en=(0.0, 0.0))
        worst = 0.0
        violations = 0
        for k in range(120):
            t = 1.0 + k * 1.0
            truth = (1.0 * k, 0.0)
            f.predict(1.0, 0.0, vio_ok=True)
            f.fix(t, truth[0] - 19.6 + rnd.gauss(0, 2.0), truth[1] + rnd.gauss(0, 2.0), sigma, bias_m=bias)
            out = f.step(t)
            err = ((out.east_m - truth[0]) ** 2 + (out.north_m - truth[1]) ** 2) ** 0.5
            worst = max(worst, err)
            if err > out.protection_level_m:
                violations += 1
        self.assertEqual(violations, 0, f"worst error {worst:.1f} m")


if __name__ == "__main__":
    unittest.main()

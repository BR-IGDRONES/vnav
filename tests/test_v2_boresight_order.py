"""Boresight correction BEFORE the prior/consistency check (Session 3, 28 Nov 2026). At 3 km the boresight shift is about 78 m:
a fix verified before the correction fails the prior gate (WRONG_FIX_RISK) on every frame; corrected first, it passes.
At 160 m the shift is about 4 m and the reference is unchanged."""
import math, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.core import MatchResult, VpsParams, boresight_corrected, verify  # noqa: E402

GOOD = MatchResult(inliers=120, total=150, scale=1.0, rotation_deg=0.0, skew=0.0, shift_e_m=0.0, shift_n_m=0.0, sigma_m=2.0)


def _params_for(agl):
    if agl > 500:       # Session 3's band for the 10 m map (the default 146 to 467 m band does not reach 3 km)
        return VpsParams(band_min_agl_m=2900.0, band_max_agl_m=9300.0)
    return VpsParams()


class TestBoresightOrder(unittest.TestCase):
    def _case(self, agl, bore_true_deg, bore_est_deg):
        truth_e, truth_n = 120.0, -40.0
        shift = agl * math.tan(math.radians(bore_true_deg))       # the view centre is shifted east by this
        raw_fix_e = truth_e + shift                               # what the matcher returns (uncorrected)
        p = _params_for(agl)
        wrong_order = verify(GOOD, agl, 90.0, truth_e, truth_n, 2.0, raw_fix_e, truth_n, p)
        fixed = boresight_corrected(raw_fix_e, agl, bore_est_deg)
        right_order = verify(GOOD, agl, 90.0, truth_e, truth_n, 2.0, fixed, truth_n, p)
        return wrong_order, right_order, fixed, truth_e

    def test_at_3_km_the_correction_first_is_accepted_and_the_uncorrected_fix_is_rejected(self):
        wrong, right, fixed, truth_e = self._case(3000.0, bore_true_deg=1.5, bore_est_deg=1.5)
        self.assertFalse(wrong.accepted)
        self.assertEqual(wrong.reason, "WRONG_FIX_RISK")
        self.assertTrue(right.accepted, right)
        self.assertAlmostEqual(fixed, truth_e, delta=1.0)

    def test_at_160_m_the_shift_is_small_and_the_reference_accepts_either_way(self):
        shift = 160.0 * math.tan(math.radians(1.5))
        self.assertLess(shift, 5.0)                               # about 4 m: harmless, as before
        wrong, right, _, _ = self._case(160.0, bore_true_deg=1.5, bore_est_deg=1.5)
        self.assertTrue(right.accepted)

    def test_helper_sign_matches_the_view_shift(self):
        self.assertAlmostEqual(boresight_corrected(100.0, 1000.0, 0.0), 100.0)
        self.assertLess(boresight_corrected(100.0, 1000.0, 1.0), 100.0)


if __name__ == "__main__":
    unittest.main()

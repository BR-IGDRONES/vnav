"""Integrity rule (SR-07, found 28 Nov 2026 in the map-shift fault): a protection level above the alert limit drops health
at once, and no fix is sent to the autopilot, so its own failsafe takes over. The GPS_INPUT builder and the fusion output
must both say no fix in that state."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.fc_bridge.core import FixInputs, gps_input_fields  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402

ALERT = FusionParams().alert_limit_m


def fix(ladder, pl):
    return FixInputs(lat_deg=-35.36, lon_deg=149.16, alt_m=0.0, sigma_h_m=2.0, sigma_v_m=2.0, ve_mps=0.0, vn_mps=0.0,
                     ladder=ladder, protection_level_m=pl)


class TestIntegrityRule(unittest.TestCase):
    def test_alert_limit_constant_matches_the_fusion_default(self):
        from services.fc_bridge.core import INTEGRITY_ALERT_LIMIT_M
        self.assertEqual(INTEGRITY_ALERT_LIMIT_M, ALERT)

    def test_protection_level_above_alert_limit_sends_no_fix_at_wrong_fix_risk_level(self):
        # WRONG_FIX_RISK is ladder L3 (the level below the limit is still allowed to send, but not above the alert limit)
        self.assertIsNone(gps_input_fields(fix("L3", ALERT + 150.0), 1, 1.7e9, 5.0))

    def test_protection_level_above_alert_limit_sends_no_fix_at_any_level(self):
        for level in ("L0", "L1", "L2", "L3"):
            self.assertIsNone(gps_input_fields(fix(level, ALERT + 1.0), 1, 1.7e9, 5.0), level)

    def test_protection_level_within_the_limit_still_sends(self):
        self.assertIsNotNone(gps_input_fields(fix("L1", ALERT - 5.0), 1, 1.7e9, 5.0))


class TestFusionIntegrityOutput(unittest.TestCase):
    def test_fused_output_carries_no_gps_fix_when_the_protection_level_is_over_the_limit(self):
        from sim.v2.pipeline import Input, Pipeline
        from services.fusion.core import FusionParams as FP
        p = Pipeline(FP(seed=3, n_particles=200), init_en=(0.0, 0.0), t0=0.0)
        # a large, wrong-looking spread in the particles: force the protection level over the alert limit
        p.f.pf.parts[:] = p.f.pf.parts * 0.0
        p.f.pf.parts += [[0.0, 0.0]] * p.f.pf.parts.shape[0]
        p.f.pf.parts[:, 0] = [(-1.0) ** i * 80.0 for i in range(p.f.pf.parts.shape[0])]
        out = p.tick(Input(t_s=1.0, vio=(0.0, 0.0, True), fix=None, agl_m=150.0))
        self.assertGreater(out.protection_level_m, ALERT)
        self.assertIsNone(out.gps_input, "a protection level over the alert limit must not send a fix")


if __name__ == "__main__":
    unittest.main()

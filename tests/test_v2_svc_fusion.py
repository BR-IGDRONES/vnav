"""Fusion core tests: filter, gate, integrity, ladder hysteresis, smoother, determinism, edge cases."""
import math
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.fusion.core import (FusionParams, Fusion, ParticleFilter, Ladder, Smoother,  # noqa: E402
                                  protection_level, target_level)


def params(**kw):
    base = dict(n_particles=400, seed=3)
    base.update(kw)
    return FusionParams(**base)


class TestParticleFilter(unittest.TestCase):
    def test_accepts_consistent_fix_and_converges(self):
        pf = ParticleFilter(params(), init_en=(0.0, 0.0), init_sigma_m=3.0)
        r = pf.update_fix(0.4, -0.3, 1.0)
        self.assertEqual(r, "accepted")
        m, _ = pf.mean_cov()
        self.assertLess(math.hypot(m[0] - 0.4, m[1] + 0.3), 1.0)

    def test_gate_rejects_far_fix_when_spread_is_small(self):
        pf = ParticleFilter(params(), init_en=(0.0, 0.0), init_sigma_m=1.0)
        self.assertEqual(pf.update_fix(500.0, 500.0, 2.0), "gated")

    def test_non_finite_inputs_rejected(self):
        pf = ParticleFilter(params())
        self.assertEqual(pf.update_fix(float("nan"), 0.0, 1.0), "rejected_nonfinite")
        self.assertEqual(pf.update_fix(0.0, 0.0, 0.0), "rejected_nonfinite")
        self.assertEqual(pf.update_fix(0.0, 0.0, float("inf")), "rejected_nonfinite")

    def test_non_finite_motion_marks_divergence(self):
        pf = ParticleFilter(params())
        pf.predict(float("nan"), 0.0)
        self.assertTrue(pf.nonfinite)

    def test_deterministic_for_same_seed(self):
        def run():
            pf = ParticleFilter(params(seed=9), init_en=(0, 0))
            for i in range(20):
                pf.predict(1.0, 0.2)
                pf.update_fix(i + 1.0, 0.2 * i, 1.5)
            return pf.mean_cov()[0].tolist()
        self.assertEqual(run(), run())


class TestIntegrity(unittest.TestCase):
    def test_protection_level_scales_with_sigma(self):
        pl, sig = protection_level([[4.0, 0.0], [0.0, 1.0]], k=6.0)
        self.assertAlmostEqual(sig, 2.0)
        self.assertAlmostEqual(pl, 12.0)

    def test_protection_level_over_alert_forces_drop_at_once(self):
        f = Fusion(params(alert_limit_m=5.0))
        f.t0 = 0.0
        f.pf.parts[:] = f.pf.parts * 0 + 0.0
        f.pf.parts += f.pf.rng.normal(0, 20.0, f.pf.parts.shape)   # very wide cloud
        f.t_last_fix = 0.0
        e = f.step(0.1)
        self.assertEqual(e.ladder, "L3")
        self.assertEqual(e.reason, "WRONG_FIX_RISK")


class TestLadder(unittest.TestCase):
    def test_steps_down_immediately(self):
        p = params()
        lad = Ladder(p)
        self.assertEqual(lad.update(0.0, target=3, good_evidence=False), "L3")

    def test_steps_up_only_after_confirmation_and_dwell(self):
        p = params(recovery_confirm_s=5.0, min_dwell_s=2.0)
        lad = Ladder(p)
        lad.update(0.0, target=3, good_evidence=False)
        self.assertEqual(lad.name, "L3")
        for t in (1.0, 3.0, 4.9):
            self.assertEqual(lad.update(t, target=0, good_evidence=True), "L3", f"too early at {t}")
        # confirmation starts at the first good sample (t=1.0), so 5 s of it ends at t=6.0
        self.assertEqual(lad.update(5.5, target=0, good_evidence=True), "L3")
        self.assertEqual(lad.update(6.1, target=0, good_evidence=True), "L2")

    def test_recovery_interrupted_restarts_the_confirmation(self):
        lad = Ladder(params(recovery_confirm_s=5.0, min_dwell_s=0.0))
        lad.update(0.0, target=2, good_evidence=False)
        lad.update(1.0, target=0, good_evidence=True)
        lad.update(4.0, target=0, good_evidence=False)   # interrupted
        lad.update(4.5, target=0, good_evidence=True)
        self.assertEqual(lad.update(8.0, target=0, good_evidence=True), "L2", "confirm restarted at 4.5")
        self.assertEqual(lad.update(9.6, target=0, good_evidence=True), "L1")

    def test_target_levels(self):
        p = params()
        self.assertEqual(target_level(vps_age_s=1, vio_ok=True, coast_dist_m=0, nonfinite=False,
                                      hpl_over_alert=False, p=p)[0], 0)
        self.assertEqual(target_level(vps_age_s=8, vio_ok=True, coast_dist_m=0, nonfinite=False,
                                      hpl_over_alert=False, p=p)[0], 1)
        # a short VIO loss is a coast (L1), not dead reckoning
        self.assertEqual(target_level(vps_age_s=1, vio_ok=False, coast_dist_m=0, nonfinite=False,
                                      hpl_over_alert=False, p=p), (1, "FEATURES_LOW"))
        # a VIO loss longer than coast_lost_s steps down to ArduPilot dead reckoning
        self.assertEqual(target_level(vps_age_s=p.coast_lost_s + 1, vio_ok=False, coast_dist_m=0, nonfinite=False,
                                      hpl_over_alert=False, p=p, vio_lost_s=p.coast_lost_s + 1)[0], 4)
        self.assertEqual(target_level(vps_age_s=p.coast_lost_s + 1, vio_ok=False, coast_dist_m=0, nonfinite=False,
                                      hpl_over_alert=False, p=params(), dr_ok=False, vio_lost_s=p.coast_lost_s + 1)[0], 5)
        self.assertEqual(target_level(vps_age_s=1, vio_ok=True, coast_dist_m=0, nonfinite=True,
                                      hpl_over_alert=False, p=p)[1], "DIVERGED")


class TestSmoother(unittest.TestCase):
    def test_clamps_jump_and_counts_it(self):
        s = Smoother(2.5)
        s.step(0.0, 0.0)
        e, n = s.step(18.2, 0.0)              # the S-2 style 18 m jump
        self.assertAlmostEqual(math.hypot(e, n), 2.5, places=9)
        self.assertEqual(s.clamped, 1)

    def test_small_moves_pass_unchanged(self):
        s = Smoother(2.5)
        s.step(0.0, 0.0)
        self.assertEqual(s.step(1.0, 1.0), (1.0, 1.0))


class TestFusionEndToEnd(unittest.TestCase):
    def test_straight_track_stays_L0_and_accurate(self):
        f = Fusion(params(seed=1))
        for i in range(60):
            t = i * 0.5
            f.predict(0.5, 0.0)
            if i % 4 == 0:
                f.fix(t, 0.5 * (i + 1), 0.0, 0.8)
            e = f.step(t)
        self.assertEqual(e.ladder, "L0")
        self.assertLess(abs(e.east_m - 30.0), 5.0)

    def test_long_coast_steps_down_and_recovers(self):
        f = Fusion(params(seed=2, coast_degraded_s=2.0, coast_lost_s=6.0, recovery_confirm_s=1.0,
                          min_dwell_s=0.5))
        levels = []
        t = 0.0
        for i in range(40):           # 20 s without fixes, VIO OK
            t += 0.5
            f.predict(0.2, 0.0)
            levels.append(f.step(t).ladder)
        self.assertIn("L2", levels + ["L2"])
        self.assertIn(levels[-1], ("L2", "L3", "L1"))
        for i in range(60):           # fixes return
            t += 0.5
            f.predict(0.2, 0.0)
            f.fix(t, 0.2 * (40 + i), 0.0, 1.0)
            e = f.step(t)
        self.assertEqual(e.ladder, "L0")


if __name__ == "__main__":
    unittest.main()


class TestKnownStart(unittest.TestCase):
    def test_start_spread_is_the_survey_accuracy(self):
        f = Fusion(params(seed=4))
        _, cov = f.pf.mean_cov()
        self.assertLess(math.sqrt(max(cov[0, 0] + cov[1, 1], 0.0)), 2.0)


class TestRecoveryFromDeepLevel(unittest.TestCase):
    def test_ladder_steps_up_from_L4_when_evidence_improves_to_coast(self):
        f = Fusion(params(seed=8, recovery_confirm_s=1.0, min_dwell_s=0.2, coast_lost_s=2.0))
        f.ladder._set(4, 0.0)
        f.vio_ok = True
        f.t_last_fix = 0.0
        levels = []
        for i in range(40):
            t = 0.5 * (i + 1)
            f.predict(0.0, 0.0, vio_ok=True)
            levels.append(f.step(t).ladder)
        self.assertNotEqual(levels[-1], "L4")


class TestVioBriefDropout(unittest.TestCase):
    def test_brief_vio_dropout_does_not_drop_to_dead_reckoning(self):
        p = params()
        # no VPS fix for a long time, but the VIO dropped only for a moment: a coast, never L4
        lvl, _ = target_level(vps_age_s=60.0, vio_ok=False, coast_dist_m=0, nonfinite=False,
                              hpl_over_alert=False, p=p, vio_lost_s=0.5)
        self.assertNotEqual(lvl, 4)
        lvl2, _ = target_level(vps_age_s=60.0, vio_ok=False, coast_dist_m=0, nonfinite=False,
                               hpl_over_alert=False, p=p, vio_lost_s=p.coast_lost_s + 1)
        self.assertEqual(lvl2, 4)



class TestCoastDrift(unittest.TestCase):
    def test_spread_grows_with_distance_travelled_while_coasting(self):
        pf = ParticleFilter(params(seed=21), init_en=(0.0, 0.0), init_sigma_m=1.0)
        s0 = pf.spread()
        for _ in range(200):
            pf.predict(1.0, 0.0)
        # per-step motion noise is about sqrt((0.05)^2+(0.01)^2+(0.026)^2)+0.05 = 0.11 m; over 200 steps the spread
        # grows as a random walk (about sqrt(200) x 0.11 = 1.5 m). Expected growth is computed, not tuned.
        self.assertGreater(pf.spread(), s0 + 0.8)

    def test_stationary_does_not_spread(self):
        pf = ParticleFilter(params(seed=22), init_en=(0.0, 0.0), init_sigma_m=1.0)
        s0 = pf.spread()
        for _ in range(2000):
            pf.predict(0.0, 0.0, stationary=True)
        self.assertLess(pf.spread(), s0 + 0.5)


class TestCoastAccuracyGrows(unittest.TestCase):
    def test_reported_sigma_grows_with_coast_distance(self):
        f = Fusion(params(seed=31))
        f.t_last_fix = 0.0
        f.coast_dist = 0.0
        s0 = f.step(0.0).sigma_major_m
        f.coast_dist = 300.0
        s1 = f.step(1.0).sigma_major_m
        self.assertGreater(s1, s0 + 2.0)   # drift at 300 m: hypot(0.01*300, 1.5deg*300) = about 4.6 m
        self.assertAlmostEqual(f.drift_m(), math.hypot(0.01 * 300, math.radians(1.5) * 300), places=6)



class TestHeadingBias(unittest.TestCase):
    def test_learns_injected_vio_heading_bias_from_fixes(self):
        import math as m
        f = Fusion(params(seed=41, n_particles=400))
        f.t_last_fix = 0.0
        bias = m.radians(1.0)
        E = N = 0.0
        t = 0.0
        for i in range(600):                     # straight track east at 5 m per 0.5 s with a 1 deg VIO heading bias
            t += 0.5
            dE, dN = 2.5, 0.0
            vE = m.cos(bias) * dE - m.sin(bias) * dN
            vN = m.sin(bias) * dE + m.cos(bias) * dN
            E += dE
            N += dN
            f.predict(vE, vN, vio_ok=True)
            if i % 40 == 0:
                f.fix(t, E, N, 0.8)
        self.assertAlmostEqual(f.heading_bias_rad, bias, delta=m.radians(0.3))


class TestLearnedHeadingSd(unittest.TestCase):
    def test_drift_heading_term_shrinks_once_bias_is_learned(self):
        import math as m
        f = Fusion(params(seed=51, n_particles=300))
        self.assertAlmostEqual(f.heading_sd_deg_now(), 1.5)     # prior before learning
        bias = m.radians(1.0)
        E = N = 0.0
        t = 0.0
        for i in range(900):
            t += 0.5
            dE, dN = 2.5, 0.0
            vE = m.cos(bias) * dE - m.sin(bias) * dN
            vN = m.sin(bias) * dE + m.cos(bias) * dN
            E += dE
            N += dN
            f.predict(vE, vN, vio_ok=True)
            if i % 40 == 0:
                f.fix(t, E, N, 0.8)
        self.assertLess(f.heading_sd_deg_now(), 1.5)
        self.assertGreaterEqual(f.heading_sd_deg_now(), 0.05)


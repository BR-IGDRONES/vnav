"""Invariant (found 28 Nov 2026): a degraded ladder level always carries its reason; L0 always carries NONE. Checked over
long runs with VIO dropouts, VPS gaps, recoveries and reacquisitions, with the particle filter seeded (deterministic)."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.fusion.core import Fusion, FusionParams  # noqa: E402


def run(schedule, seed=3):
    f = Fusion(FusionParams(seed=seed, n_particles=200), init_en=(0.0, 0.0))
    out = []
    t = 0.0
    e = n = 0.0
    for k, (vio_ok, fix) in enumerate(schedule):
        t = 0.1 * (k + 1)
        f.predict(0.02, 0.0, vio_ok=vio_ok, stationary=False)
        if fix:
            f.fix(t, e + 0.02 * k, n, 2.0)
        est = f.step(t)
        out.append((est.ladder, est.reason))
    return out


class TestLadderReason(unittest.TestCase):
    def assert_invariant(self, seq):
        for ladder, reason in seq:
            if ladder == "L0":
                self.assertEqual(reason, "NONE")
            else:
                self.assertNotEqual(reason, "NONE", f"{ladder} reported with reason NONE")

    def test_vio_dropout_and_vps_gap_then_recovery(self):
        sched = [(True, True)] * 50 + [(False, False)] * 120 + [(True, False)] * 80 + [(True, True)] * 200
        self.assert_invariant(run(sched))

    def test_recovery_from_deep_level_keeps_reason_until_l0(self):
        sched = [(True, True)] * 30 + [(True, False)] * 1600 + [(True, True)] * 40 + [(True, False)] * 30
        seq = run(sched)
        self.assert_invariant(seq)
        levels = [l for l, _ in seq]
        self.assertIn("L3", levels)                  # the run actually reaches a degraded level

    def test_repeated_short_dropouts(self):
        sched = []
        for _ in range(10):
            sched += [(True, False)] * 25 + [(False, False)] * 8 + [(True, True)] * 15
        self.assert_invariant(run(sched))


if __name__ == "__main__":
    unittest.main()

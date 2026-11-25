"""Coast limits (25 Nov 2026): DEGRADED and LOST from coast time or the distance bound, independent of sigma."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_coast as vc


class TestCoastLimits(unittest.TestCase):
    def test_no_coast_when_fix_or_vio(self):
        c = vc.CoastTracker()
        for _ in range(100):
            c.update(0.1, fix_accepted=False, vio_good=True)
        self.assertEqual(c.coast_s, 0.0)
        c.update(0.1, fix_accepted=True, vio_good=False)
        self.assertEqual(c.coast_s, 0.0)

    def test_degraded_after_5s_and_lost_after_20s(self):
        c = vc.CoastTracker()
        for _ in range(49):
            c.update(0.1, False, False)
        self.assertEqual(c.limit_state("GOOD"), ("GOOD", None))         # 4.9 s
        for _ in range(2):
            c.update(0.1, False, False)
        self.assertEqual(c.limit_state("GOOD")[0], "DEGRADED")          # 5.1 s
        for _ in range(150):
            c.update(0.1, False, False)
        self.assertEqual(c.limit_state("GOOD")[0], "LOST")              # 20.1 s

    def test_distance_bound_triggers_before_time_when_fast(self):
        c = vc.CoastTracker(coast_s=5.1)         # bound 51 m >= 50 m -> DEGRADED (time rule also DEGRADED)
        self.assertEqual(c.limit_state("GOOD")[0], "DEGRADED")
        c2 = vc.CoastTracker(coast_s=15.1)       # bound 151 m >= 150 m -> LOST before the 20 s rule
        self.assertEqual(c2.limit_state("GOOD")[0], "LOST")

    def test_never_improves_a_worse_state(self):
        c = vc.CoastTracker(coast_s=6.0)
        self.assertEqual(c.limit_state("LOST"), ("LOST", None))
        self.assertEqual(c.limit_state("UNRECOVERED"), ("UNRECOVERED", None))


if __name__ == "__main__":
    unittest.main()

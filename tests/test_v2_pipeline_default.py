"""The default pipeline is the reference behaviour after the algo-a merge (28 Nov 2026). The digest below was computed on the
pre-merge tree (v2 HEAD 4573738 and later) on a fixed sequence with a 12 s VIO outage, fixes, a take-off and near-ground
section. The algo-a outage hold (outage_hold) is OFF by default; switching it on changes the digest (checked when the test was
written). If this test fails, the default behaviour changed: that is a regression, not an update."""
import os
import sys
import unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
EXPECTED = "dfa9602c489e88a1792118357b2e979bab6814d51a0aa4608fa529a0421695f3"


class TestDefaultPipeline(unittest.TestCase):
    def test_default_pipeline_digest_is_the_pre_merge_digest(self):
        from sim.v2 import pipeline_digest_helper as h
        self.assertEqual(h.digest(), EXPECTED)

    def test_outage_hold_is_off_by_default(self):
        from sim.v2.pipeline import Pipeline
        from services.fusion.core import FusionParams
        self.assertFalse(Pipeline(FusionParams(seed=7)).outage_hold)


if __name__ == "__main__":
    unittest.main()


class TestAlgoAFusionDefaultsOff(unittest.TestCase):
    """The algo-a smoothing-lag protection term changed the reported protection level on the default path (flight
    merge-a-final-nominal-s7, 28 Nov 2026: EKF variance failsafe, early disarm). It is OFF by default."""

    def test_lag_protection_is_off_by_default(self):
        from services.fusion.core import FusionParams
        self.assertFalse(FusionParams().lag_protection)

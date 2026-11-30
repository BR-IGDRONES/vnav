import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vnav_camera_soak import PROFILES_SECONDS, summarize


class TestCameraSoakProfiles(unittest.TestCase):
    def test_profile_durations_are_fixed_and_distinct(self):
        self.assertEqual(PROFILES_SECONDS, {"QUICK": 120, "DEVELOPMENT": 300, "QUALIFICATION": 1800})

    def test_development_duration_cannot_be_qualification_pass(self):
        rows=[{"pts_ns":i*12_500_000,"recv_ns":i*12_500_000,"seq":i} for i in range(24001)]
        r=summarize("DEVELOPMENT",300,rows,0,300_000_000_000)
        self.assertTrue(r["complete"])
        self.assertTrue(r["acceptance_pass"])
        self.assertFalse(r["qualification_pass"])

    def test_qualification_acceptance_requires_duration_rate_continuity_and_release(self):
        rows=[{"pts_ns":i*12_500_000,"recv_ns":i*12_500_000,"seq":i} for i in range(144001)]
        good=summarize("QUALIFICATION",1800,rows,0,1800_000_000_000)
        self.assertTrue(good["acceptance_pass"])
        self.assertTrue(good["qualification_pass"])
        bad_seq=[dict(r) for r in rows]; bad_seq[1000]["seq"]+=3
        self.assertFalse(summarize("QUALIFICATION",1800,bad_seq,0,1800_000_000_000)["acceptance_pass"])
        self.assertFalse(summarize("QUALIFICATION",1800,rows,0,1200_000_000_000)["acceptance_pass"])
        self.assertFalse(summarize("QUALIFICATION",1800,rows,0,1800_000_000_000,clean_shutdown=False)["acceptance_pass"])

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            summarize("OTHER",10,[],0,1)


if __name__ == "__main__":
    unittest.main()

"""A ring read status is never a health reason by itself: each failed read maps to a defined code (found when a STALE frame
crashed the VPS mid-flight with 'unknown reason code STALE')."""
import os
import sys
import unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.common.frame_ring import OK, STALE, TORN, NOT_READY, OVERWRITTEN, EPOCH_CHANGED, reason_for  # noqa: E402
from services.common.health import REASONS, Health, Status  # noqa: E402


class TestRingReason(unittest.TestCase):
    def test_ok_is_no_reason(self):
        self.assertEqual(reason_for(OK), "NONE")

    def test_stale_frame_is_stale_input(self):
        self.assertEqual(reason_for(STALE), "STALE_INPUT")

    def test_every_failed_read_maps_to_a_defined_code(self):
        for s in (TORN, NOT_READY, OVERWRITTEN, EPOCH_CHANGED):
            r = reason_for(s)
            self.assertEqual(r, "NO_INPUT", s)
            self.assertIn(r, REASONS)
            Status("test", Health.DEGRADED, r)          # must not raise

    def test_no_ring_status_is_passed_through_as_a_reason(self):
        for s in (STALE, TORN, NOT_READY, OVERWRITTEN, EPOCH_CHANGED):
            self.assertIn(reason_for(s), REASONS)


if __name__ == "__main__":
    unittest.main()

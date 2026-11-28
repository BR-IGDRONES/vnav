"""Climb wait (Session 3 request, 28 Nov 2026): the climb limit is an option. Default 90 s (reference runs unchanged); an
explicit value wins; the scaled option grows with the cruise height. The harness and the split director use the same rule."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.split.director import climb_timeout_s  # noqa: E402


class TestClimbTimeout(unittest.TestCase):
    def test_default_is_the_reference_ninety_seconds(self):
        self.assertEqual(climb_timeout_s(160.0), 90.0)
        self.assertEqual(climb_timeout_s(250.0), 90.0)

    def test_explicit_value_wins(self):
        self.assertEqual(climb_timeout_s(250.0, explicit=300.0), 300.0)

    def test_scaled_grows_with_cruise_height(self):
        self.assertEqual(climb_timeout_s(100.0, scaled=True), 90.0)
        self.assertEqual(climb_timeout_s(250.0, scaled=True), 165.0)
        self.assertGreater(climb_timeout_s(1000.0, scaled=True), climb_timeout_s(250.0, scaled=True))

    def test_non_positive_explicit_is_refused(self):
        with self.assertRaises(ValueError):
            climb_timeout_s(160.0, explicit=0.0)


if __name__ == "__main__":
    unittest.main()

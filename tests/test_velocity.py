"""S-1 velocity for GPS_INPUT (health board S-1). Fails before the fix (module did not exist)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vnav_velocity import ground_velocity, velocity_accuracy


class TestGroundVelocity(unittest.TestCase):
    def test_exact_speed_with_irregular_tick_intervals(self):
        # 10 m/s east; ticks of 0.10 s and 0.25 s alternate (wall-clock jitter under load)
        hist = [(1.0, 0.0, 0.10), (2.5, 0.0, 0.25)]
        vE, vN = ground_velocity(hist)
        self.assertAlmostEqual(vE, 10.0, places=6)
        self.assertAlmostEqual(vN, 0.0, places=6)

    def test_old_fixed_0p1s_assumption_would_be_wrong_here(self):
        hist = [(1.0, 0.0, 0.10), (2.5, 0.0, 0.25)]
        old = sum(h[0] for h in hist) / (0.1 * len(hist))      # the old arithmetic
        self.assertGreater(abs(old - 10.0), 1.0)                 # documents the fault

    def test_empty_history_is_zero(self):
        self.assertEqual(ground_velocity([]), (0.0, 0.0))


class TestVelocityAccuracy(unittest.TestCase):
    def test_steady_speed_keeps_the_base_accuracy(self):
        self.assertAlmostEqual(velocity_accuracy(0.15, (10, 0), (10, 0), 0.1), 0.15)

    def test_turn_raises_the_stated_accuracy(self):
        # a 90 degree turn at 10 m/s within 0.1 s: |dv| = 14.1 m/s, accel 141 m/s2 -> +14 m/s stated
        acc = velocity_accuracy(0.15, (10, 0), (0, 10), 0.1)
        self.assertGreater(acc, 10.0)


if __name__ == "__main__":
    unittest.main()

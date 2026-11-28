"""Map georeference defences (SR-11): the take-off check and the continuous GNSS comparison."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.georef import MAP_OFFSET_STATE, OFFSET_WINDOW, OK, PENDING, GeorefCheck  # noqa: E402


class TestTakeoffCheck(unittest.TestCase):
    def test_fix_at_the_takeoff_point_is_ok(self):
        c = GeorefCheck()
        for _ in range(4):
            self.assertEqual(c.takeoff(3.0, -2.0), PENDING)                # the decision needs the first five fixes
        self.assertEqual(c.takeoff(3.0, -2.0), OK)

    def test_shifted_map_is_map_offset_and_stays_refused(self):
        c = GeorefCheck()
        for _ in range(4):
            c.takeoff(30.0, 0.0)
        self.assertEqual(c.takeoff(30.0, 0.0), MAP_OFFSET_STATE)
        self.assertEqual(c.takeoff(0.0, 0.0), MAP_OFFSET_STATE)            # decided: a later good fix does not clear it

    def test_pending_until_the_first_fix(self):
        self.assertEqual(GeorefCheck().state, PENDING)

    def test_nonfinite_fix_does_not_decide(self):
        c = GeorefCheck()
        self.assertEqual(c.takeoff(float("nan"), 0.0), PENDING)


class TestGnssComparison(unittest.TestCase):
    def test_systematic_offset_raises_map_offset(self):
        c = GeorefCheck()
        for _ in range(OFFSET_WINDOW):
            state = c.compare_gnss(30.0, 0.0, 0.0, 0.0)
        self.assertEqual(state, MAP_OFFSET_STATE)

    def test_no_offset_keeps_the_state(self):
        c = GeorefCheck()
        for _ in range(OFFSET_WINDOW * 2):
            state = c.compare_gnss(0.5, -0.5, 0.0, 0.0)
        self.assertEqual(state, PENDING)

    def test_noisy_disagreement_is_not_a_systematic_offset(self):
        import random
        rng = random.Random(1)
        c = GeorefCheck()
        for _ in range(OFFSET_WINDOW * 3):
            c.compare_gnss(rng.gauss(0, 8), rng.gauss(0, 8), 0.0, 0.0)
        self.assertEqual(c.state, PENDING)


if __name__ == "__main__":
    unittest.main()

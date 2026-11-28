"""Take-off georeference check, scaled to the expected accuracy and decided on the median of the first N fixes (SR-37, Session 3,
28 Nov 2026). 160 m: the 10 m floor is unchanged and a persistent 30 m shift is caught. 3 km on a 10 m map: correct fixes are
accepted (they were refused by the fixed 10 m limit). A 30 m shift is inside the expected accuracy at 3 km and is NOT caught by
this check (a stated limit; the continuous GNSS comparison, SR-38, is the defence there and is not wired)."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.vps.georef import GeorefCheck, OK, MAP_OFFSET_STATE, PENDING, takeoff_limit_m, TAKEOFF_LIMIT_M  # noqa: E402


class TestLimit(unittest.TestCase):
    def test_160_m_reference_keeps_the_10_m_floor(self):
        self.assertEqual(takeoff_limit_m(160.0, 2.0, 0.5, 0.2), TAKEOFF_LIMIT_M)

    def test_3_km_on_a_10_m_map_is_about_45_m(self):
        lim = takeoff_limit_m(3300.0, 3.0, 10.0, 0.2)
        self.assertGreater(lim, 30.0)
        self.assertLess(lim, 60.0)


class TestDecision(unittest.TestCase):
    def test_160_m_correct_fixes_are_pending_then_ok_after_five(self):
        g = GeorefCheck()
        states = [g.takeoff(1.0 * i, -0.5, agl_m=160.0, sigma_m=2.0, gsd_m=0.5) for i in range(5)]
        self.assertEqual(states[:4], [PENDING] * 4)
        self.assertEqual(states[4], OK)

    def test_160_m_persistent_30_m_shift_is_caught(self):
        g = GeorefCheck()
        st = [g.takeoff(30.0 + 0.5 * i, -0.5, agl_m=160.0, sigma_m=2.0, gsd_m=0.5) for i in range(5)]
        self.assertEqual(st[-1], MAP_OFFSET_STATE)

    def test_one_bad_fix_does_not_decide_it(self):
        g = GeorefCheck()
        fixes = [(1.0, 0.0), (2.0, 1.0), (300.0, 200.0), (0.5, -1.0), (1.5, 0.5)]
        st = [g.takeoff(e, n, agl_m=160.0, sigma_m=2.0, gsd_m=0.5) for e, n in fixes]
        self.assertEqual(st[-1], OK)

    def test_3_km_correct_fixes_with_real_accuracy_are_accepted(self):
        """With the old fixed 10 m limit these were refused (Session 3: none reached the estimate)."""
        g = GeorefCheck()
        fixes = [(18.0, -12.0), (-9.0, 14.0), (22.0, 5.0), (7.0, -20.0), (-15.0, -3.0)]
        st = [g.takeoff(e, n, agl_m=3300.0, sigma_m=3.0, gsd_m=10.0, bore_resid_deg=0.2) for e, n in fixes]
        self.assertEqual(st[-1], OK)
        old = GeorefCheck(limit_m=10.0, n_fixes=1)           # the old rule: the first fix decides, fixed 10 m limit
        self.assertEqual(old.takeoff(fixes[0][0], fixes[0][1]), MAP_OFFSET_STATE)      # 21.6 m: refused

    def test_3_km_30_m_shift_is_inside_the_expected_accuracy_stated_limit(self):
        g = GeorefCheck()
        st = [g.takeoff(30.0, -2.0, agl_m=3300.0, sigma_m=3.0, gsd_m=10.0, bore_resid_deg=0.2) for _ in range(5)]
        self.assertEqual(st[-1], OK)            # not caught at 3 km: documented limit (SR-38 is the defence there)

    def test_decision_is_sticky(self):
        g = GeorefCheck()
        for _ in range(5):
            g.takeoff(1.0, 0.0, agl_m=160.0, sigma_m=2.0, gsd_m=0.5)
        self.assertEqual(g.state, OK)
        self.assertEqual(g.takeoff(500.0, 500.0, agl_m=160.0, sigma_m=2.0, gsd_m=0.5), OK)


if __name__ == "__main__":
    unittest.main()


class TestPendingIsAStatusReason(unittest.TestCase):
    """The VPS service reports PENDING as its status reason while the take-off check is undecided. An unknown reason code crashed
    the VPS service on its first heartbeat in a split flight (28 Nov 2026): this test keeps PENDING a known reason."""

    def test_pending_is_a_known_reason_and_a_status_can_be_built(self):
        from services.common.health import REASONS, Health, Status
        self.assertIn("PENDING", REASONS)
        Status("vps", Health.DEGRADED, "PENDING")      # an OK status carries no reason; PENDING is DEGRADED (not a failure)

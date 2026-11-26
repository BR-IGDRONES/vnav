"""Route phase end on disarm (health board item H-2). Before the fix the route phase ran until MAX_RUN_S
after a failsafe landing (stop_reason 'timeout'). Fails before the fix (no disarmed_in_route())."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sitl"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class TestRouteDisarm(unittest.TestCase):
    def test_armed_never_ends_the_route(self):
        import closed_loop_v7 as cl
        self.assertFalse(cl.disarmed_in_route(True, None, 100.0))
        self.assertFalse(cl.disarmed_in_route(True, 10.0, 100.0))

    def test_disarm_shorter_than_5s_does_not_end_the_route(self):
        import closed_loop_v7 as cl
        self.assertFalse(cl.disarmed_in_route(False, 100.0, 103.0))

    def test_disarm_longer_than_5s_ends_the_route(self):
        import closed_loop_v7 as cl
        self.assertTrue(cl.disarmed_in_route(False, 100.0, 106.0))

    def test_no_disarm_time_recorded_does_not_end_the_route(self):
        import closed_loop_v7 as cl
        self.assertFalse(cl.disarmed_in_route(False, None, 200.0))


if __name__ == "__main__":
    unittest.main()

import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
import lane_guard as lg  # noqa: E402


class TestLaneGuard(unittest.TestCase):
    def test_session1_port_refused(self):
        with self.assertRaises(lg.LaneViolation):
            lg.approve("tcp:127.0.0.1:5760")

    def test_session2_port_refused(self):
        with self.assertRaises(lg.LaneViolation):
            lg.approve("tcp:127.0.0.1:5800")

    def test_remote_host_refused(self):
        with self.assertRaises(lg.LaneViolation):
            lg.approve("tcp:10.0.0.5:5840")

    def test_lane_port_without_listener_refused(self):
        with self.assertRaises(lg.LaneViolation):
            lg.approve("tcp:127.0.0.1:5879")  # nothing should listen here in tests

    def test_unit_regex(self):
        self.assertEqual(lg.UNIT_RE.search("0::/user.slice/app.slice/vnav-b-sitl.service").group(0), "vnav-b-sitl.service")
        self.assertIsNone(lg.UNIT_RE.search("0::/user.slice/app.slice/vnav-a-sitl.service"))


if __name__ == "__main__":
    unittest.main()

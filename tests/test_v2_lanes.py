"""Lane guard (Session 1 incident rule): ports 5760-5799 only, and a listener must belong to this session's units."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.split.lanes import assert_lane  # noqa: E402


class TestLaneGuard(unittest.TestCase):
    def test_owner_is_the_unit_not_the_user_manager(self):
        from sim.v2.split.lanes import unit_from_cgroup
        body = "0::/user.slice/user-1001.slice/user@1001.service/app.slice/vnav-s1x-sitl.service\n"
        self.assertEqual(unit_from_cgroup(body), "vnav-s1x-sitl.service")

    def test_port_outside_the_lane_is_refused(self):
        with self.assertRaises(PermissionError):
            assert_lane(5800)                          # Session 2's lane
        with self.assertRaises(PermissionError):
            assert_lane(5840)                          # Session 3's lane

    def test_free_port_in_the_lane_is_allowed(self):
        assert_lane(5799)                              # nothing should listen on 5799 in this session


if __name__ == "__main__":
    unittest.main()

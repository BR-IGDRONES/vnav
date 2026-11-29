"""Lane configuration (Session 1, lanes for Sessions 2 and 3): each lane has its own ports, the S1 ports are unchanged,
the lanes do not overlap, the lane guard follows VNAV_LANE, and the Gazebo vehicle's JSON port is set per lane."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.split import lanes as L  # noqa: E402
from sim.v2.split import lanelock  # noqa: E402


class TestLaneConfig(unittest.TestCase):
    def test_s1_ports_are_the_session_1_ports(self):
        self.assertEqual(L.lane_ports("s1"),
                         {"sim": 5760, "fc": 5762, "ground": 5763, "web": 5790, "json": 5791})

    def test_each_lane_is_inside_its_range_and_lanes_do_not_overlap(self):
        seen = set()
        for lane in ("s1", "s2", "s3"):
            ports = set(L.lane_ports(lane).values())
            self.assertEqual(len(ports), 5, lane)
            self.assertTrue(ports <= set(L.lane_range(lane)), lane)
            self.assertFalse(ports & seen, lane)
            seen |= ports

    def test_lock_name_matches_the_lane_of_each_base_port(self):
        self.assertEqual(lanelock.lane_of(L.LANE_BASE["s1"]), "integration")
        self.assertEqual(lanelock.lane_of(L.LANE_BASE["s2"]), "algo-a")
        self.assertEqual(lanelock.lane_of(L.LANE_BASE["s3"]), "algo-b")

    def test_guard_follows_the_lane_of_the_process(self):
        old = os.environ.get("VNAV_LANE")
        try:
            os.environ["VNAV_LANE"] = "s1"
            with self.assertRaises(PermissionError):
                L.assert_lane(5800)                  # S2's port is outside S1
            os.environ["VNAV_LANE"] = "s2"
            with self.assertRaises(PermissionError):
                L.assert_lane(5760)                  # S1's port is outside S2
        finally:
            if old is None:
                os.environ.pop("VNAV_LANE", None)
            else:
                os.environ["VNAV_LANE"] = old

    def test_unknown_lane_is_refused(self):
        old = os.environ.get("VNAV_LANE")
        try:
            os.environ["VNAV_LANE"] = "s9"
            with self.assertRaises(ValueError):
                L.current_lane()
        finally:
            if old is None:
                os.environ.pop("VNAV_LANE", None)
            else:
                os.environ["VNAV_LANE"] = old

    def test_repository_vehicle_model_has_exactly_one_json_port_tag(self):
        p = os.path.join(ROOT, "sim", "v2", "gazebo", "models", "iris_with_gimbal", "model.sdf")
        with open(p) as f:
            self.assertEqual(f.read().count("<fdm_port_in>5791</fdm_port_in>"), 1)


if __name__ == "__main__":
    unittest.main()

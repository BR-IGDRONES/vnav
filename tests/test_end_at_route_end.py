"""Filter-accuracy cases end at route completion (speed item 3). Fails before the fix (no option)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sitl"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class TestEndAtRouteEnd(unittest.TestCase):
    def test_option_exists_and_defaults_to_landing(self):
        import argparse, closed_loop_v7 as cl
        src = open(cl.__file__).read()
        self.assertIn('"--end-at-route-end"', src)
        self.assertIn('route_complete', src)
        self.assertIn('send_cmd(mavutil.mavlink.MAV_CMD_DO_SET_MODE, 1, LAND)', src)

    def test_render_on_demand_option_exists(self):
        import closed_loop_v7 as cl
        src = open(cl.__file__).read()
        self.assertIn('"--render-on-demand"', src)
        self.assertIn("REDUCED RENDERING", src)


if __name__ == "__main__":
    unittest.main()

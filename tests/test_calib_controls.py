"""calib_capture helper for V4L2 controls (health board item B-1). Fails before the fix (no helper)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class TestCalibControls(unittest.TestCase):
    def test_v4l2_control_command_for_ov9281(self):
        import vnav_capture as cc
        cmd = cc.v4l2_set_command("/dev/video0", exposure=681, analogue_gain=100)
        self.assertEqual(cmd[:4], ["v4l2-ctl", "-d", "/dev/video0", "--set-ctrl"])
        self.assertIn("exposure=681", cmd[4])
        self.assertIn("analogue_gain=100", cmd[4])

    def test_no_command_when_no_control_is_requested(self):
        import vnav_capture as cc
        self.assertIsNone(cc.v4l2_set_command("/dev/video0", exposure=None, analogue_gain=None))


if __name__ == "__main__":
    unittest.main()

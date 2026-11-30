from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestJetsonCameraWorkflowDocs(unittest.TestCase):
    def test_navigation_camera_uses_v4l2_workflow(self):
        text = (ROOT / "docs/jetson_day_plan.md").read_text()
        self.assertIn("scripts/ov9281_capture_check.py", text)
        self.assertIn("OV9281 V4L2", text)
        self.assertIn("camera_check.py --gst", text)
        self.assertIn("IMX477 Argus", text)

    def test_gst_camera_check_is_not_documented_as_ov9281_path(self):
        text = (ROOT / "docs/jetson_day_plan.md").read_text()
        first_camera_row = next(line for line in text.splitlines() if "Camera check (OV9281 navigation camera)" in line)
        self.assertNotIn("--gst --out", first_camera_row)

    def test_active_default_and_quality_tool_select_pending_ov9281(self):
        import sys
        sys.path.insert(0, str(ROOT / "src"))
        import vnav_profile
        profile = vnav_profile.load_profile()
        self.assertEqual(profile["profile_id"], "OV9281_hw_lens_pending")
        self.assertEqual(profile["capture"]["backend"], "v4l2")
        self.assertEqual(profile["capture"]["device"], "/dev/video0")
        self.assertEqual((profile["capture"]["width"], profile["capture"]["height"]), (1280, 800))
        self.assertIsNone(profile["intrinsics"]["fx_px"])
        quality_script = (ROOT / "scripts/ov9281_image_quality.py").read_text()
        self.assertIn("ap.add_argument('--profile',default=None", quality_script)
        self.assertIn("prof=load_profile(a.profile)", quality_script)
        for name in ("record_clip.py", "log_run.py"):
            text = (ROOT / "scripts" / name).read_text()
            self.assertIn("from vnav_capture import open_capture", text)
            self.assertIn("cap = open_capture(prof)", text)

    def test_synthetic_replays_do_not_inherit_hardware_active_profile(self):
        for name in ("phase4_eval.py", "synth_tests.py", "vio_eval.py", "vps_periodic_test.py"):
            text = (ROOT / "scripts" / name).read_text()
            self.assertIn("synthetic_6mm_profile", text)


if __name__ == "__main__":
    unittest.main()

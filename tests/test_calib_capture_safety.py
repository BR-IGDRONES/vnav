from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestCalibrationCaptureSafety(unittest.TestCase):
    def test_capture_defaults_to_ov9281_and_allows_explicit_profile(self):
        source = (ROOT / "scripts/calib_capture.py").read_text()
        self.assertIn('ap.add_argument("--profile", default="OV9281_hw_lens_pending"', source)
        self.assertIn("prof = load_profile(a.profile)", source)

    def test_capture_refuses_nonempty_existing_session(self):
        source = (ROOT / "scripts/calib_capture.py").read_text()
        self.assertIn("if os.path.exists(out) and os.listdir(out):", source)
        self.assertIn("refusing to overwrite non-empty calibration session", source)

    def test_documented_command_selects_ov9281_profile(self):
        doc = (ROOT / "docs/calibration_ov9281.md").read_text()
        self.assertIn("calib_capture.py --profile OV9281_hw_lens_pending", doc)


if __name__ == "__main__":
    unittest.main()

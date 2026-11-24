"""OpenCV must be the system build with GStreamer (docs/status.md 5U). A pip OpenCV wheel in the venv would
shadow it and lose GStreamer, which the camera path needs."""
import os, sys, unittest


class TestOpenCvBuild(unittest.TestCase):
    def test_gstreamer_yes(self):
        import cv2
        info = [l.strip() for l in cv2.getBuildInformation().splitlines() if "GStreamer" in l]
        self.assertTrue(info and "YES" in info[0], f"cv2 must report GStreamer YES, got: {info}")

    def test_cv2_not_from_venv_pip(self):
        import cv2
        venv = os.path.realpath(os.path.join(os.path.dirname(sys.executable), ".."))
        self.assertFalse(os.path.realpath(cv2.__file__).startswith(venv),
                         f"cv2 is loaded from the venv ({cv2.__file__}); use the system OpenCV")


if __name__ == "__main__":
    unittest.main()

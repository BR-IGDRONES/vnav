"""OpenCV build checks, per platform (set VNAV_PLATFORM=jetson on the Jetson, default vps).

Jetson : the system OpenCV 4.8 with GStreamer must be the one imported (a pip OpenCV wheel would shadow it
         and lose GStreamer, which the camera path needs). docs/status.md 5U.
VPS    : the pinned opencv-python-headless 4.8.x wheel in the VNAV venv gives API parity with the Jetson.
         It has no GStreamer, so the GStreamer test is skipped here with a reason (Jetson-only).
"""
import os
import sys
import unittest

PLATFORM = os.environ.get("VNAV_PLATFORM", "vps").lower()
ON_JETSON = PLATFORM == "jetson"


class TestOpenCvBuild(unittest.TestCase):
    def test_opencv_is_4_8(self):
        import cv2
        self.assertTrue(cv2.__version__.startswith("4.8."),
                        f"API parity with the Jetson needs OpenCV 4.8.x, got {cv2.__version__}")

    @unittest.skipUnless(ON_JETSON, "Jetson-only: the VPS wheel has no GStreamer (VNAV_PLATFORM=jetson to run)")
    def test_gstreamer_yes(self):
        import cv2
        info = [line.strip() for line in cv2.getBuildInformation().splitlines() if "GStreamer" in line]
        self.assertTrue(info and "YES" in info[0], f"cv2 must report GStreamer YES, got: {info}")

    def test_cv2_source_matches_platform(self):
        import cv2
        venv = os.path.realpath(os.path.join(os.path.dirname(sys.executable), ".."))
        from_venv = os.path.realpath(cv2.__file__).startswith(venv)
        if ON_JETSON:
            self.assertFalse(from_venv, f"on the Jetson cv2 must be the system build, got {cv2.__file__}")
        else:
            self.assertTrue(from_venv, f"on the VPS cv2 must be the pinned wheel in the venv, got {cv2.__file__}")


if __name__ == "__main__":
    unittest.main()

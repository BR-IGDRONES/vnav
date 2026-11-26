"""Capture backend selection (no camera needed). The V4L2 struct layout is checked at import in src/vnav_v4l2.py."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import vnav_v4l2 as V
import vnav_capture as C


class TestCaptureBackend(unittest.TestCase):
    def test_struct_layout_matches_kernel_on_64bit(self):
        self.assertEqual(V.C.sizeof(V._Buffer), 88)
        self.assertEqual(V.C.sizeof(V._Format), 208)
        self.assertEqual(V.C.sizeof(V._ReqBuffers), 20)

    def test_ioctl_numbers_match_kernel_headers(self):
        self.assertEqual(V.VIDIOC_QUERYBUF, 0xC0585609)
        self.assertEqual(V.VIDIOC_DQBUF, 0xC0585611)
        self.assertEqual(V.VIDIOC_S_FMT, 0xC0D05605)

    def test_unknown_backend_refused(self):
        with self.assertRaises(ValueError):
            C.open_capture({"profile_id": "x", "capture": {"backend": "bogus"}})


if __name__ == "__main__":
    unittest.main()

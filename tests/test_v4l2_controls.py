"""V4L2 control access layout and ioctl numbers (no camera needed). Fails before the change (no get/set_control)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import vnav_v4l2 as V


class TestV4l2Controls(unittest.TestCase):
    def test_control_struct_and_ioctls_match_kernel_header(self):
        self.assertEqual(V.C.sizeof(V._Control), 8)
        self.assertEqual(V.VIDIOC_G_CTRL, 0xC008561B)    # _IOWR('V', 27, 8 bytes)
        self.assertEqual(V.VIDIOC_S_CTRL, 0xC008561C)    # _IOWR('V', 28, 8 bytes)

    def test_control_ids_are_the_ov9281_ones(self):
        self.assertEqual(V.CTRL_EXPOSURE, 0x00980911)
        self.assertEqual(V.CTRL_ANALOGUE_GAIN, 0x009E0903)


    @unittest.skipUnless(os.path.exists("/dev/video0"), "needs the OV9281 at /dev/video0")
    def test_set_and_read_back_on_the_camera_defaults(self):
        # Setting the controls to their current (default) values changes nothing; the read-back must match.
        cam = V.V4L2Mono("/dev/video0", 1280, 800)
        try:
            e0 = V.get_control(cam.fd, V.CTRL_EXPOSURE)
            g0 = V.get_control(cam.fd, V.CTRL_ANALOGUE_GAIN)
            self.assertEqual(V.set_control(cam.fd, V.CTRL_EXPOSURE, e0), e0)
            self.assertEqual(V.get_control(cam.fd, V.CTRL_EXPOSURE), e0)
            self.assertEqual(V.get_control(cam.fd, V.CTRL_ANALOGUE_GAIN), g0)
        finally:
            cam.close()


if __name__ == "__main__":
    unittest.main()

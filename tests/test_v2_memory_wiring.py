"""A7 memory product-path wiring (Session 1, 28 Nov 2026): keyframe rules, VPS priority, band, a synthetic displacement recovered
through Session 2's relative_displacement, and the intake gate. The runners are OFF by default (VNAV_MEMORY_FIX)."""
import math, os, sys, unittest
import numpy as np
import cv2
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.flight_memory.wiring import MemoryWiring, euler_to_R, KF_SPACING_M  # noqa: E402

F = 933.3


def texture(seed=3, h=1400, w=1400):
    rng = np.random.default_rng(seed)
    img = (rng.random((h, w)) * 255).astype(np.uint8)
    return cv2.GaussianBlur(img, (3, 3), 0)


def shifted(img, dx_px, dy_px=0):
    M = np.float32([[1, 0, -dx_px], [0, 1, -dy_px]])          # content moves left for a vehicle moving east
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def crop(img, h=400, w=640):
    y0 = (img.shape[0] - h) // 2
    x0 = (img.shape[1] - w) // 2
    return np.ascontiguousarray(img[y0:y0 + h, x0:x0 + w])


class TestAttitude(unittest.TestCase):
    def test_level_attitude_is_identity(self):
        self.assertTrue(np.allclose(euler_to_R(0.0, 0.0, 0.0), np.eye(3)))

    def test_yaw_is_a_rotation_about_down(self):
        R = euler_to_R(0.0, 0.0, math.pi / 2)
        self.assertTrue(np.allclose(R @ np.array([1.0, 0.0, 0.0]), [0.0, 1.0, 0.0], atol=1e-9))


class TestKeyframeRules(unittest.TestCase):
    def setUp(self):
        self.w = MemoryWiring(F)
        self.w.on_attitude(0.0, 0.0, 0.0)
        self.w.on_frame(crop(texture()), 0.0)

    def test_no_keyframe_below_60_m(self):
        self.w.on_agl(40.0)
        self.assertFalse(self.w.on_estimate(1.0, 0.0, 0.0, 2.0))

    def test_keyframe_at_60_m_and_then_only_after_35_m(self):
        self.w.on_agl(100.0)
        self.assertTrue(self.w.on_estimate(1.0, 0.0, 0.0, 2.0))
        self.assertFalse(self.w.on_estimate(2.0, 10.0, 0.0, 2.0))
        self.assertTrue(self.w.on_estimate(3.0, KF_SPACING_M + 1.0, 0.0, 2.0))

    def test_no_keyframe_without_attitude_or_frame(self):
        w = MemoryWiring(F)
        w.on_agl(100.0)
        self.assertFalse(w.on_estimate(1.0, 0.0, 0.0, 2.0))


class TestVpsPriorityAndBand(unittest.TestCase):
    def setUp(self):
        self.w = MemoryWiring(F)
        self.w.on_attitude(0.0, 0.0, 0.0)
        img = texture()
        self.w.on_frame(crop(img), 0.0)
        self.w.on_agl(100.0)
        self.w.on_estimate(0.5, 0.0, 0.0, 2.0)

    def test_no_memory_fix_above_the_vps_band(self):
        self.w.on_agl(200.0)
        self.assertIsNone(self.w.try_fix(5.0, 0.0, 0.0, 2.0))

    def test_vps_has_priority_for_one_second(self):
        self.w.on_vps_accepted(5.0)
        self.assertIsNone(self.w.try_fix(5.5, 0.0, 0.0, 2.0))


class TestDisplacementAndGate(unittest.TestCase):
    def _wiring(self, agl=100.0):
        w = MemoryWiring(F)
        w.on_attitude(0.0, 0.0, 0.0)
        big = texture()
        w.on_agl(agl)
        w.on_frame(crop(big), 0.0)
        w.on_estimate(0.5, 0.0, 0.0, 2.0)                    # keyframe at (0, 0), the centre of the texture
        return w, big

    def test_a_20_m_east_displacement_is_recovered_and_accepted(self):
        w, big = self._wiring(100.0)
        gsd = 100.0 / F
        dx = 20.0 / gsd                                       # 20 m east = 187 px
        w.on_frame(crop(shifted(big, dx)), 10.0)
        res = w.try_fix(10.0, 19.0, 0.5, 2.0)                  # the estimate is 1 m off the true 20 m
        self.assertIsNotNone(res)
        self.assertTrue(res["accepted"], res)
        self.assertLess(abs(res["east"] - 20.0), 3.0)
        self.assertLess(abs(res["north"]), 3.0)
        self.assertAlmostEqual(res["match_sigma"], 2.0 + 0.01 * 20.0, delta=0.5)

    def test_a_candidate_far_from_the_estimate_is_gated_out(self):
        w, big = self._wiring(100.0)
        w.on_frame(crop(shifted(big, 20.0 / (100.0 / F))), 10.0)
        # the estimate is 60 m east, inside the footprint reach (so a candidate is considered) but 40 m from the 20 m match: gate 30 m
        res = w.try_fix(10.0, 60.0, 0.0, 2.0)
        self.assertIsNotNone(res)
        self.assertFalse(res["accepted"])
        self.assertEqual(res["reason"], "GATE")


if __name__ == "__main__":
    unittest.main()

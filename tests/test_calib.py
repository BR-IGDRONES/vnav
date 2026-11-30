import os, sys, tempfile, unittest, json
import numpy as np, cv2, yaml
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_calib as c
import vnav_profile as vp

K_TRUE = np.array([[900.0, 0, 479.5], [0, 900.0, 269.5], [0, 0, 1]])
D_TRUE = np.array([-0.28, 0.09, 0.0005, -0.0007, -0.02])
SIZE = (960, 540)


class TestBoard(unittest.TestCase):
    def test_board_geometry(self):
        b = c.make_board()
        self.assertEqual(b.getChessboardCorners().shape[0], (c.BOARD_SPEC["squares_x"] - 1) * (c.BOARD_SPEC["squares_y"] - 1))
        pts = b.getChessboardCorners()
        self.assertAlmostEqual(float(pts[:, 0].max()), 6 * 0.05, places=6)   # 6 inner corners across 50 mm squares

    def test_printable_png_has_exact_physical_size(self):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "board.png")
            info = c.render_board_png(path, dpi=150)
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            self.assertEqual(img.shape, (info["height_px"], info["width_px"]))
            self.assertAlmostEqual(info["width_px"] / 150 * 25.4, 370.0, delta=0.5)   # 350 mm board + 2 x 10 mm margin
        finally:
            import shutil; shutil.rmtree(tmp)


class TestRenderAndDetect(unittest.TestCase):
    def test_detection_matches_ground_truth_projection(self):
        tpl = c._board_template()
        rng = np.random.default_rng(4)
        errs = []
        for k in range(6):
            rv, tv = c.random_pose(rng, K=K_TRUE, size=SIZE)
            img = c.render_view(tpl, K_TRUE, D_TRUE, rv, tv, SIZE, noise_sd=1.0, seed=k)
            d = c.detect(img)
            self.assertIsNotNone(d)
            obj, imgp, _ = d
            proj, _ = cv2.projectPoints(obj, rv, tv, K_TRUE, D_TRUE)
            errs.append(np.mean(np.linalg.norm(imgp - proj.reshape(-1, 2), axis=1)))
        self.assertLess(float(np.mean(errs)), 0.6)     # renderer convention + detector precision


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tpl = c._board_template(); rng = np.random.default_rng(0)
        cls.imgs = []
        for k in range(16):
            rv, tv = c.random_pose(rng, K=K_TRUE, size=SIZE)
            cls.imgs.append(c.render_view(tpl, K_TRUE, D_TRUE, rv, tv, SIZE, noise_sd=1.5, seed=50 + k))
        cls.tmp = tempfile.mkdtemp()
        cls.rep = c.run_pipeline(cls.imgs, SIZE, cls.tmp, {"profile_id": "SYNTHETIC_test", "calibration_status": "SYNTHETIC"})

    @classmethod
    def tearDownClass(cls):
        import shutil; shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_detection_rate(self):
        self.assertGreaterEqual(self.rep["detection_rate"], 0.9)

    def test_recovers_focal_length_within_1_percent(self):
        fx = self.rep["standard"]["K"][0][0]
        self.assertLess(abs(fx - 900.0) / 900.0, 0.01)

    def test_fit_and_holdout_errors(self):
        self.assertLess(self.rep["standard"]["fit_rms_px"], 0.5)
        self.assertLess(self.rep["standard"]["holdout_rms_px"], 0.5)   # MoP v2.0 (C1)

    def test_yaml_is_versioned_and_complete(self):
        with open(os.path.join(self.tmp, "calibration_standard.yaml")) as fh:
            y = yaml.safe_load(fh)
        for key in ("version", "created", "meta", "model", "image_size", "K", "D", "fit_rms_px", "holdout_rms_px",
                    "straight_line_px", "coverage", "uncalibrated"):
            self.assertIn(key, y)
        self.assertEqual(y["model"], "standard")
        self.assertEqual(y["meta"]["profile_id"], "SYNTHETIC_test")

    def test_envelope_formulas(self):
        prof = vp.load_profile("imx477_35mm_nominal_f3m_F4")
        env = c.envelope_from_calibration(np.array([[11290.32, 0, 959.5], [0, 11290.32, 539.5], [0, 0, 1]]), prof)
        self.assertAlmostEqual(env["vps_lower_agl_m_footprint_200m"], 1176.1, delta=0.5)   # Module H: 200 m x f_px / 1920
        self.assertAlmostEqual(env["vps_upper_agl_m_0.5mpx"], 5645.2, delta=0.5)
        self.assertGreater(env["blur_speed_limit_m_s"]["agl_100m_exposure_cap"], 0)

    def test_bench_criteria_logic(self):
        ok = c.passes_bench_criteria({"fit_rms_px": 0.3, "holdout_rms_px": 0.4}, {"before_px": 0.5, "after_px": 0.2}, 12)
        self.assertTrue(ok["passed"])
        bad = c.passes_bench_criteria({"fit_rms_px": 0.9, "holdout_rms_px": 0.4}, {"before_px": 0.5, "after_px": 0.2}, 12)
        self.assertFalse(bad["passed"])
        # MoP v2.0 (C1): held-out must be below 0.5 px; 0.6 px fails
        bad2 = c.passes_bench_criteria({"fit_rms_px": 0.3, "holdout_rms_px": 0.6}, {"before_px": 0.5, "after_px": 0.2}, 12)
        self.assertFalse(bad2["passed"])


if __name__ == "__main__":
    unittest.main()

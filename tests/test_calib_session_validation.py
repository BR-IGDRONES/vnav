import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import vnav_calib


class TestCalibrationSessionValidation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        cv2.imwrite(str(self.path / "a.png"), np.zeros((8, 10), np.uint8))
        self.index = {"meta":{"size":[10,8],"frames_kept":1},"frames":[{"file":"a.png","pts_ns":1,"seq":0}]}

    def tearDown(self):
        self.tmp.cleanup()

    def write_index(self):
        (self.path / "index.json").write_text(json.dumps(self.index))

    def test_valid_session_loads(self):
        self.write_index()
        meta, images = vnav_calib.load_calibration_session(str(self.path))
        self.assertEqual(meta["size"], [10,8])
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0].shape, (8,10))

    def test_missing_or_corrupt_image_fails_with_path(self):
        self.write_index(); (self.path / "a.png").unlink()
        with self.assertRaisesRegex(ValueError, "a.png"):
            vnav_calib.load_calibration_session(str(self.path))

    def test_dimension_mismatch_fails(self):
        cv2.imwrite(str(self.path / "a.png"), np.zeros((7,10), np.uint8)); self.write_index()
        with self.assertRaisesRegex(ValueError, "shape/dtype mismatch"):
            vnav_calib.load_calibration_session(str(self.path))

    def test_rejects_path_traversal_and_bad_timestamp(self):
        self.index["frames"][0]["file"]="../a.png"; self.write_index()
        with self.assertRaisesRegex(ValueError, "relative image path"):
            vnav_calib.load_calibration_session(str(self.path))
        self.index["frames"][0]["file"]="a.png"; self.index["frames"][0]["pts_ns"]=-1; self.write_index()
        with self.assertRaisesRegex(ValueError, "pts_ns"):
            vnav_calib.load_calibration_session(str(self.path))

    def test_rejects_count_mismatch(self):
        self.index["meta"]["frames_kept"]=2; self.write_index()
        with self.assertRaisesRegex(ValueError, "frames_kept"):
            vnav_calib.load_calibration_session(str(self.path))


if __name__ == "__main__":
    unittest.main()

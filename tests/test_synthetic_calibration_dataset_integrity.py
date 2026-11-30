import json
from pathlib import Path
import unittest

import cv2

ROOT = Path(__file__).resolve().parents[1]


class TestSyntheticCalibrationDatasetIntegrity(unittest.TestCase):
    def test_indexed_synthetic_images_decode_at_consistent_dimensions(self):
        folder = ROOT / "logs/calib/SYNTH_session_test"
        index = json.loads((folder / "index.json").read_text())
        self.assertEqual(index["meta"]["profile_id"], "SYNTHETIC_test")
        self.assertEqual(index["meta"]["frames_kept"], 30)
        shapes = set()
        for row in index["frames"]:
            image = cv2.imread(str(folder / row["file"]), cv2.IMREAD_GRAYSCALE)
            self.assertIsNotNone(image, row["file"])
            shapes.add(image.shape)
        self.assertEqual(shapes, {(540, 960)})

    def test_synthetic_timestamps_are_not_mislabelled_as_hardware_time(self):
        folder = ROOT / "logs/calib/SYNTH_session_test"
        index = json.loads((folder / "index.json").read_text())
        self.assertTrue(all(row["recv_monotonic_ns"] == 0 for row in index["frames"]))
        self.assertTrue(all("pts_ns" in row for row in index["frames"]))


if __name__ == "__main__":
    unittest.main()

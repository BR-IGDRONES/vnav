import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import texture, shift, W, H
import vnav_tracker as vt


class TestHealthFlag(unittest.TestCase):
    def test_flags(self):
        self.assertEqual(vt.health_flag(120, 1.0, 1.0), "GOOD")
        self.assertEqual(vt.health_flag(50, 1.0, 1.0), "LOW_TEXTURE")
        self.assertEqual(vt.health_flag(10, 1.0, 1.0), "LOST")
        self.assertEqual(vt.health_flag(120, 0.5, 1.0), "LOW_TEXTURE")   # inlier ratio below 0.6
        self.assertEqual(vt.health_flag(120, 1.0, 0.5), "LOW_TEXTURE")   # forward-backward survival below 0.6


class TestTracker(unittest.TestCase):
    def test_uniform_image_gives_no_tracks_and_lost(self):
        t = vt.FeatureTracker()
        for _ in range(5):
            r = t.update(np.full((H, W), 128, np.uint8))
        self.assertEqual(r["tracked"], 0)
        self.assertEqual(r["flag"], "LOST")

    def test_static_texture_is_good_and_accurate(self):
        img = texture()
        t = vt.FeatureTracker()
        for _ in range(12):
            r = t.update(img)
        self.assertEqual(r["flag"], "GOOD")
        self.assertGreater(r["persistent"], 60)
        self.assertEqual(r.get("static_removed", 0), 0)     # dominant motion zero: no static removals

    def test_known_translation_is_tracked_accurately(self):
        base = texture(seed=5)
        t = vt.FeatureTracker()
        errs = []
        for s in range(12):
            frame = shift(base, 3 * s, 0)
            r = t.update(frame)
            for tr in t.tracks:
                if len(tr) >= 4:
                    s0 = s - (len(tr) - 1)
                    gt = (tr[0][0] + 3 * s - 3 * s0, tr[0][1])
                    errs.append(np.hypot(tr[-1][0] - gt[0], tr[-1][1] - gt[1]))
        self.assertGreater(len(errs), 50)
        self.assertLess(float(np.median(errs)), 0.1)

    def test_track_age_is_bounded(self):
        base = texture(seed=7)
        t = vt.FeatureTracker(max_age=15, max_age_min=8)
        for s in range(40):
            t.update(shift(base, 1 * s, 0))
            self.assertTrue(all(len(tr) <= 15 for tr in t.tracks), "a track exceeded the age limit")

    def test_static_mask_excludes_detection(self):
        img = texture(seed=9)
        mask = np.zeros((H, W), np.uint8)
        mask[100:300, 200:500] = 1
        t = vt.FeatureTracker(static_mask=mask)
        r = t.update(img)
        pts = np.array([tr[0] for tr in t.tracks])
        inside = sum(1 for x, y in pts if mask[int(y), int(x)])
        self.assertEqual(inside, 0)
        self.assertGreater(r["tracked"], 0)

    def test_fixed_patch_in_image_is_removed(self):
        base = texture(seed=11)
        patch = base[50:150, 600:750].copy()
        t = vt.FeatureTracker()
        removed = 0
        for s in range(14):
            frame = shift(base, 3 * s, 0).copy()
            frame[200:300, 300:450] = patch              # fixed in the image, not on the scene
            r = t.update(frame)
            removed += r.get("static_removed", 0) + r.get("consistency_removed", 0)
        self.assertGreater(removed, 0, "features on a fixed patch were not removed")

    def test_digest_is_deterministic(self):
        img = texture(seed=13)
        def run():
            t = vt.FeatureTracker()
            out = []
            for s in range(6):
                r = t.update(shift(img, s, 0))
                out.append(vt.result_digest(s, r, t.tracks))
            return "".join(out)
        self.assertEqual(run(), run())


if __name__ == "__main__":
    unittest.main()

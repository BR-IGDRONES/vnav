"""Render on demand (speed item 1): the north-up warp for VPS must equal the warp that process_attitude makes.
Fails before the fix (no warp_north_up)."""
import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import vnav_vio as vio
import vnav_world as vw


class TestRenderOnDemand(unittest.TestCase):
    def test_warp_matches_process_attitude_warp(self):
        world, _ = vw.make_world(size_px=(600, 600), r_m_per_px=0.5, seed=3)
        K = np.array([[448.0, 0, 319.5], [0, 448.0, 199.5], [0, 0, 1.0]])
        img = vw.render_view(world, -75.0, 75.0, 0.5, K, (640, 400), (0.0, 0.0, 120.0),
                             roll=0.02, pitch=-0.03, yaw=0.1, noise_sd=0.0, seed=1)
        att = (0.02, -0.03, 0.1)
        v = vio.InterimVio(448.0, track_scale=0.5, E0=0.0, N0=0.0)
        v.process_attitude(img, 0, 120.0, att, cx=319.5, cy=199.5)
        ref = v.last_warped.copy()
        got = vio.warp_north_up(img, 448.0, att, cx=319.5, cy=199.5)
        self.assertEqual(got.shape, ref.shape)
        self.assertTrue(np.array_equal(got, ref), "warp_north_up must equal process_attitude's warp")


if __name__ == "__main__":
    unittest.main()

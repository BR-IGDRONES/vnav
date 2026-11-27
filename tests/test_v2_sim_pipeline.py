"""Pipeline and world tests: determinism of the pure pipeline, the synthetic renderer, route generator."""
import os, sys, unittest

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from sim.v2.world import World, render_view, route_points  # noqa: E402
from sim.v2.pipeline import Pipeline, Input  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402


def inputs(n=40):
    out = []
    for i in range(n):
        t = i * 0.5
        out.append(Input(t_s=t, vio=(0.5, 0.0, True), fix=(0.5 * (i + 1), 0.0, 0.8) if i % 2 == 0 else None))
    return out


class TestPipelineDeterminism(unittest.TestCase):
    def test_same_inputs_same_outputs_bit_for_bit(self):
        def run():
            p = Pipeline(FusionParams(seed=5, n_particles=300))
            return [(o.east_m, o.north_m, o.sigma_h_m, o.ladder) for o in (p.tick(x) for x in inputs())]
        self.assertEqual(run(), run())

    def test_gps_input_stops_when_ladder_says_no_fix(self):
        p = Pipeline(FusionParams(seed=6, n_particles=300, coast_lost_s=1.0, coast_degraded_s=0.5,
                                  recovery_confirm_s=1.0, min_dwell_s=0.2))
        last = None
        for i in range(60):
            last = p.tick(Input(t_s=i * 0.5, vio=(0.0, 0.0, False), fix=None))
        self.assertIn(last.ladder, ("L4", "L5", "L3", "L2"))
        if last.ladder in ("L4", "L5"):
            self.assertIsNone(last.gps_input)


class TestWorld(unittest.TestCase):
    def test_render_is_deterministic(self):
        w = World(size_px=800, seed=3)
        a = render_view(w, 0.0, 0.0, 300.0, 900.0)
        b = render_view(w, 0.0, 0.0, 300.0, 900.0)
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual(a.shape, (240, 320))

    def test_render_moves_with_position(self):
        w = World(size_px=800, seed=3)
        a = render_view(w, 0.0, 0.0, 300.0, 900.0)
        b = render_view(w, 30.0, 0.0, 300.0, 900.0)
        self.assertFalse(np.array_equal(a, b))

    def test_route_is_constant_speed_and_ends_at_last_waypoint(self):
        pts = list(route_points([(0.0, 0.0), (100.0, 0.0)], speed_mps=10.0, dt_s=0.5))
        self.assertAlmostEqual(pts[-1][1], 100.0, places=6)
        steps = [np.hypot(pts[i + 1][1] - pts[i][1], pts[i + 1][2] - pts[i][2]) for i in range(len(pts) - 1)]
        self.assertAlmostEqual(max(steps), 5.0, places=6)


if __name__ == "__main__":
    unittest.main()

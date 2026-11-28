"""Fusion restarted in the air (28 Nov 2026, the fusion fault flight gate10-fault-fusion-truth): the estimate starts at the take-off
point, 138 m from the vehicle, with a 6 m protection level, and GPS_INPUT was sent. A restarted-in-air pipeline sends nothing until
its first accepted fix. In a normal start (on the ground) nothing changes."""
import os
import sys
import unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.pipeline import Input, Pipeline  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402


class TestRestartInAir(unittest.TestCase):
    def test_restarted_in_the_air_sends_nothing_until_a_fix(self):
        p = Pipeline(FusionParams(seed=3, n_particles=200), init_en=(0.0, 0.0), t0=0.0)
        p.require_fix = True
        out = p.tick(Input(t_s=0.2, vio=(0.1, 0.0, True), fix=None, agl_m=120.0))
        self.assertIsNone(out.gps_input)
        out = p.tick(Input(t_s=0.4, vio=(0.1, 0.0, True), fix=(5.0, 0.0, 2.0), agl_m=120.0))
        self.assertFalse(p.require_fix)
        self.assertIsNotNone(out.gps_input)

    def test_normal_start_is_unchanged(self):
        p = Pipeline(FusionParams(seed=3, n_particles=200), init_en=(0.0, 0.0), t0=0.0)
        out = p.tick(Input(t_s=0.2, vio=(0.0, 0.0, True), fix=None, agl_m=0.5))
        self.assertIsNotNone(out.gps_input)


if __name__ == "__main__":
    unittest.main()

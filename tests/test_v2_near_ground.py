"""Near-ground behaviour (found 28 Nov 2026: the map-shift run kept streaming positions after touchdown, as in D-022).
Below NEAR_GROUND_AGL_M the published horizontal position is held still and the sent velocity is zero, whatever the VIO
says, and it still holds when the VIO stream pauses. Above the threshold the pipeline behaves as before (control)."""
import os, random, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.pipeline import NEAR_GROUND_AGL_M, Input, Pipeline  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402


def run(agl, vio_fn, ticks=60, seed=5):
    p = Pipeline(FusionParams(seed=seed, n_particles=300), init_en=(0.0, 0.0), t0=0.0)
    rng = random.Random(seed)
    out = []
    for k in range(ticks):
        t = 0.1 * (k + 1)
        out.append(p.tick(Input(t_s=t, vio=vio_fn(rng, k), fix=None, agl_m=agl)))
    return out


def noisy_motion(rng, k):
    return (0.3 + rng.gauss(0, 0.3), -0.2 + rng.gauss(0, 0.3), True)     # VIO reports motion (jitter) on the ground


class TestNearGround(unittest.TestCase):
    def test_threshold_is_a_few_metres(self):
        self.assertGreater(NEAR_GROUND_AGL_M, 1.0)
        self.assertLess(NEAR_GROUND_AGL_M, 5.0)

    def test_on_the_ground_position_is_held_and_velocity_zero(self):
        out = run(agl=0.5, vio_fn=noisy_motion)
        self.assertTrue(all(o.gps_input is None or (o.gps_input["ve"] == 0.0 and o.gps_input["vn"] == 0.0)
                            for o in out), "velocity sent while near the ground")
        steps = [((b.east_m - a.east_m) ** 2 + (b.north_m - a.north_m) ** 2) ** 0.5 for a, b in zip(out, out[1:])]
        self.assertLess(sum(steps) / len(steps), 0.05, "position moved while near the ground")

    def test_paused_vio_stream_near_the_ground_holds_position(self):
        out = run(agl=1.0, vio_fn=lambda rng, k: None)
        steps = [((b.east_m - a.east_m) ** 2 + (b.north_m - a.north_m) ** 2) ** 0.5 for a, b in zip(out, out[1:])]
        self.assertLess(max(steps), 0.2)
        self.assertTrue(all(o.gps_input is None or o.gps_input["ve"] == 0.0 for o in out))

    def test_control_above_the_threshold_follows_the_vio(self):
        out = run(agl=60.0, vio_fn=lambda rng, k: (0.3, 0.0, True), ticks=40)
        self.assertGreater(out[-1].east_m, 2.0)                 # the estimate moves with the VIO when airborne


if __name__ == "__main__":
    unittest.main()

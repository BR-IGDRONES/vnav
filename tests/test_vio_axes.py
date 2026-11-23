"""VIO axis and scale test (SYNTHETIC render, calculated OV9281 2.8 mm profile geometry).
East moves must increase E, north moves must increase N, and the total distance must be within 2 %.
Attitude changes (roll, pitch, yaw) are applied during the walk: the attitude-compensated VIO must
remove them. SYNTHETIC: not a flight result."""
import os, sys, math, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_vio as vio
import vnav_world as vw

F_PX = 933.3333333333333          # OV9281 2.8 mm calculated: 2.8 / 0.003
W, H = 1280, 800
CX, CY = 639.5, 399.5
AGL = 160.0
E0, N_TOP, R = -375.0, 375.0, 0.5


def _world():
    world, _ = vw.make_world(size_px=(1500, 1500), r_m_per_px=R, seed=1)
    return world


class TestVioAxes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = _world()
        cls.K = np.array([[F_PX, 0, CX], [0, F_PX, CY], [0, 0, 1.0]])

    def _walk(self, steps, att_of_step):
        """steps: list of (dE, dN) per frame. att_of_step(k) -> (roll, pitch, yaw) rad. Returns VIO (E, N)."""
        v = vio.InterimVio(F_PX, track_scale=0.5, E0=0.0, N0=0.0)
        E, N = 0.0, 0.0
        t_ns = 0
        for k in range(len(steps) + 1):
            E_true, N_true = (sum(s[0] for s in steps[:k]), sum(s[1] for s in steps[:k]))
            att = att_of_step(k)
            img = vw.render_view(self.world, E0, N_TOP, R, self.K, (W, H), (E_true, N_true, AGL),
                                 roll=att[0], pitch=att[1], yaw=att[2], noise_sd=2.0, seed=k)
            s, dE, dN = v.process_attitude(img, t_ns, AGL, att, cx=CX, cy=CY)
            t_ns += int(0.1 * 1e9)
        return s.E, s.N

    def test_east_increases_E(self):
        steps = [(0.6, 0.0)] * 10
        E, N = self._walk(steps, lambda k: (0.0, 0.0, 0.0))
        self.assertGreater(E, 0.0, "east move must increase E")
        self.assertLess(abs(E - 6.0) / 6.0, 0.02, f"E scale error above 2 %: estimated {E:.3f} m for 6.0 m")
        self.assertLess(abs(N), 0.1, f"no north motion expected, got {N:.3f} m")

    def test_north_increases_N(self):
        steps = [(0.0, 0.6)] * 10
        E, N = self._walk(steps, lambda k: (0.0, 0.0, 0.0))
        self.assertGreater(N, 0.0, "north move must increase N")
        self.assertLess(abs(N - 6.0) / 6.0, 0.02, f"N scale error above 2 %: estimated {N:.3f} m for 6.0 m")
        self.assertLess(abs(E), 0.1, f"no east motion expected, got {E:.3f} m")

    def test_north_walk_with_attitude_changes(self):
        """Pitch and roll changes of 1.5-2 deg while flying north must not appear as motion."""
        steps = [(0.0, 0.6)] * 10
        def att(k):
            return (math.radians(2.0 * math.sin(k)), math.radians(1.5 * math.cos(k)), math.radians(3.0 * k))
        E, N = self._walk(steps, att)
        self.assertLess(abs(N - 6.0) / 6.0, 0.02, f"N error with attitude changes above 2 %: {N:.3f} m for 6.0 m")
        self.assertLess(abs(E), 0.2, f"attitude leaked into E: {E:.3f} m")


    def test_large_attitude_swings(self):
        """Closed-loop-like attitude: roll/pitch swings of 8-10 deg and yaw up to 20 deg per walk.
        The warp border must not bias the translation (valid-pixel mask)."""
        steps = [(0.0, 0.5)] * 12
        def att(k):
            return (math.radians(9.0 * math.sin(1.3 * k)), math.radians(8.0 * math.cos(0.9 * k)),
                    math.radians(20.0 * math.sin(0.7 * k)))
        E, N = self._walk(steps, att)
        self.assertLess(abs(N - 6.0) / 6.0, 0.02, f"N error under large attitude swings above 2 %: {N:.3f} m for 6.0 m")
        self.assertLess(abs(E), 0.2, f"attitude leaked into E: {E:.3f} m")

if __name__ == "__main__":
    unittest.main()

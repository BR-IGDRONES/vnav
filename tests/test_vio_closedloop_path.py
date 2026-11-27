"""VIO checks through the SAME mapping the closed loop uses: sitl/closed_loop_v7.py ren_att(roll, pitch, yaw_ned)
= (roll, -pitch, pi/2 - yaw_ned). SYNTHETIC renders, calculated OV9281 2.8 mm geometry. Not flight data."""
import os, sys, math, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import cv2
import vnav_vio as vio
import vnav_world as vw

F_PX = 933.3333333333333
W, H, CX, CY = 1280, 800, 639.5, 399.5
AGL, R = 160.0, 0.5
T_AGL = 160.0
E0, N_TOP = -375.0, 375.0


def ren_att(roll, pitch, yaw_ned):
    """Copy of the closed-loop mapping (keep in sync with sitl/closed_loop_v7.py). Sign fixed 23 Nov 2026."""
    return (-roll, pitch, math.pi / 2 - yaw_ned)


def _world():
    world, _ = vw.make_world(size_px=(1500, 1500), r_m_per_px=R, seed=1)
    return world


class TestClosedLoopPath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = _world()
        cls.K = np.array([[F_PX, 0, CX], [0, F_PX, CY], [0, 0, 1.0]])

    def walk(self, legs, yaw_ned, roll=0.0, pitch=0.0, agl=AGL):
        """legs: list of (dE, dN) per frame step, constant yaw_ned/roll/pitch. Returns (truthE, truthN, vioE, vioN)."""
        v = vio.InterimVio(F_PX, track_scale=0.5, E0=0.0, N0=0.0)
        att = ren_att(roll, pitch, yaw_ned)
        E = N = 0.0; t = 0
        for k in range(len(legs) + 1):
            img = vw.render_view(self.world, E0, N_TOP, R, self.K, (W, H), (E, N, agl),
                                 roll=att[0], pitch=att[1], yaw=att[2], noise_sd=2.0, seed=k)
            s, _, _ = v.process_attitude(img, t, agl, att, cx=CX, cy=CY); t += int(0.2e9)
            if k < len(legs):
                E += legs[k][0]; N += legs[k][1]
        return E, N, s.E, s.N

    def test_heading_sweep_north_then_east(self):
        """Headings 0, 90, 180, 270 deg (NED): 10 m north then 10 m east at constant altitude.
        VIO must match the physical displacement within 2 % at every heading."""
        for hdg_deg in (0, 90, 180, 270):
            yaw = math.radians(hdg_deg)
            for leg, axis in (([(0.0, 0.5)] * 20, "N"), ([(0.5, 0.0)] * 20, "E")):
                tE, tN, vE, vN = self.walk(leg, yaw)
                if axis == "N":
                    self.assertLess(abs(vN - tN) / tN, 0.02, f"heading {hdg_deg}: N {vN:.3f} vs truth {tN:.3f}")
                    self.assertLess(abs(vE), 0.1, f"heading {hdg_deg}: spurious E {vE:.3f}")
                else:
                    self.assertLess(abs(vE - tE) / tE, 0.02, f"heading {hdg_deg}: E {vE:.3f} vs truth {tE:.3f}")
                    self.assertLess(abs(vN), 0.1, f"heading {hdg_deg}: spurious N {vN:.3f}")

    def test_tilt_creates_no_motion(self):
        """Nose-down pitch and right-wing-down roll at a fixed position must not create motion."""
        for roll, pitch in ((0.0, math.radians(-4)), (math.radians(4), 0.0)):
            _, _, vE, vN = self.walk([(0.0, 0.0)] * 12, 0.0, roll=roll, pitch=pitch)
            self.assertLess(abs(vE), 0.05, f"tilt roll={math.degrees(roll)} pitch={math.degrees(pitch)}: E {vE:.3f}")
            self.assertLess(abs(vN), 0.05, f"tilt roll={math.degrees(roll)} pitch={math.degrees(pitch)}: N {vN:.3f}")

    def test_tilt_moves_ground_point_physically(self):
        """Ground point under the image centre (optical axis meets the ground, U = 0): nose-down moves it FORWARD,
        right-wing-down moves it to the RIGHT. Heading north: forward = N, right = E. Heading east: forward = E, right = S."""
        def gp(att):
            R_cw = vw.camera_rotation(*att)
            d = R_cw.T @ np.array([0, 0, 1.0])
            s_ = T_AGL / (-d[2])
            return d[0] * s_, d[1] * s_
        nose_down, wing_down = math.radians(-4), math.radians(4)
        e, n = gp(ren_att(0.0, nose_down, 0.0))
        self.assertGreater(n, 5.0, f"heading north, nose-down: ground point must move north (forward), got N={n:.2f}")
        self.assertLess(abs(e), 0.5)
        e, n = gp(ren_att(wing_down, 0.0, 0.0))
        self.assertGreater(e, 5.0, f"heading north, right-wing-down: ground point must move east (right), got E={e:.2f}")
        e, n = gp(ren_att(0.0, nose_down, math.pi / 2))
        self.assertGreater(e, 5.0, f"heading east, nose-down: ground point must move east (forward), got E={e:.2f}")
        e, n = gp(ren_att(wing_down, 0.0, math.pi / 2))
        self.assertLess(n, -5.0, f"heading east, right-wing-down: ground point must move south (right), got N={n:.2f}")

if __name__ == "__main__":
    unittest.main()

import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from helpers import ROOT
sys.path.insert(0, os.path.join(ROOT, "src"))
import vnav_health as vh
import vnav_mavlink as vm
import vnav_vio as vio
import vnav_world as vw
from pymavlink.dialects.v20 import common as cdia

S = 1_000_000_000
BAND = (201.6, 967.7)

class TestHealth(unittest.TestCase):
    def setUp(self):
        self.m = vh.HealthMonitor(BAND)
    def ev(self, **k):
        d = dict(t_ns=0, sigma_m=5.0, multimodal=False, vio_flag="GOOD", fix_age_s=1.0, agl_m=300.0, input_age_s=0.1)
        d.update(k); return self.m.evaluate(**d)
    def test_good(self):
        self.assertEqual(self.ev().state, "GOOD")
    def test_degraded_by_sigma(self):
        s = self.ev(sigma_m=20.0); self.assertEqual(s.state, "DEGRADED"); self.assertIn("sigma_above_good_threshold", s.reasons)
    def test_degraded_outside_vps_envelope(self):
        s = self.ev(agl_m=100.0); self.assertEqual(s.state, "DEGRADED"); self.assertFalse(s.vps_enabled)
        self.assertIn("coasting_on_vio", s.reasons)
    def test_lost_on_vio_failure_and_unrecovered_after_30s(self):
        self.assertEqual(self.ev(vio_flag="LOST", t_ns=0).state, "LOST")
        self.assertEqual(self.ev(vio_flag="LOST", t_ns=int(31 * S)).state, "UNRECOVERED")
    def test_lost_on_large_sigma_and_multimodal(self):
        self.assertEqual(self.ev(sigma_m=80.0).state, "LOST")
        self.assertEqual(self.ev(multimodal=True).state, "LOST")
    def test_companion_down(self):
        self.assertEqual(self.ev(input_age_s=3.0).state, "COMPANION_DOWN")

class TestGpsInput(unittest.TestCase):
    def setUp(self):
        self.mav = vm.make_mav()
    def roundtrip(self, msg):
        return cdia.MAVLink(None).decode(bytearray(msg.pack(self.mav)))
    def test_good_fix_carries_honest_accuracy(self):
        d = self.roundtrip(vm.build_gps_input(self.mav, 1, 12.97, 77.59, 920.0, 5.0, 8.0, 1.0, 2.0, 0.0, "GOOD", 10))
        self.assertEqual(d.fix_type, 3); self.assertEqual(d.horiz_accuracy, 5.0); self.assertEqual(d.ignore_flags, 0)
    def test_degraded_fix_carries_larger_accuracy(self):
        d = self.roundtrip(vm.build_gps_input(self.mav, 1, 12.97, 77.59, 920.0, 30.0, 40.0, 1.0, 2.0, 0.0, "DEGRADED", 10))
        self.assertEqual(d.horiz_accuracy, 30.0)
    def test_lost_sends_no_fix(self):
        d = self.roundtrip(vm.build_gps_input(self.mav, 1, None, None, 0, 0, 0, 0, 0, 0, "LOST", 0))
        self.assertEqual(d.fix_type, 0); self.assertEqual(d.ignore_flags, vm.IGNORE_ALL_NO_FIX)

class TestVioSigns(unittest.TestCase):
    """Camera moves east -> E grows; moves north -> N grows (nadir camera, image x = east, image y = south)."""
    @classmethod
    def setUpClass(cls):
        import vnav_profile as vp
        base = vp.synthetic_6mm_profile()
        fpx = 6.0 / base["config"]["pixel_pitch_mm_effective"]
        cls.fpx = fpx
        cls.K = np.array([[fpx, 0, 959.5], [0, fpx, 539.5], [0, 0, 1]])
        cls.world, _ = vw.make_world(size_px=(1200, 1200), r_m_per_px=0.5, seed=12)
    def run_move(self, dE, dN):
        # frames at two positions, 0.25 s apart, shifted by (dE, dN) at AGL 250 m
        v = vio.InterimVio(self.fpx, track_scale=0.5)
        f1 = vw.render_view(self.world, -300.0, 300.0, 0.5, self.K, (1920, 1080), (0.0, 0.0, 250.0), noise_sd=1.0, seed=1)
        f2 = vw.render_view(self.world, -300.0, 300.0, 0.5, self.K, (1920, 1080), (dE, dN, 250.0), noise_sd=1.0, seed=2)
        v.process(f1, 0, 250.0)
        s, _, _ = v.process(f2, int(0.25 * S), 250.0)
        return s
    def test_east_move_increases_E(self):
        s = self.run_move(2.0, 0.0)
        self.assertGreater(s.E, 1.0); self.assertLess(abs(s.N), 0.5)
    def test_north_move_increases_N(self):
        s = self.run_move(0.0, 2.0)
        self.assertGreater(s.N, 1.0); self.assertLess(abs(s.E), 0.5)

if __name__ == "__main__":
    unittest.main()

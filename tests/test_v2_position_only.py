"""Position-only GPS_INPUT configuration (Session 2's request, 28 Nov 2026): no horizontal velocity is sent, the autopilot
ignores it (VEL_HORIZ flag), and EK3_SRC1_VELXY is none. The BIT checks the read-back of that configuration."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.fc_bridge.core import FixInputs, gps_input_fields  # noqa: E402

VEL_HORIZ = 8


def fix(ve=1.5, vn=-0.5):
    return FixInputs(lat_deg=-35.36, lon_deg=149.16, alt_m=0.0, sigma_h_m=2.0, sigma_v_m=2.0, ve_mps=ve, vn_mps=vn,
                     ladder="L0", protection_level_m=3.0)


class TestPositionOnly(unittest.TestCase):
    def test_default_configuration_sends_velocity(self):
        f = gps_input_fields(fix(), 1, 1.7e9, 5.0)
        self.assertEqual((f["ve"], f["vn"]), (1.5, -0.5))
        self.assertFalse(f["ignore_flags"] & VEL_HORIZ)

    def test_position_only_sends_no_horizontal_velocity_and_flags_it_ignored(self):
        f = gps_input_fields(fix(), 1, 1.7e9, 5.0, velocity=False)
        self.assertEqual((f["ve"], f["vn"]), (0.0, 0.0))
        self.assertTrue(f["ignore_flags"] & VEL_HORIZ)
        self.assertTrue(f["ignore_flags"] & 1 and f["ignore_flags"] & 16 and f["ignore_flags"] & 128)  # vertical as before


class TestPositionOnlyBit(unittest.TestCase):
    def test_required_parameters_follow_the_configuration(self):
        from services.supervisor.runner import required_params
        self.assertEqual(required_params(velocity=True)["EK3_SRC1_VELXY"], 3)     # GPS
        self.assertEqual(required_params(velocity=False)["EK3_SRC1_VELXY"], 0)    # none


if __name__ == "__main__":
    unittest.main()

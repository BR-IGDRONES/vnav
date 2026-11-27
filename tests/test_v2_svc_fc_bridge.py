"""FC bridge tests: GPS_INPUT rules by ladder level, honest accuracy, encoding with pymavlink, signing-key
file checks, link watch and time-sync median."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.fc_bridge.core import (FixInputs, gps_input_fields, gps_week_and_ms, load_signing_key,  # noqa: E402
                                     LinkWatch, TimeSync)


def fi(level, sigma=1.5, pl=9.0):
    return FixInputs(lat_deg=-35.3, lon_deg=149.1, alt_m=584.0, sigma_h_m=sigma, sigma_v_m=2.0,
                     ve_mps=1.0, vn_mps=0.5, ladder=level, protection_level_m=pl)


class TestGpsInput(unittest.TestCase):
    def test_no_fix_at_dead_reckoning_and_land(self):
        self.assertIsNone(gps_input_fields(fi("L4"), 1, 1.7e9, 5))
        self.assertIsNone(gps_input_fields(fi("L5"), 1, 1.7e9, 5))

    def test_fix_sent_at_L0_to_L3(self):
        for lvl in ("L0", "L1", "L2", "L3"):
            f = gps_input_fields(fi(lvl), 1, 1.7e9, 5)
            self.assertIsNotNone(f, lvl)
            self.assertEqual(f["fix_type"], 3)

    def test_accuracy_is_never_a_fixed_perfect_value(self):
        f0 = gps_input_fields(fi("L0", sigma=0.2), 1, 1.7e9, 5)
        self.assertGreaterEqual(f0["horiz_accuracy"], 0.5)     # floor, not zero
        f1 = gps_input_fields(fi("L1", sigma=1.0, pl=30.0), 1, 1.7e9, 5)
        self.assertGreaterEqual(f1["horiz_accuracy"], 30.0 / 6.0)   # degraded: protection-level floor

    def test_non_finite_estimate_sends_nothing(self):
        bad = fi("L0")
        bad.lat_deg = float("nan")
        self.assertIsNone(gps_input_fields(bad, 1, 1.7e9, 5))

    def test_integer_scaling_of_lat_lon(self):
        f = gps_input_fields(fi("L0"), 1, 1.7e9, 5)
        self.assertEqual(f["lat"], round(-35.3 * 1e7))
        self.assertEqual(f["lon"], round(149.1 * 1e7))

    def test_gps_week_and_ms(self):
        # GPS-UTC is 18 s for dates after 1 Jan 2017 (the offset this module uses; a future leap second
        # changes it, recorded in docs/decisions.md). Properties: a week is 604800 s; ms stays in range.
        x = 1.7e9
        w1, ms1 = gps_week_and_ms(x)
        w2, ms2 = gps_week_and_ms(x + 604800)
        self.assertEqual(w2, w1 + 1)
        self.assertEqual(ms2, ms1)
        self.assertTrue(0 <= ms1 < 604800000)

    def test_encodes_with_pymavlink(self):
        from pymavlink.dialects.v20 import common as C
        from pymavlink import mavutil
        f = gps_input_fields(fi("L0"), 123456, 1.7e9, 5)
        mav = C.MAVLink(None, srcSystem=255, srcComponent=1)
        msg = mav.gps_input_encode(**f)
        raw = msg.pack(mav)
        self.assertGreater(len(raw), 0)
        self.assertIsNotNone(mavutil)


class TestSigningKey(unittest.TestCase):
    def _write(self, data, mode):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "k.key")
        with open(p, "wb") as fh:
            fh.write(data)
        os.chmod(p, mode)
        return p

    def test_loads_32_byte_raw_key(self):
        p = self._write(os.urandom(32), 0o600)
        self.assertEqual(len(load_signing_key(p)), 32)

    def test_loads_64_hex_key(self):
        p = self._write(os.urandom(32).hex().encode(), 0o600)
        self.assertEqual(len(load_signing_key(p)), 32)

    def test_rejects_group_or_world_readable(self):
        p = self._write(os.urandom(32), 0o644)
        with self.assertRaises(PermissionError):
            load_signing_key(p)

    def test_rejects_key_inside_repository(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "k.key")
        with open(p, "wb") as fh:
            fh.write(os.urandom(32))
        os.chmod(p, 0o600)
        with self.assertRaises(PermissionError):
            load_signing_key(p, repo_root=d)

    def test_rejects_wrong_length(self):
        p = self._write(b"short", 0o600)
        with self.assertRaises(ValueError):
            load_signing_key(p)


class TestLinkAndTime(unittest.TestCase):
    def test_link_lost_after_timeout(self):
        w = LinkWatch(timeout_s=2.0)
        self.assertTrue(w.lost(0.0))
        w.heartbeat(0.0)
        self.assertFalse(w.lost(1.9))
        self.assertTrue(w.lost(2.1))

    def test_timesync_median_resists_outlier(self):
        ts = TimeSync(window=5)
        for off in (1000, 1010, 990, 1005, 10_000_000):
            ts.add(ts1_ns=10, tc1_ns=10 + off, local_now_ns=0)
        self.assertLess(abs(ts.offset_ns() - 1005), 20)


if __name__ == "__main__":
    unittest.main()


class TestDilution(unittest.TestCase):
    def test_hdop_vdop_provided_and_vertical_fields_ignored(self):
        # MAVLink GPS_INPUT_IGNORE_FLAG_*: ALT=1, HDOP=2, VDOP=4, VEL_HORIZ=8, VEL_VERT=16, SPEED_ACC=32,
        # HORIZONTAL_ACC=64, VERTICAL_ACC=128. HDOP and VDOP must be provided; altitude and vertical data ignored (D-023).
        f = gps_input_fields(fi("L0", sigma=2.0), 1, 1.7e9, 5)
        self.assertEqual(f["ignore_flags"] & 2, 0)        # HDOP provided
        self.assertEqual(f["ignore_flags"] & 4, 0)        # VDOP provided
        self.assertEqual(f["ignore_flags"] & 8, 0)        # horizontal velocity provided
        self.assertTrue(f["ignore_flags"] & 1)            # altitude ignored (barometer is the height source)
        self.assertTrue(f["ignore_flags"] & 16)           # vertical velocity ignored
        self.assertTrue(f["ignore_flags"] & 128)          # vertical accuracy ignored
        self.assertAlmostEqual(f["hdop"], max(f["horiz_accuracy"] / 5.0, 0.5), places=6)
        self.assertGreater(f["vdop"], 0)


class TestVerticalHonesty(unittest.TestCase):
    def test_vertical_fields_are_sentinels_and_ignored(self):
        f = gps_input_fields(fi("L0"), 1, 1.7e9, 5)
        self.assertEqual(f["alt"], 0.0)         # not measured: sentinel, never a fabricated altitude
        self.assertEqual(f["vd"], 0.0)          # not measured: sentinel
        self.assertTrue(f["ignore_flags"] & 1)  # ALT ignored
        self.assertTrue(f["ignore_flags"] & 16) # VEL_VERT ignored
        self.assertTrue(f["ignore_flags"] & 128)  # VERTICAL_ACCURACY ignored


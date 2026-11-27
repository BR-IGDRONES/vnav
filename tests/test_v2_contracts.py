"""Message contract tests (v2): round trip, header checks, compatibility rules (system design, P11)."""
import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "libs"))

from vnav_core import schemas as S  # noqa: E402


def hdr(**kw):
    base = dict(schema="2.0", seq=1, source="vio", t_capture_ns=1000, t_publish_ns=1200, health="OK", reason="")
    base.update(kw)
    return base


class TestContracts(unittest.TestCase):
    def test_round_trip_vio_sample(self):
        m = S.VioSample(header=S.Header(**hdr()), east_m=1.0, north_m=2.0, up_m=3.0, yaw_rad=0.1,
                        cov_pos_m2=(0.1, 0, 0, 0, 0.1, 0, 0, 0, 0.1), features=120)
        back = S.from_json(S.to_json(m))
        self.assertEqual(back, m)

    def test_nan_protection_level_survives_round_trip(self):
        m = S.VpsFix(header=S.Header(**hdr(source="vps")), east_m=0, north_m=0, sigma_m=1, accepted=False,
                     reason="no_match")
        back = S.from_json(S.to_json(m))
        self.assertTrue(back.protection_level_m != back.protection_level_m)   # NaN

    def test_major_version_mismatch_rejected(self):
        d = {"type": "FusedState", "header": hdr(schema="3.0"), "east_m": 0, "north_m": 0, "up_m": 0,
             "sigma_h_m": 1, "protection_level_m": 2, "ladder": "L0"}
        with self.assertRaises(S.SchemaError):
            S.from_dict(d)

    def test_minor_version_newer_field_is_ignored(self):
        d = {"type": "FusedState", "header": hdr(schema="2.7"), "east_m": 0, "north_m": 0, "up_m": 0,
             "sigma_h_m": 1, "protection_level_m": 2, "ladder": "L0", "future_field": 9}
        m = S.from_dict(d)
        self.assertEqual(m.ladder, "L0")

    def test_unknown_health_rejected(self):
        d = {"type": "FusedState", "header": hdr(health="MAYBE"), "east_m": 0, "north_m": 0, "up_m": 0,
             "sigma_h_m": 1, "protection_level_m": 2, "ladder": "L0"}
        with self.assertRaises(S.SchemaError):
            S.from_dict(d)

    def test_publish_before_capture_rejected(self):
        d = {"type": "FusedState", "header": hdr(t_capture_ns=5000, t_publish_ns=4000), "east_m": 0,
             "north_m": 0, "up_m": 0, "sigma_h_m": 1, "protection_level_m": 2, "ladder": "L0"}
        with self.assertRaises(S.SchemaError):
            S.from_dict(d)

    def test_unknown_message_type_rejected(self):
        with self.assertRaises(S.SchemaError):
            S.from_dict({"type": "GpsRawInt", "header": hdr()})

    def test_json_is_plain(self):
        m = S.FusedState(header=S.Header(**hdr()), east_m=1, north_m=2, up_m=3, sigma_h_m=0.5,
                         protection_level_m=1.5, ladder="L0")
        json.loads(S.to_json(m))   # must parse with the standard library


if __name__ == "__main__":
    unittest.main()

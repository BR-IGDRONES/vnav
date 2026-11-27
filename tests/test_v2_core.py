"""Unit tests for libs/vnav_core: time base, config validation and hash, JSON logging."""
import io
import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "libs"))

from vnav_core.timebase import SimClock, MonotonicClock, ns_from_seconds, seconds_from_ns  # noqa: E402
from vnav_core.config import validate, ConfigError, config_hash  # noqa: E402
from vnav_core.logging_json import JsonLogger  # noqa: E402
from vnav_core import __version__  # noqa: E402


GOOD = {
    "platform": "vps", "airframe": "test_quad", "camera_profile": "OV9281_2p8mm_calculated",
    "altitude_bands": [{"name": "T", "min_agl_m": 0, "max_agl_m": 150},
                       {"name": "A", "min_agl_m": 150, "max_agl_m": 1000}],
    "fast_path": {"budget_p99_ms": 150}, "health": {"degraded_coast_s": 5, "lost_coast_s": 20},
    "gps_input_hz": 5, "clock": "simulated",
}


class TestTime(unittest.TestCase):
    def test_sim_clock_advances_only_when_told(self):
        c = SimClock()
        self.assertEqual(c.now_ns(), 0)
        c.advance_by(ns_from_seconds(1.5))
        self.assertEqual(c.now_ns(), 1_500_000_000)
        c.advance_to(2_000_000_000)
        self.assertEqual(c.now_ns(), 2_000_000_000)

    def test_sim_clock_refuses_to_go_backwards(self):
        c = SimClock(100)
        with self.assertRaises(ValueError):
            c.advance_to(50)
        with self.assertRaises(ValueError):
            c.advance_by(-1)

    def test_monotonic_clock_never_decreases(self):
        c = MonotonicClock()
        a = c.now_ns()
        b = c.now_ns()
        self.assertGreaterEqual(b, a)

    def test_seconds_round_trip(self):
        self.assertAlmostEqual(seconds_from_ns(ns_from_seconds(12.345)), 12.345, places=9)


class TestConfig(unittest.TestCase):
    def test_good_config_validates(self):
        self.assertEqual(validate(dict(GOOD))["platform"], "vps")

    def test_missing_key_rejected(self):
        bad = dict(GOOD)
        del bad["clock"]
        with self.assertRaises(ConfigError):
            validate(bad)

    def test_unknown_key_rejected(self):
        bad = dict(GOOD, surprise=1)
        with self.assertRaises(ConfigError):
            validate(bad)

    def test_wrong_choice_rejected(self):
        with self.assertRaises(ConfigError):
            validate(dict(GOOD, platform="laptop"))

    def test_out_of_range_rejected(self):
        with self.assertRaises(ConfigError):
            validate(dict(GOOD, gps_input_hz=50))

    def test_bool_is_not_a_number(self):
        with self.assertRaises(ConfigError):
            validate(dict(GOOD, gps_input_hz=True))

    def test_band_order_rejected(self):
        bad = dict(GOOD, altitude_bands=[{"name": "T", "min_agl_m": 200, "max_agl_m": 100}])
        with self.assertRaises(ConfigError):
            validate(bad)

    def test_hash_is_stable_and_order_independent(self):
        a = config_hash(dict(GOOD))
        b = config_hash(dict(sorted(GOOD.items(), reverse=True)))
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)
        self.assertNotEqual(a, config_hash(dict(GOOD, gps_input_hz=6)))


class TestLogging(unittest.TestCase):
    def test_every_line_carries_identity_fields(self):
        buf = io.StringIO()
        log = JsonLogger("fusion", config_hash="abc", map_version="m1", run_id="r1", stream=buf)
        log.info("start", x=1)
        log.warn("ladder", frm="L0", to="L1")
        lines = [json.loads(line) for line in buf.getvalue().splitlines()]
        self.assertEqual(len(lines), 2)
        for rec in lines:
            for k in ("run_id", "service", "software", "schema", "map", "config_hash", "level", "event"):
                self.assertIn(k, rec)
            self.assertEqual(rec["software"], __version__)
            self.assertEqual(rec["config_hash"], "abc")
        self.assertEqual(lines[1]["to"], "L1")


if __name__ == "__main__":
    unittest.main()

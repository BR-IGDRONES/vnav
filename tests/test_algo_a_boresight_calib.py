"""A1 calibration procedure: regression over the whole climb with uncertainty (services/vio/boresight_calib.py)."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.boresight_calib import calibrate  # noqa: E402


def _obs(bore_deg, n=400, seed=3, noise=2.0, span=(146.0, 400.0), bias=0.0):
    rng = np.random.default_rng(seed)
    agl = rng.uniform(span[0], span[1], n)
    off = math.tan(math.radians(bore_deg)) * agl + bias + rng.normal(0.0, noise, n)
    return [(float(a), float(o), 0.0) for a, o in zip(agl, off)]


def test_recovers_the_boresight_within_its_interval():
    r = calibrate(_obs(1.5))
    assert r["ok"]
    assert abs(r["boresight_deg"] - 1.5) < 0.1
    assert r["ci95_deg"][0] <= 1.5 <= r["ci95_deg"][1]


def test_interval_tightens_with_more_fixes():
    w_small = calibrate(_obs(1.5, n=60))["half_width_deg"]
    w_big = calibrate(_obs(1.5, n=800))["half_width_deg"]
    assert w_big < w_small


def test_a_constant_position_bias_does_not_change_the_slope():
    r0 = calibrate(_obs(1.5, bias=0.0))
    r1 = calibrate(_obs(1.5, bias=5.0))
    assert abs(r0["boresight_deg"] - r1["boresight_deg"]) < 0.05
    assert abs(r1["intercept_m"] - 5.0) < 1.0


def test_refuses_without_span_or_enough_fixes():
    assert not calibrate(_obs(1.5, n=10))["ok"]
    assert not calibrate([(160.0, 4.0, 0.0)] * 50)["ok"]

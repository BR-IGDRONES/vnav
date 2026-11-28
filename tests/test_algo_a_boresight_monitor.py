"""A1 online boresight-residual monitor (services/vio/boresight_monitor.py)."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.boresight_monitor import BoresightMonitor  # noqa: E402


def _feed(mon, bore_deg, n=60, noise=1.0, seed=2):
    rng = np.random.default_rng(seed)
    st = None
    for _ in range(n):
        agl = rng.uniform(150.0, 300.0)
        off = agl * math.tan(math.radians(bore_deg)) + rng.normal(0.0, noise)
        st = mon.add_fix(agl, off)
    return st


def test_stays_ok_when_the_boresight_is_the_calibrated_one():
    m = BoresightMonitor(1.5, 0.1)
    assert _feed(m, 1.5) == "OK"


def test_alarms_when_the_boresight_drifts_beyond_the_calibration_interval():
    m = BoresightMonitor(1.5, 0.1)
    assert _feed(m, 2.0) == "ALARM"


def test_waits_until_enough_fixes():
    m = BoresightMonitor(1.5, 0.1, min_fixes=10)
    for _ in range(9):
        assert m.add_fix(200.0, 200.0 * math.tan(math.radians(2.0))) == "WAITING"

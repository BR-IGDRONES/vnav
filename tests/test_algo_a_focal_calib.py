"""A9 focal-length calibration from wrong intrinsics (services/vio/focal_calib.py). Synthetic, offline."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.focal_calib import FocalCalibrator  # noqa: E402

F_TRUE = 933.3
F_WRONG = F_TRUE * 0.87          # FOV off by about 13 %


def _pairs(c, n=60, seed=4, noise_px=0.3):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        agl = rng.uniform(80.0, 300.0)
        d = rng.uniform(25.0, 120.0)
        shift = F_TRUE * d / agl + rng.normal(0.0, noise_px)   # the image shows the true focal length
        c.add_pair(shift, agl, d)


def test_converges_to_the_true_focal_length_from_a_wrong_assumption():
    c = FocalCalibrator(F_WRONG)
    _pairs(c)
    r = c.estimate()
    assert r["status"] == "CONVERGED", r
    assert abs(r["f_px"] - F_TRUE) / F_TRUE < 0.01
    assert abs(r["f_error_vs_assumed"] - (F_TRUE / F_WRONG - 1.0)) < 0.01


def test_stays_degraded_with_few_pairs():
    c = FocalCalibrator(F_WRONG)
    _pairs(c, n=10)
    assert c.estimate()["status"] == "DEGRADED"


def test_stays_degraded_over_a_narrow_altitude_band():
    c = FocalCalibrator(F_WRONG)
    for _ in range(60):
        c.add_pair(F_TRUE * 50.0 / 150.0, 150.0, 50.0)
    assert c.estimate()["reason"] == "NARROW_ALTITUDE"


def test_outlier_pairs_do_not_break_convergence():
    c = FocalCalibrator(F_WRONG)
    _pairs(c, n=60)
    for _ in range(3):
        c.add_pair(500.0, 200.0, 30.0)                       # gross outliers
    r = c.estimate()
    assert r["status"] == "CONVERGED" and abs(r["f_px"] - F_TRUE) / F_TRUE < 0.01

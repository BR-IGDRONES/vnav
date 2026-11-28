"""Range-aided scale for the VIO (services/vio/range_aided.py), on synthetic data."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.range_aided import RangeAidedScale  # noqa: E402

S_TRUE, H0_TRUE = 2.0, 25.0     # ranges 15 to 37 m: inside the rangefinder limits (0.3 to 40 m)


def _run(f, zv_fn, n=400, sigma=0.05, seed=2, outliers=0):
    rng = np.random.default_rng(seed)
    filt = RangeAidedScale(sigma_r=sigma)
    for k in range(n):
        zv = zv_fn(k)
        r = S_TRUE * zv + H0_TRUE + rng.normal(0.0, sigma)
        if outliers and k % outliers == 0:
            r += 15.0
        filt.update(zv, r, 0.0, 0.0)
    return filt


def _zv_climb(k):
    return 5.0 * math.sin(0.05 * k) + 0.002 * k   # altitude changes (climb and descent)


def test_converges_to_the_true_scale_with_vertical_motion():
    f = _run(None, _zv_climb)
    st = f.scale_state()
    assert f.converged()
    assert abs(st["s"] - S_TRUE) / S_TRUE < 0.02
    assert abs(st["h0"] - H0_TRUE) < 0.5


def test_a_level_flight_does_not_observe_the_scale():
    f = _run(None, lambda k: 0.0)            # no vertical motion: scale unobservable
    assert not f.converged()
    out = f.scale_displacement((10.0, 0.0))
    assert out["status"] == "UNSCALED"


def test_a_wrong_initial_scale_converges():
    rng = np.random.default_rng(4)
    f = RangeAidedScale(s0=1.0, sigma_s0_rel=0.5)
    for k in range(400):
        zv = _zv_climb(k)
        f.update(zv, S_TRUE * zv + H0_TRUE + rng.normal(0.0, 0.05), 0.0, 0.0)
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02


def test_gross_range_outliers_are_gated_and_do_not_move_the_scale():
    f = _run(None, _zv_climb, outliers=20)
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02
    assert f.counts["REJECT_GATE"] > 0 or f.counts["REJECT_RANGE_LIMITS"] > 0


def test_tilt_and_range_limits_reject_before_the_filter():
    f = RangeAidedScale()
    assert f.update(1.0, 5.0, math.radians(15), 0.0) == "REJECT_TILT"
    assert f.update(1.0, 0.1, 0.0, 0.0) == "REJECT_RANGE_LIMITS"
    assert f.counts["ACCEPTED"] == 0


def test_scaled_displacement_carries_the_scale_error():
    f = _run(None, _zv_climb)
    out = f.scale_displacement((10.0, 0.0))
    assert out["status"] == "SCALED"
    assert abs(out["d_m"][0] - 10.0 * S_TRUE) < 0.5
    assert 0.0 < out["sigma_m"] < 0.5

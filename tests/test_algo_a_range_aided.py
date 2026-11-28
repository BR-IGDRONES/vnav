"""Range-aided scale (services/vio/range_aided.py), synthetic. The scale is observed from the VIO's distance to the
ground plane (from feature depths), so it is observable in level flight; altitude change is extra excitation."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.range_aided import RangeAidedScale, fit_ground_plane, ground_plane_quality  # noqa: E402

S_TRUE = 2.0   # metres per VIO unit


def _ground_points(hg, n=200, rng=None, noise=0.01, tilt=(0.0, 0.0)):
    """Feature points on a plane at camera-frame distance hg (VIO units), seen from a camera tilted by tilt (roll, pitch)."""
    rng = rng or np.random.default_rng(0)
    xy = rng.uniform(-hg, hg, (n, 2))
    pts = np.column_stack([xy[:, 0], xy[:, 1], np.full(n, hg)]) + rng.normal(0, noise, (n, 3))
    r, p = tilt
    Rx = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
    Ry = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]])
    return pts @ (Ry @ Rx).T


def test_plane_distance_is_recovered_and_is_tilt_invariant():
    f0 = fit_ground_plane(_ground_points(5.0))
    f1 = fit_ground_plane(_ground_points(5.0, tilt=(math.radians(6), math.radians(-4))))
    assert abs(f0["hg"] - 5.0) < 0.05
    assert abs(f1["hg"] - 5.0) < 0.05          # tilt does not change the distance to the plane


def test_outlier_points_do_not_move_the_plane():
    rng = np.random.default_rng(1)
    pts = _ground_points(5.0, rng=rng)
    pts[:20] += rng.normal(0, 3.0, (20, 3))    # 10 % non-ground features (bushes, shadows)
    f = fit_ground_plane(pts)
    assert abs(f["hg"] - 5.0) < 0.2


def test_quality_rejects_a_non_planar_ground():
    rng = np.random.default_rng(2)
    pts = rng.uniform(-3, 3, (200, 3)) + np.array([0, 0, 5.0])   # a cloud, not a plane
    ok, why = ground_plane_quality(fit_ground_plane(pts))
    assert not ok


def _run_level(s_true=S_TRUE, n=300, seed=3, sigma=0.05, s0=1.0, hg_vio=5.0):
    rng = np.random.default_rng(seed)
    f = RangeAidedScale(s0=s0, sigma_r=sigma)
    for _ in range(n):
        fit = fit_ground_plane(_ground_points(hg_vio, rng=rng))
        ok, _ = ground_plane_quality(fit)
        r = s_true * hg_vio + rng.normal(0.0, sigma)      # the rangefinder measures the ground under it
        f.update(fit["hg"], r, 0.0, 0.0, ground_ok=ok)
    return f


def test_level_flight_converges_without_altitude_change():
    f = _run_level()
    assert f.converged()
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02


def test_a_wrong_initial_scale_converges_in_level_flight():
    f = _run_level(s0=1.0)
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02


def test_altitude_change_is_not_required_but_still_works():
    rng = np.random.default_rng(5)
    f = RangeAidedScale()
    for k in range(300):
        hg_vio = 5.0 + 1.5 * math.sin(0.05 * k)     # extra excitation: altitude changes
        fit = fit_ground_plane(_ground_points(hg_vio, rng=rng))
        ok, _ = ground_plane_quality(fit)
        f.update(fit["hg"], S_TRUE * hg_vio + rng.normal(0, 0.05), 0.0, 0.0, ground_ok=ok)
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02


def test_gross_range_outliers_are_gated():
    rng = np.random.default_rng(6)
    f = RangeAidedScale()
    for k in range(300):
        fit = fit_ground_plane(_ground_points(5.0, rng=rng))
        r = S_TRUE * 5.0 + rng.normal(0, 0.05) + (15.0 if k % 20 == 0 else 0.0)
        f.update(fit["hg"], r, 0.0, 0.0)
    assert abs(f.scale_state()["s"] - S_TRUE) / S_TRUE < 0.02
    assert f.counts["REJECT_GATE"] > 0


def test_tilt_and_range_limits_reject_before_the_filter():
    f = RangeAidedScale()
    assert f.update(5.0, 10.0, math.radians(15), 0.0) == "REJECT_TILT"
    assert f.update(5.0, 0.1, 0.0, 0.0) == "REJECT_RANGE_LIMITS"
    assert f.update(5.0, 10.0, 0.0, 0.0, ground_ok=False) == "REJECT_GROUND"
    assert f.counts["ACCEPTED"] == 0


def test_scaled_displacement_is_scaled_only_when_converged():
    f = RangeAidedScale()
    assert f.scale_displacement((10.0, 0.0))["status"] == "UNSCALED"
    f = _run_level()
    out = f.scale_displacement((10.0, 0.0))
    assert out["status"] == "SCALED" and abs(out["d_m"][0] - 10.0 * S_TRUE) < 0.5

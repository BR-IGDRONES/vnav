"""Offline VIO replay metrics (sim/v2/algo_a/vio_replay_metrics.py): alignment and drift on known transforms."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "sim", "v2", "algo_a"), os.path.join(ROOT, "libs")]

from vio_replay_metrics import align_2d, drift_report  # noqa: E402


def _path(n=200):
    t = np.linspace(0, 1, n)
    return np.column_stack([100 * t, 30 * np.sin(3 * t)])


def test_align_recovers_rotation_and_translation():
    g = _path()
    th = math.radians(25.0)
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    est = (g - np.array([5.0, -3.0])) @ R        # est = R^-1 * (gt - t): inverse of a known transform
    Ra, ta, yaw = align_2d(est, g)
    assert abs(math.degrees(yaw) - 25.0) < 1e-6
    assert np.allclose(est @ Ra.T + ta, g, atol=1e-6)


def test_perfect_estimate_has_zero_drift():
    g = _path()
    r = drift_report(g, g)
    assert r["ok"] and r["rms_err_m"] < 1e-9 and r["heading_drift_deg"] < 1e-6


def test_growing_error_shows_as_drift_percent():
    g = _path()
    est = g.copy()
    est[:, 0] += np.linspace(0, 10.0, len(g))   # 10 m error growing along the path (no rotation)
    r = drift_report(est, g)
    assert r["ok"] and r["drift_pct_of_path"] > 0.0
    assert 0.0 < r["final_err_m"] < 15.0


def test_heading_drift_is_detected():
    g = _path()
    th = np.concatenate([np.zeros(len(g) // 2), np.linspace(0, math.radians(5), len(g) - len(g) // 2)])
    est = np.column_stack([g[:, 0] * np.cos(th) - g[:, 1] * np.sin(th), g[:, 0] * np.sin(th) + g[:, 1] * np.cos(th)])
    r = drift_report(est, g)
    assert abs(r["heading_drift_deg"]) > 1.0


def test_path_ratio_shows_a_scale_error():
    g = _path()
    r = drift_report(0.5 * g, g)
    assert abs(r["path_ratio_est_over_truth"] - 0.5) < 1e-6


def test_ground_distance_from_body_points_recovers_the_height():
    # feature points on a ground plane 4 m below the body, in the body frame (x, y, z = -4 is down; here z = 4 is the plane)
    from vio_replay_metrics import ground_distance_from_body_points
    rng = np.random.default_rng(7)
    xy = rng.uniform(-6, 6, (60, 2))
    pts = np.column_stack([xy, np.full(60, 4.0)]) + rng.normal(0, 0.01, (60, 3))
    hg, inliers, why = ground_distance_from_body_points(pts)
    assert why == "OK" and abs(hg - 4.0) < 0.05 and inliers >= 50


def test_ground_distance_rejects_too_few_points():
    from vio_replay_metrics import ground_distance_from_body_points
    hg, _, why = ground_distance_from_body_points(np.zeros((3, 3)))
    assert hg is None and why != "OK"

"""Unit tests for A1 online boresight (services/vio/a1_geometry.py). Session 2 (algo-a). SYNTHETIC, offline."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from services.vio.a1_geometry import estimate_boresight, ray_from_pixel  # noqa: E402
from services.vio.imu_aided import M_CAM  # noqa: E402

F = 933.3
W, H = 640, 400
C = np.array([0.0, 0.0, 160.0])                 # camera position, ENU (AGL 160 m above the ground z=0)
R_FC = np.diag([1.0, -1.0, -1.0])               # nominal nadir attitude in the ENU fixture (proper rotation)


def _rot_x(deg):
    t = np.radians(deg)
    return np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])


def _rot_y(deg):
    t = np.radians(deg)
    return np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])


def _expected_angle_deg(boresight_deg):
    Rb = _rot_x(boresight_deg) @ _rot_y(0.5 * boresight_deg)
    return float(np.degrees(np.arccos(np.clip((np.trace(Rb) - 1.0) / 2.0, -1.0, 1.0))))


EXPECTED_DEG = _expected_angle_deg(1.5)


def _matches(n, boresight_deg, seed=0, outlier_frac=0.0, cam_pos=C, rough_outliers=False):
    """Pixels, ground points (on z=0), roughness. The true ray is Rb @ (FC ray), so the estimator must find Rb."""
    from services.vio.a1_geometry import ray_from_pixel as _r
    rng = np.random.default_rng(seed)
    pix = np.column_stack([rng.uniform(40, W - 40, n), rng.uniform(40, H - 40, n)])
    v_body = _r(pix, F, W, H)
    v_enu = (R_FC @ M_CAM.T @ v_body.T).T              # same camera-axes convention as the estimator
    Rb = _rot_x(boresight_deg) @ _rot_y(0.5 * boresight_deg)   # boresight error (ENU correction)
    d = (Rb @ v_enu.T).T
    t = -cam_pos[2] / d[:, 2]
    G = cam_pos[None, :] + t[:, None] * d
    rough = np.zeros(n)
    k = int(outlier_frac * n)
    if k:
        idx = rng.choice(n, k, replace=False)
        G[idx, :2] += rng.uniform(-30, 30, (k, 2))      # wrong map points (mismatches)
        if rough_outliers:
            rough[idx] = 1.0                            # flagged as rough terrain
    return pix, G, rough


def test_clean_matches_recover_1p5_deg_boresight():
    pix, G, rough = _matches(120, 1.5, seed=1)
    res = estimate_boresight(pix, G, C, R_FC, F, W, H, roughness=rough)
    assert res.ok, res.reason
    assert abs(res.angle_deg - EXPECTED_DEG) < 0.1      # the fixture rotation angle
    assert res.inliers == res.total


def test_forty_percent_outliers_still_recover_the_boresight():
    pix, G, rough = _matches(200, 1.5, seed=2, outlier_frac=0.4)
    res = estimate_boresight(pix, G, C, R_FC, F, W, H, roughness=None)
    assert res.ok, res.reason
    assert abs(res.angle_deg - EXPECTED_DEG) < 0.1
    assert res.inliers >= 0.55 * 200                                  # the 60 % inliers are found


def test_grazing_angle_matches_are_rejected():
    # camera 10 m above the ground, 300 m away: every ray hits the ground below 20 deg elevation -> all rejected
    cam = np.array([0.0, 0.0, 10.0])
    pix, G, rough = _matches(60, 0.0, seed=3, cam_pos=cam)
    G = G + np.array([300.0, 0.0, 0.0])                                # far ground: grazing
    res = estimate_boresight(pix, G, cam, R_FC, F, W, H, roughness=None)
    assert not res.ok
    assert res.reason == "TOO_FEW_AFTER_REJECTION"


def test_rough_terrain_matches_are_excluded():
    # 40 % outliers flagged as rough: they must be excluded before fitting, so the fit is clean
    pix, G, rough = _matches(200, 1.5, seed=4, outlier_frac=0.4, rough_outliers=True)
    res = estimate_boresight(pix, G, C, R_FC, F, W, H, roughness=rough)
    assert res.ok, res.reason
    assert res.total == 200 - int(0.4 * 200)                          # the flagged ones are removed up front
    assert abs(res.angle_deg - EXPECTED_DEG) < 0.1

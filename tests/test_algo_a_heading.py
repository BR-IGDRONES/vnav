"""A5 option A: independent VIO heading (services/vio/heading.py). FC yaw errors must not change the VIO direction
while a VPS heading is held. Session 2 (algo-a). Synthetic."""
import math
import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "sim", "v2", "algo_a"), os.path.join(ROOT, "libs")]

from attitude_render import render_attitude_crop  # noqa: E402
from services.vio.core import VioParams  # noqa: E402
from services.vio.heading import HeadingHold, ry, rz  # noqa: E402
from services.vio.imu_aided import flow_points_chained, rodrigues  # noqa: E402

F = 933.3
AGL = 100.0
M = AGL / F


def _texture(seed=11, h=800, w=1280):
    rng = np.random.default_rng(seed)
    t = rng.normal(0, 1, (h, w)).astype(np.float32)
    t = cv2.GaussianBlur(t, (0, 0), 1.2)
    t = (t - t.min()) / (t.max() - t.min()) * 200 + 20
    return t.astype(np.uint8)


def _shift(img, dx, dy):
    Mx = np.array([[1, 0, dx], [0, 1, dy]], dtype=np.float32)
    return cv2.warpAffine(img, Mx, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def _att(pitch_deg, yaw_deg):
    return rz(math.radians(yaw_deg)) @ ry(math.radians(pitch_deg))


def _disp_with_hold(fc_yaw_err_deg, psi_true_deg=66.0):
    big = _texture()
    R_true_prev = _att(10.0, psi_true_deg)
    dR = rodrigues(np.radians([0.0, 0.0, 0.2]) * 0.1)               # true body increment, 0.2 deg/s yaw
    R_true_cur = R_true_prev @ dR
    dE, dN = 0.3, -0.2
    prev = render_attitude_crop(big, R_true_prev, F, (400, 640))
    cur = render_attitude_crop(_shift(big, -dE / M, dN / M), R_true_cur, F, (400, 640))
    # the FC attitude is wrong in yaw by fc_yaw_err_deg (its roll and pitch are right)
    R_fc_prev = _att(10.0, psi_true_deg + fc_yaw_err_deg)
    hold = HeadingHold()
    hold.init_from_fc(R_fc_prev, t=0.0)
    hold.update_vps(math.radians(psi_true_deg), t=0.0)              # a VPS heading is held
    R_ref = hold.reference(R_fc_prev)
    res = flow_points_chained(prev, cur, R_ref, dR, AGL, F, VioParams(min_features=20))
    return res, dE, dN


def test_vio_direction_is_unchanged_by_a_30_deg_fc_yaw_error_while_vps_heading_is_held():
    res, dE, dN = _disp_with_hold(30.0)
    assert res.ok, res.reason
    assert abs(res.de_m - dE) < 0.02 and abs(res.dn_m - dN) < 0.02, (res.de_m, res.dn_m)


def test_vio_direction_is_unchanged_by_a_146_deg_yaw_reset_while_vps_heading_is_held():
    res, dE, dN = _disp_with_hold(146.0)
    assert res.ok, res.reason
    assert abs(res.de_m - dE) < 0.02 and abs(res.dn_m - dN) < 0.02, (res.de_m, res.dn_m)


def test_gyro_propagation_accumulates_the_yaw_increments():
    hold = HeadingHold()
    hold.init_from_fc(_att(0.0, 10.0), t=0.0)
    d = rodrigues(np.array([0.0, 0.0, 0.01]))                       # 0.01 rad yaw per interval
    for k in range(20):
        hold.propagate(d, t=0.1 * (k + 1))
    assert abs(hold.psi - (math.radians(10.0) + 0.2)) < 1e-9


def test_fallback_takes_the_fc_yaw_after_a_long_time_without_vps_heading():
    hold = HeadingHold()
    hold.init_from_fc(_att(0.0, 10.0), t=0.0)
    hold.update_vps(math.radians(50.0), t=1.0)
    hold.fallback_check(_att(0.0, 70.0), t=5.0)                     # 4 s after the VPS heading: keep it
    assert abs(hold.psi - math.radians(50.0)) < 1e-12
    hold.fallback_check(_att(0.0, 70.0), t=12.0)                    # 11 s after: fall back to the FC yaw
    assert abs(hold.psi - math.radians(70.0)) < 1e-9

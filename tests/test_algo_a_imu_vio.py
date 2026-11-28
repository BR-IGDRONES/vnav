"""Unit tests for A5 (IMU-aided VIO) and the SYNTHETIC IMU. Session 2 (algo-a)."""
import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "sim", "v2", "algo_a"))

from services.vio.core import VioParams, flow_displacement  # noqa: E402
from services.vio.imu_aided import (GyroBias, delta_rotation, flow_displacement_imu,  # noqa: E402
                                    rodrigues)
from attitude_render import render_attitude  # noqa: E402
from imu_sim import SimIMU, TruthSample  # noqa: E402

F = 933.3
AGL = 100.0
M_PER_PX = AGL / F


def _texture(seed=1, h=400, w=640):
    rng = np.random.default_rng(seed)
    t = rng.normal(0, 1, (h, w)).astype(np.float32)
    t = cv2.GaussianBlur(t, (0, 0), 1.2)
    t = (t - t.min()) / (t.max() - t.min()) * 200 + 20
    return t.astype(np.uint8)


def _rot(roll_deg, pitch_deg, yaw_deg):
    r, p, y = np.radians([roll_deg, pitch_deg, yaw_deg])
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _shift(img, dx, dy):
    M = np.array([[1, 0, dx], [0, 1, dy]], dtype=np.float32)
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def test_rodrigues_matches_axis_angle():
    w = np.array([0.1, -0.2, 0.3])
    R = rodrigues(w)
    assert np.allclose(R.T @ R, np.eye(3), atol=1e-12)
    assert abs(np.linalg.det(R) - 1) < 1e-12
    th = np.linalg.norm(w)
    assert np.allclose(rodrigues(w / th * th), R)


def test_delta_rotation_noise_free_recovers_integrated_rate():
    rate = np.array([0.5, 0.0, 0.0])          # rad/s about body x
    gyro = np.tile(rate, (200, 1))            # 1 s at 200 Hz
    dR = delta_rotation(gyro, 1 / 200, np.zeros(3))
    assert np.allclose(dR, rodrigues(rate * 1.0), atol=1e-6)


def test_delta_rotation_removes_bias():
    bias = np.array([0.01, -0.02, 0.005])
    gyro = np.tile(bias, (200, 1))            # pure bias, no motion
    dR = delta_rotation(gyro, 1 / 200, bias)
    assert np.allclose(dR, np.eye(3), atol=1e-9)


def test_gyro_bias_is_static_mean_and_freezes():
    g = GyroBias()
    for _ in range(10):
        g.feed_static(np.array([0.1, 0.2, 0.3]))
    g.freeze()
    g.feed_static(np.array([9.0, 9.0, 9.0]))
    assert np.allclose(g.bias, [0.1, 0.2, 0.3])


def test_sim_imu_grid_and_causality():
    imu = SimIMU(seed=1)
    out = []
    # truth at 10 Hz with a constant body rate of 0.3 rad/s about z
    for k in range(20):
        t = k / 10.0
        out += imu.add_truth(TruthSample(t=t, q=np.array([1.0, 0, 0, 0]),
                                         w=np.array([0.0, 0.0, 0.3]), a=np.zeros(3)))
    times = np.array([s.t for s in out])
    assert len(times) > 0
    assert np.all(times <= 1.9 + 1e-9)               # never ahead of the newest truth (causal)
    assert np.allclose(np.diff(times), 1 / 200, atol=1e-9)   # clean even grid
    assert np.allclose(np.round(times * 200), times * 200, atol=1e-6)


def test_sim_imu_noise_statistics():
    imu = SimIMU(seed=2)
    gz = []
    for k in range(400):
        t = k / 10.0
        for s in imu.add_truth(TruthSample(t=t, q=np.array([1.0, 0, 0, 0]),
                                           w=np.zeros(3), a=np.zeros(3))):
            gz.append(s.gyro)
    gz = np.array(gz)
    # white part per sample: ND_G * sqrt(200); the bias random walk adds a little on top
    assert 0.5 * 3.5e-4 * np.sqrt(200) < np.std(np.diff(gz[:, 2])) / np.sqrt(2) < 2.0 * 3.5e-4 * np.sqrt(200)


def test_derotation_recovers_translation_under_roll_pitch_yaw():
    tex = _texture()
    dx_px, dy_px = 6.0, -4.0                  # true image translation (pixels) in the nadir frame
    R2 = _rot(0.4, -0.3, 0.2)                 # attitude change between frames (realistic, under 1 deg)
    prev = render_attitude(tex, np.eye(3), F)
    cur = render_attitude(_shift(tex, dx_px, dy_px), R2, F)
    dR = R2                                    # R1 = I, so dR = R1^T R2
    res = flow_displacement_imu(prev, cur, AGL, F, 0.0, VioParams(min_features=20), dR)
    assert res.ok, res.reason
    # image x right maps to -east, image y to +north (core.py convention)
    assert abs(res.de_m - (-dx_px * M_PER_PX)) < 0.1
    assert abs(res.dn_m - (dy_px * M_PER_PX)) < 0.1


def test_derotation_with_nonidentity_previous_attitude():
    tex = _texture(seed=3)
    dx_px, dy_px = -5.0, 3.0
    R1 = _rot(-0.2, 0.3, 2.0)
    R2 = _rot(0.2, 0.2, 2.4)
    prev = render_attitude(tex, R1, F)
    cur = render_attitude(_shift(tex, dx_px, dy_px), R2, F)
    dR = R1.T @ R2                             # relative body increment
    res = flow_displacement_imu(prev, cur, AGL, F, 0.0, VioParams(min_features=20), dR)
    assert res.ok, res.reason
    assert abs(res.de_m - (-dx_px * M_PER_PX)) < 0.1
    assert abs(res.dn_m - (dy_px * M_PER_PX)) < 0.1


def test_without_imu_attitude_biases_the_interim_flow():
    """The interim VIO (no derotation) is wrong under attitude change: this is the error A5 removes."""
    tex = _texture(seed=4)
    R2 = _rot(0.6, -0.4, 0.0)
    prev = render_attitude(tex, np.eye(3), F)
    cur = render_attitude(tex, R2, F)           # no translation at all
    interim = flow_displacement(prev, cur, AGL, F, 0.0, VioParams(min_features=20))
    aided = flow_displacement_imu(prev, cur, AGL, F, 0.0, VioParams(min_features=20), R2)
    assert interim.ok or interim.reason == "NO_INPUT"
    assert abs(aided.de_m) < 0.1 and abs(aided.dn_m) < 0.1
    if interim.ok:
        assert abs(interim.de_m) + abs(interim.dn_m) > 0.2


def test_no_imu_interval_is_reported_not_invented():
    tex = _texture(seed=5)
    res = flow_displacement_imu(tex, tex, AGL, F, 0.0, VioParams(), None)
    assert not res.ok and res.reason == "NO_IMU"


def test_static_bias_estimate_matches_injected_bias():
    """Static window on the ground: the estimate must match the injected gyro bias within 2e-4 rad/s
    (noise of 21,000 samples is about 3e-5 rad/s; tolerance is generous)."""
    imu = SimIMU(seed=101)
    injected = imu.bias_g.copy()
    g = GyroBias()
    for k in range(1100):
        for s in imu.add_truth(TruthSample(t=k / 10.0, q=np.array([1.0, 0, 0, 0]),
                                           w=np.zeros(3), a=np.zeros(3))):
            g.feed_static(s.gyro)
    assert g.n > 20000
    assert np.max(np.abs(g.bias - injected)) < 2e-4


def test_stationary_camera_with_biased_gyro_gives_no_spurious_translation():
    """A stationary camera with the estimated bias subtracted must show no rotation, so no translation.
    Without the subtraction the same gyro gives about 0.6 px of spurious flow per 0.1 s at this bias."""
    imu = SimIMU(seed=101)
    injected = imu.bias_g.copy()
    g = GyroBias()
    for k in range(1100):
        for s in imu.add_truth(TruthSample(t=k / 10.0, q=np.array([1.0, 0, 0, 0]),
                                           w=np.zeros(3), a=np.zeros(3))):
            g.feed_static(s.gyro)
    gy = np.tile(injected, (20, 1))                  # 0.1 s of the injected bias, no motion
    dR_corr = delta_rotation(gy, 1 / 200, g.bias)
    assert np.linalg.norm(dR_corr - np.eye(3)) < 1e-4
    tex = _texture(seed=6)
    prev = tex
    cur = render_attitude(tex, dR_corr, F)           # identity-like: must not move the content
    res = flow_displacement_imu(prev, cur, AGL, F, 0.0, VioParams(min_features=20), dR_corr)
    assert res.ok, res.reason
    assert abs(res.de_m) < 0.02 and abs(res.dn_m) < 0.02


def test_rectified_frames_remove_constant_tilt_scale_and_heading():
    """Constant 15 deg tilt and 66 deg heading, pure translation: rectifying each frame with its own true
    attitude and measuring the flow between the rectified frames (yaw 0) must give the true displacement."""
    from attitude_render import render_attitude_crop
    big = _texture(seed=11, h=800, w=1280)     # nadir canvas larger than the camera frame (see attitude_render)
    R = _rot(0.0, 15.0, 66.0)                  # constant attitude (pitch 15 deg, heading 66 deg)
    dE, dN = 0.3, -0.2                          # per-frame displacement typical of the flight (about 3 px)
    dx, dy = -dE / M_PER_PX, dN / M_PER_PX      # nadir content shift for the ENU displacement
    prev_t = render_attitude_crop(big, R, F, (400, 640))
    cur_t = render_attitude_crop(_shift(big, dx, dy), R, F, (400, 640))
    from services.vio.imu_aided import rectify_pair_crop
    prev, cur = rectify_pair_crop(prev_t, R, cur_t, R, F)
    assert prev is not None, "no common valid region"
    res = flow_displacement(prev, cur, AGL, F, 0.0, VioParams(min_features=20))
    assert res.ok, res.reason
    assert abs(res.de_m - dE) < 0.02 and abs(res.dn_m - dN) < 0.02


def test_chained_reference_cancels_absolute_error_and_frame_fc_noise():
    """Spec: absolute attitude error 1 deg plus frame-to-frame FC noise 0.5 deg must still give the true displacement
    within 0.02 m (per-frame FC rectification gives errors of up to 1.6 m under the same noise)."""
    from attitude_render import render_attitude_crop
    from services.vio.imu_aided import rectify_pair_chained, rodrigues
    big = _texture(seed=11, h=800, w=1280)
    rng = np.random.default_rng(5)
    Rp = _rot(0.0, 10.0, 66.0)
    dR = rodrigues(np.radians([0.0, 0.0, 0.2]) * 0.1)        # true body increment for this tick
    Rc = Rp @ dR
    dE, dN = 0.3, -0.2
    dx, dy = -dE / M_PER_PX, dN / M_PER_PX
    prev = render_attitude_crop(big, Rp, F, (400, 640))
    cur = render_attitude_crop(_shift(big, dx, dy), Rc, F, (400, 640))
    E = rodrigues(np.radians(1.0) * np.array([0.6, 0.8, 0.0]))            # constant absolute error: 1 deg
    for _ in range(8):
        N = rodrigues(np.radians(0.5) * rng.normal(size=3) / np.sqrt(3))  # frame-to-frame FC noise: 0.5 deg
        R_prev_fc = Rp @ E @ N
        p, c = rectify_pair_chained(prev, R_prev_fc, cur, dR, F)
        assert p is not None
        res = flow_displacement(p, c, AGL, F, 0.0, VioParams(min_features=20))
        assert res.ok, res.reason
        assert abs(res.de_m - dE) < 0.02 and abs(res.dn_m - dN) < 0.02, (res.de_m, res.dn_m)


def _pair_frames(tilt_pitch, heading, dE, dN, big):
    from attitude_render import render_attitude_crop
    from services.vio.imu_aided import rodrigues
    Rp = _rot(0.0, tilt_pitch, heading)
    dR = rodrigues(np.radians([0.0, 0.0, 0.2]) * 0.1)
    Rc = Rp @ dR
    prev = render_attitude_crop(big, Rp, F, (400, 640))
    cur = render_attitude_crop(_shift(big, -dE / M_PER_PX, dN / M_PER_PX), Rc, F, (400, 640))
    return Rp, dR, prev, cur


def test_point_chained_matches_image_chained_at_15_deg_with_noise():
    """Point-based chained rectification must match the image-based one (and the truth) within 0.02 m at 15 deg tilt,
    66 deg heading, with the chained FC noise case (absolute 1 deg, frame noise 0.5 deg, gyro exact)."""
    from services.vio.imu_aided import flow_points_chained, rectify_pair_chained, rodrigues
    big = _texture(seed=11, h=800, w=1280)
    rng = np.random.default_rng(7)
    Rp, dR, prev, cur = _pair_frames(15.0, 66.0, 0.3, -0.2, big)
    E = rodrigues(np.radians(1.0) * np.array([0.6, 0.8, 0.0]))
    N = rodrigues(np.radians(0.5) * rng.normal(size=3) / np.sqrt(3))
    R_prev_fc = Rp @ E @ N
    pts = flow_points_chained(prev, cur, R_prev_fc, dR, AGL, F, VioParams(min_features=20))
    assert pts.ok, pts.reason
    assert abs(pts.de_m - 0.3) < 0.02 and abs(pts.dn_m + 0.2) < 0.02, (pts.de_m, pts.dn_m)
    a, b = rectify_pair_chained(prev, R_prev_fc, cur, dR, F)
    img = flow_displacement(a, b, AGL, F, 0.0, VioParams(min_features=20))
    assert img.ok
    assert abs(pts.de_m - img.de_m) < 0.02 and abs(pts.dn_m - img.dn_m) < 0.02


def test_point_chained_stays_valid_where_the_image_crop_is_lost():
    """At a steep tilt the image-rectified common crop is lost (NO_VALID_CROP in the flight); the point-based version
    tracks on the raw frame and must stay valid with the correct displacement."""
    from services.vio.imu_aided import flow_points_chained, rectify_pair_chained
    big = _texture(seed=11, h=800, w=1280)
    Rp, dR, prev, cur = _pair_frames(25.0, 66.0, 0.3, -0.2, big)
    a, b = rectify_pair_chained(prev, Rp, cur, dR, F)
    pts = flow_points_chained(prev, cur, Rp, dR, AGL, F, VioParams(min_features=20))
    assert pts.ok, pts.reason
    assert abs(pts.de_m - 0.3) < 0.02 and abs(pts.dn_m + 0.2) < 0.02, (pts.de_m, pts.dn_m)
    assert a is None                      # the image version must lose its crop here (the case under test)

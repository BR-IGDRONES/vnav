"""VIO core, IMU-aided rotation (Session 2, algorithm A5). Same output type as services/vio/core.py.

Per frame pair (prev, cur):
  1. Rotation from the IMU, not from the image: the body rotation between the two frames is integrated from
     the gyro samples in the interval, bias removed. Only the INCREMENT is needed, not the absolute attitude.
  2. Derotation: a pure camera rotation with body increment dR moves an image point by the homography
         H = K M dR^T M^T K^-1,   M = body -> camera axes (nadir camera: x = body right, y = -body forward, z = down).
     Tracked points are predicted with H; the residual is the translational flow.
  3. Range-aided scale: metres per pixel = AGL / f_px. Same conversion as core.py.

Gyro bias: the mean gyro output while the vehicle is on the ground (static), frozen after take-off.
The residual bias error after the static estimate is part of the stated error budget.
If no IMU interval is supplied the function reports NO_IMU; no IMU output is invented here.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from services.vio.core import VioOut, VioParams

M_CAM = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])   # body -> camera axes


def rodrigues(w: np.ndarray) -> np.ndarray:
    """Rotation matrix for the rotation vector w (rad)."""
    th = float(np.linalg.norm(w))
    if th < 1e-12:
        return np.eye(3)
    k = w / th
    K = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(th) * K + (1.0 - math.cos(th)) * (K @ K)


def delta_rotation(gyro: np.ndarray, dt: float, bias: np.ndarray) -> np.ndarray:
    """Body rotation increment from gyro samples (N x 3, rad/s), bias removed, one step per sample.
    Returns dR with R_2 = R_1 @ dR (body increment)."""
    dR = np.eye(3)
    for w in np.asarray(gyro, dtype=float):
        dR = dR @ rodrigues((w - bias) * dt)
    return dR


def K_matrix(f_px: float, w_px: int, h_px: int) -> np.ndarray:
    return np.array([[f_px, 0.0, w_px / 2.0], [0.0, f_px, h_px / 2.0], [0.0, 0.0, 1.0]])


def rotation_homography(dR: np.ndarray, f_px: float, w_px: int, h_px: int) -> np.ndarray:
    """Pixel-to-pixel homography of a pure camera rotation with body increment dR."""
    K = K_matrix(f_px, w_px, h_px)
    return K @ M_CAM @ dR.T @ M_CAM.T @ np.linalg.inv(K)


def rectify_to_nadir(img: np.ndarray, R_body: np.ndarray, f_px: float) -> np.ndarray:
    """Rectify a tilted, rotated frame to the north-up nadir view using its own ABSOLUTE attitude (roll, pitch,
    yaw from the flight controller, time-aligned to the frame). Inverse of the camera rotation homography, so
    the output has no tilt and no heading: flow between two rectified frames converts with AGL / f and yaw 0."""
    h, w = img.shape[:2]
    H = rotation_homography(R_body, f_px, w, h)
    return cv2.warpPerspective(img, np.linalg.inv(H), (w, h), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)


def largest_valid_box(valid: np.ndarray, min_px: int):
    """Largest axis-aligned rectangle (any position) that is entirely True in `valid`, searched by an integral image
    over a shrinking set of rectangle sizes. Returns (y0, y1, x0, x1) or None if none reaches min_px."""
    h, w = valid.shape
    inv = (~valid).astype(np.int64)
    ii = np.pad(inv.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    for frac in np.linspace(1.0, 0.0, 51)[:-1]:
        bh, bw = int(round(frac * h)), int(round(frac * w))
        if bh < min_px or bw < min_px:
            break
        best = None
        for y0 in range(0, h - bh + 1, 4):
            y1 = y0 + bh
            s_row = ii[y1, :] - ii[y0, :]                 # cumulative invalid per column boundary for this strip
            cnt = s_row[bw:] - s_row[:-bw]
            ok = np.nonzero(cnt == 0)[0]
            if ok.size:
                x0 = int(ok[len(ok) // 2])                # centre of the valid runs: most stable position
                best = (y0, y1, x0, x0 + bw)
                break
        if best is not None:
            return best
    return None


def rectify_pair_crop(prev_img, R_prev, cur_img, R_cur, f_px: float, min_px: int = 96):
    """Rectify two frames to the north-up nadir view with their own absolute attitudes, then crop BOTH to the same
    largest rectangle that is fully valid for both (inside the source frame). The same window for both frames adds no
    shift. A large tilt moves the valid region off-centre, so the window is searched, not centred.
    Returns (prev_crop, cur_crop) or (None, None) when no window of at least min_px exists."""
    h, w = prev_img.shape[:2]
    ones = np.full((h, w), 255, np.uint8)
    valid = None
    for R in (R_prev, R_cur):
        # constant zero border: a reflect border would make every pixel look valid
        H = rotation_homography(R, f_px, w, h)
        m = cv2.warpPerspective(ones, np.linalg.inv(H), (w, h), flags=cv2.INTER_NEAREST,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0) == 255
        valid = m if valid is None else (valid & m)
    box = largest_valid_box(valid, min_px)
    if box is None:
        return None, None
    y0, y1, x0, x1 = box
    prev_r = rectify_to_nadir(prev_img, R_prev, f_px)[y0:y1, x0:x1]
    cur_r = rectify_to_nadir(cur_img, R_cur, f_px)[y0:y1, x0:x1]
    return prev_r, cur_r

def rectify_pair_chained(prev_img, R_prev_fc, cur_img, dR_gyro, f_px: float, min_px: int = 96):
    """Hybrid reference for a frame pair. Frame k-1 is rectified with its FC absolute attitude R_prev_fc. Frame k is
    rectified with the SAME reference chained through the gyro increment: R_prev_fc @ dR_gyro (body increment from
    k-1 to k). The absolute attitude error and the FC noise of frame k-1 then appear in both frames and cancel; only
    the gyro increment error remains. (Rectifying frame k with its own FC sample instead leaves that sample's noise
    in one frame only: at 160 m, 0.5 deg of noise gives about 1.4 m of false translation per frame.)
    Returns (prev_crop, cur_crop) or (None, None)."""
    R_cur_ref = R_prev_fc @ dR_gyro
    return rectify_pair_crop(prev_img, R_prev_fc, cur_img, R_cur_ref, f_px, min_px)


def flow_points_chained(prev_raw: np.ndarray, cur_raw: np.ndarray, R_prev_fc: np.ndarray, dR_gyro: np.ndarray,
                        agl_m: float, f_px: float, p: VioParams):
    """Point-based chained rectification (no image crop). Features are tracked on the RAW frames, which are always
    fully valid, then each point is mapped to the north-up nadir plane with its frame's reference: frame k-1 with
    R_prev_fc, frame k with R_prev_fc @ dR_gyro (chained, as rectify_pair_chained). A raw point x maps to y = H^-1 x,
    the inverse of the rectification homography. The displacement is the median of y_cur - y_prev, in metres via AGL/f.
    Returns VioOut (yaw 0: rectified coordinates are north-up)."""
    h, w = prev_raw.shape[:2]
    pts = cv2.goodFeaturesToTrack(prev_raw, maxCorners=p.max_points, qualityLevel=0.01, minDistance=7)
    if pts is None or len(pts) < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, 0 if pts is None else len(pts))
    lk = dict(winSize=(31, 31), maxLevel=5)
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev_raw, cur_raw, pts, None, **lk)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(cur_raw, prev_raw, nxt, None, **lk)
    ok = (st.reshape(-1) == 1) & (st2.reshape(-1) == 1)
    fb = np.linalg.norm((pts - back).reshape(-1, 2), axis=1)
    ok &= fb < p.max_fb_err_px
    p0 = pts.reshape(-1, 2)[ok]
    p1 = nxt.reshape(-1, 2)[ok]
    n = int(len(p0))
    if n < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, n)
    H_prev = rotation_homography(R_prev_fc, f_px, w, h)
    H_cur = rotation_homography(R_prev_fc @ dR_gyro, f_px, w, h)
    y0 = _apply(np.linalg.inv(H_prev), p0)
    y1 = _apply(np.linalg.inv(H_cur), p1)
    flow = np.median(y1 - y0, axis=0)
    if not np.all(np.isfinite(flow)) or np.linalg.norm(flow) > p.max_flow_px:
        return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, n)
    m_per_px = agl_m / f_px
    return VioOut(True, "OK", "NONE", -float(flow[0]) * m_per_px, float(flow[1]) * m_per_px, n)


def _apply(H, pts):
    ph = np.hstack([pts, np.ones((len(pts), 1))]) @ H.T
    return ph[:, :2] / ph[:, 2:3]


class GyroBias:
    """Running mean of the gyro while static. Frozen as soon as the vehicle is airborne."""

    def __init__(self):
        self.sum = np.zeros(3)
        self.n = 0
        self.frozen = False

    def feed_static(self, gyro: np.ndarray):
        if not self.frozen:
            self.sum += np.asarray(gyro, dtype=float)
            self.n += 1

    def freeze(self):
        self.frozen = True

    @property
    def bias(self) -> np.ndarray:
        return self.sum / self.n if self.n > 0 else np.zeros(3)


def flow_displacement_imu(prev: np.ndarray, cur: np.ndarray, agl_m: float, f_px: float, north_up_yaw_rad: float,
                          p: VioParams, dR: np.ndarray | None) -> VioOut:
    """Translational flow after removing the IMU-integrated camera rotation. dR is the body rotation increment
    between prev and cur (None: no IMU for this interval, reported as NO_IMU)."""
    if not (math.isfinite(agl_m) and agl_m > 0 and math.isfinite(f_px) and f_px > 0):
        return VioOut(False, "DEGRADED", "ENVELOPE", 0.0, 0.0, 0)
    if dR is None or not np.all(np.isfinite(dR)):
        return VioOut(False, "DEGRADED", "NO_IMU", 0.0, 0.0, 0)
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=p.max_points, qualityLevel=0.01, minDistance=7)
    if pts is None or len(pts) < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, 0 if pts is None else len(pts))
    lk = dict(winSize=(31, 31), maxLevel=5)
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, **lk)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(cur, prev, nxt, None, **lk)
    ok = (st.reshape(-1) == 1) & (st2.reshape(-1) == 1)
    fb = np.linalg.norm((pts - back).reshape(-1, 2), axis=1)
    ok &= fb < p.max_fb_err_px
    p0 = pts.reshape(-1, 2)[ok]
    p1 = nxt.reshape(-1, 2)[ok]
    n = int(len(p0))
    if n < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, n)
    h, w = prev.shape[:2]
    H = rotation_homography(dR, f_px, w, h)
    ph = np.hstack([p0, np.ones((n, 1))]) @ H.T
    pred = ph[:, :2] / ph[:, 2:3]
    resid = p1 - pred                                   # translational part of the flow, pixels
    flow = np.median(resid, axis=0)
    if not np.all(np.isfinite(flow)) or np.linalg.norm(flow) > p.max_flow_px:
        return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, n)
    m_per_px = agl_m / f_px
    dx, dy = float(flow[0]), float(flow[1])
    c, s = math.cos(north_up_yaw_rad), math.sin(north_up_yaw_rad)
    de_img = -dx * m_per_px
    dn_img = dy * m_per_px
    de = c * de_img - s * dn_img
    dn = s * de_img + c * dn_img
    return VioOut(True, "OK", "NONE", de, dn, n)

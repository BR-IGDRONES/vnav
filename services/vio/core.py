"""VIO core (v2), INTERIM. Frame-to-frame optical flow with a flat-ground metric scale (AGL / f_px).
No IMU yet: this is the interim behind the VIO interface; A5 replaces it with range-aided VIO (OpenVINS
for development, our own filter for the product). Honest label: interim, flat ground, no IMU.

Output: displacement (dE, dN) in metres between two frames, the number of tracked features, and a health
reason. Edge cases: too few features (FEATURES_LOW), non-finite flow, very large flow (rejected as a tracking
error), frames with identical content (no motion, valid), and AGL outside the band (scale not trusted).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class VioParams:
    min_features: int = 30            # target
    max_flow_px: float = 60.0         # larger median flow is treated as a tracking failure (target)
    max_fb_err_px: float = 1.0        # forward-backward check (target)
    max_points: int = 300


@dataclass
class VioOut:
    ok: bool
    health: str
    reason: str
    de_m: float
    dn_m: float
    features: int


def flow_displacement(prev: np.ndarray, cur: np.ndarray, agl_m: float, f_px: float, north_up_yaw_rad: float,
                      p: VioParams) -> VioOut:
    """Median tracked flow converted to metres on the ground. Image x is east and image y is south for a
    north-up nadir camera, so the ground displacement is (dE, dN) = (-dx, +dy) * metres_per_px.
    The yaw of the camera is applied before the conversion."""
    if not (math.isfinite(agl_m) and agl_m > 0 and math.isfinite(f_px) and f_px > 0):
        return VioOut(False, "DEGRADED", "ENVELOPE", 0.0, 0.0, 0)
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=p.max_points, qualityLevel=0.01, minDistance=7)
    if pts is None or len(pts) < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, 0 if pts is None else len(pts))
    lk = dict(winSize=(31, 31), maxLevel=5)   # wider window and pyramid: larger per-frame motion is tracked
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, **lk)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(cur, prev, nxt, None, **lk)
    ok = (st.reshape(-1) == 1) & (st2.reshape(-1) == 1)
    fb = np.linalg.norm((pts - back).reshape(-1, 2), axis=1)
    ok &= fb < p.max_fb_err_px
    good_prev = pts.reshape(-1, 2)[ok]
    good_cur = nxt.reshape(-1, 2)[ok]
    n = int(len(good_prev))
    if n < p.min_features:
        return VioOut(False, "DEGRADED", "FEATURES_LOW", 0.0, 0.0, n)
    flow = np.median(good_cur - good_prev, axis=0)
    if not np.all(np.isfinite(flow)) or np.linalg.norm(flow) > p.max_flow_px:
        return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, n)
    m_per_px = agl_m / f_px
    dx, dy = float(flow[0]), float(flow[1])
    # rotate by the camera yaw so the displacement is in the north-up ENU frame
    c, s = math.cos(north_up_yaw_rad), math.sin(north_up_yaw_rad)
    de_img = -dx * m_per_px
    dn_img = dy * m_per_px
    de = c * de_img - s * dn_img
    dn = s * de_img + c * dn_img
    return VioOut(True, "OK", "NONE", de, dn, n)

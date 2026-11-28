"""Attitude-aware camera render (Session 2, A5). SYNTHETIC; new file, the validated render is not changed.

The validated render (sim/v2/world.render_view) is a pure nadir view: vehicle roll, pitch and yaw never reach
the image. This wrapper applies the TRUE body attitude (SITL SIM_STATE quaternion) to the nadir view as a
pure camera rotation, homography H = K M R^T M^T K^-1 (same convention as services/vio/imu_aided.py).
Labelled SYNTHETIC: the ground is planar and the rotation is about the camera centre (translation from the
attitude change is ignored, which is exact for a rotation and approximate for the ground-plane parallax).
"""
from __future__ import annotations

import cv2
import numpy as np

from services.vio.imu_aided import rotation_homography


def quat_to_R(q) -> np.ndarray:
    """Rotation matrix from a quaternion (w, x, y, z), body to NED."""
    w, x, y, z = (float(v) for v in q)
    n = np.sqrt(w * w + x * x + y * y + z * z)
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def render_attitude(nadir_view: np.ndarray, R_body: np.ndarray, f_px: float) -> np.ndarray:
    """The nadir view as seen by a camera with body attitude R_body (SYNTHETIC)."""
    h, w = nadir_view.shape[:2]
    H = rotation_homography(R_body, f_px, w, h)
    return cv2.warpPerspective(nadir_view, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def render_attitude_crop(big_nadir: np.ndarray, R_body: np.ndarray, f_px: float, out_hw) -> np.ndarray:
    """Camera frame with attitude R_body, cut from a LARGER nadir canvas (SYNTHETIC). The attitude warp is applied
    to the big canvas, then the centre out_hw window is returned. A tilt then samples ground that lies outside the
    camera frame's own nadir footprint, as a real camera does. Warping only the frame-sized nadir view would make
    the tilted frame invent border content (mirror reflection)."""
    H_big, W_big = big_nadir.shape[:2]
    H = rotation_homography(R_body, f_px, W_big, H_big)
    warped = cv2.warpPerspective(big_nadir, H, (W_big, H_big), flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REFLECT)
    h, w = out_hw
    y0 = (H_big - h) // 2
    x0 = (W_big - w) // 2
    return warped[y0:y0 + h, x0:x0 + w].copy()

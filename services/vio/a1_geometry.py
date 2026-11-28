"""A1 geometry core (Session 2, algorithm A1): online boresight estimation from ground matches. Offline only.

Input per match: a pixel p (camera frame), the matched ground point G (ENU metres, from the map), the camera
position C (ENU, from the estimate, AGL above the ground at G) and the FC attitude R_fc (body to ENU).
The camera-to-body boresight B is the residual rotation between the image rays and the true ray directions:
    d_i = normalise(G_i - C)                 true ray in ENU
    v_i = R_fc @ M @ normalise(K^-1 p_i)     image ray through the FC attitude (M: body to camera axes)
    R   = rotation with  d_i ~ R v_i         fitted by Kabsch (SVD), robust over matches (R = boresight correction)

Robustness: RANSAC over minimal subsets, scored by the inlier count, then a Kabsch refit on the inliers. This is an
approximation of MAGSAC++ (it does not marginalise the threshold); the name MAGSAC++ is NOT claimed for this code.

Rejections before fitting:
  * grazing angle: rays whose elevation below the horizon is under GRAZING_MIN_DEG (poor depth, noisy ground point);
  * roughness: ground points whose local DEM roughness (std of height in a window) exceeds ROUGH_MAX_M.
Honest limits: planar or DEM ground is taken as given; the DEM error is not modelled here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from services.vio.imu_aided import M_CAM, K_matrix

GRAZING_MIN_DEG = 20.0      # ray elevation below this is rejected (the map point is poorly constrained)
ROUGH_MAX_M = 0.5           # local DEM roughness above this is rejected


@dataclass
class BoresightResult:
    ok: bool
    rotation: np.ndarray        # ENU correction R: true ray = R @ FC-predicted ray (identity when not ok)
    angle_deg: float            # magnitude of B from identity
    inliers: int
    total: int
    reason: str


def _normalise(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def ray_from_pixel(p: np.ndarray, f_px: float, w: int, h: int) -> np.ndarray:
    """Unit camera-frame ray for pixels p (N x 2)."""
    K = K_matrix(f_px, w, h)
    x = np.hstack([p, np.ones((p.shape[0], 1))])
    v_cam = (np.linalg.inv(K) @ x.T).T
    return _normalise(v_cam)


def elevation_deg(d: np.ndarray) -> np.ndarray:
    """Elevation of ENU unit vectors above the horizon (degrees). Ray pointing down: negative, so use -z."""
    return np.degrees(np.arcsin(np.clip(-d[:, 2], -1.0, 1.0)))


def kabsch(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Rotation R minimising sum |R a_i - b_i|^2 (rows are unit vectors)."""
    H = a.T @ b
    U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    D = np.diag([1.0, 1.0, d])
    return Vt.T @ D @ U.T


def estimate_boresight(pix: np.ndarray, ground: np.ndarray, cam_pos: np.ndarray, R_fc: np.ndarray,
                       f_px: float, w: int, h: int, roughness: np.ndarray | None = None,
                       thresh_deg: float = 0.3, iters: int = 400, seed: int = 0) -> BoresightResult:
    """Online boresight from matches. pix (N x 2), ground (N x 3, ENU), cam_pos (3,), R_fc (3x3 body to ENU)."""
    n_total = int(len(pix))
    keep = np.ones(n_total, bool)
    if roughness is not None:
        keep &= roughness <= ROUGH_MAX_M
    d_true = _normalise(ground - cam_pos[None, :])
    keep &= elevation_deg(d_true) >= GRAZING_MIN_DEG
    if keep.sum() < 6:
        return BoresightResult(False, np.eye(3), 0.0, 0, n_total, "TOO_FEW_AFTER_REJECTION")
    pix, d_true = pix[keep], d_true[keep]
    n_total = int(keep.sum())                 # matches actually considered (after rejections)
    v_body = ray_from_pixel(pix, f_px, w, h)             # camera rays
    v_enu = (R_fc @ M_CAM.T @ v_body.T).T                # FC attitude: camera rays into ENU
    rng = np.random.default_rng(seed)
    best_in = None
    best_cnt = -1
    thr = math.sin(math.radians(thresh_deg))
    for _ in range(iters):
        idx = rng.choice(len(v_enu), 3, replace=False)
        R = kabsch(v_enu[idx], d_true[idx])
        resid = np.linalg.norm(d_true - (R @ v_enu.T).T, axis=1)
        inl = resid < thr
        if inl.sum() > best_cnt:
            best_cnt, best_in = int(inl.sum()), inl
    if best_cnt < 6:
        return BoresightResult(False, np.eye(3), 0.0, best_cnt, n_total, "NO_CONSENSUS")
    R = kabsch(v_enu[best_in], d_true[best_in])          # refit on inliers
    # correction in ENU: true ray = R @ (FC-predicted ray). A boresight error shows up as this residual rotation.
    ang = math.degrees(math.acos(np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0)))
    return BoresightResult(True, R, ang, best_cnt, n_total, "OK")

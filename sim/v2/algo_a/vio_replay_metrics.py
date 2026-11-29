"""Metrics for the offline VIO replay (Session 2, algo-a). Pure functions, unit-tested.

align_2d: least-squares rotation + translation (no scale) between two point sets (Umeyama, 2D).
drift_report: aligned error, drift per distance travelled, heading drift between the first and second halves.
"""
import math

import numpy as np


def align_2d(src, dst):
    """Rotation R (2x2) and translation t so that R @ src_i + t ~ dst_i. Returns (R, t, yaw_rad)."""
    src = np.asarray(src, float)
    dst = np.asarray(dst, float)
    ms, md = src.mean(0), dst.mean(0)
    s0, d0 = src - ms, dst - md
    H = s0.T @ d0
    U, _, Vt = np.linalg.svd(H)
    D = np.eye(2)
    D[1, 1] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    t = md - R @ ms
    yaw = math.atan2(R[1, 0], R[0, 0])
    return R, t, yaw


def drift_report(est_xy, gt_xy):
    """est_xy, gt_xy: (N, 2) aligned by time (same N). Returns a dict of drift metrics (metres, degrees, %)."""
    est_xy = np.asarray(est_xy, float)
    gt_xy = np.asarray(gt_xy, float)
    n = len(est_xy)
    if n < 10:
        return {"ok": False, "reason": "TOO_FEW_SAMPLES", "n": n}
    R, t, yaw = align_2d(est_xy, gt_xy)
    aligned = est_xy @ R.T + t
    err = np.linalg.norm(aligned - gt_xy, axis=1)
    path = float(np.sum(np.linalg.norm(np.diff(gt_xy, axis=0), axis=1)))
    h = n // 2
    _, _, yaw1 = align_2d(est_xy[:h], gt_xy[:h])
    _, _, yaw2 = align_2d(est_xy[h:], gt_xy[h:])
    dyaw = math.degrees(math.atan2(math.sin(yaw2 - yaw1), math.cos(yaw2 - yaw1)))
    return {"ok": True, "n": n, "path_m": path, "rms_err_m": float(np.sqrt(np.mean(err ** 2))),
            "max_err_m": float(err.max()), "final_err_m": float(err[-1]),
            "drift_pct_of_path": (100.0 * float(err[-1]) / path) if path > 1.0 else None,
            "yaw_fit_deg": math.degrees(yaw), "heading_drift_deg": dyaw,
            "est_path_m": float(np.sum(np.linalg.norm(np.diff(est_xy, axis=0), axis=1))),
            "path_ratio_est_over_truth": (float(np.sum(np.linalg.norm(np.diff(est_xy, axis=0), axis=1))) / path) if path > 1.0 else None}


def ground_distance_from_body_points(points_body):
    """Distance from the IMU/camera centre to the ground plane fitted through feature points given in the body frame
    (x, y, z per point). Uses range_aided.fit_ground_plane (outlier-robust plane fit). Returns None if too few points."""
    from services.vio.range_aided import fit_ground_plane, ground_plane_quality
    fit = fit_ground_plane(points_body, n_iter=3)
    ok, why = ground_plane_quality(fit, min_inliers=6)
    return (fit["hg"], fit["inliers"], why) if ok else (None, 0 if fit is None else fit["inliers"], why)

"""Range-aided scale for the VIO (Session 2, algo-a). Pure logic; loosely coupled to the VIO output.

The monocular VIO is unscaled: its feature depths and its distances are in VIO units, with metric scale s (metres per
VIO unit). A downward rangefinder measures the distance to the ground along the body z axis, tilt-compensated:
  r_vert = r * cos(roll) * cos(pitch).
The VIO's own distance to the ground plane, hg (VIO units), comes from the depths of its tracked ground features (a plane
fit in the camera frame; the distance from the camera centre to the plane does not depend on the camera tilt).
Measurement model:  r_vert = s * hg + noise.  State: s alone (one scalar Kalman filter).
Because hg is a distance to the ground, not the vertical coordinate, the scale is observable on every frame, including
level flight, over approximately flat ground. Altitude change is extra excitation, not a requirement (tested).
The DEM is not needed to turn the rangefinder into AGL (the rangefinder measures the ground under it); a DEM is used only
to check that the ground is close to a plane (slope and roughness), see `ground_plane_quality`.

Integrity outputs: scale_state(), converged(), scale_displacement().
"""
from __future__ import annotations

import math

import numpy as np


def fit_ground_plane(points_cam, n_iter: int = 3, k_mad: float = 3.0):
    """Least-squares plane through 3-D points (camera frame), with a few outlier-removal passes.
    Returns (normal n (unit, pointing from the camera to the plane), distance hg from the camera centre to the plane,
    residual RMS (m, VIO units), number of inliers used). The camera centre is the origin of the points' frame."""
    P = np.asarray(points_cam, float)
    keep = np.ones(len(P), bool)
    for _ in range(n_iter + 1):
        Q = P[keep]
        if len(Q) < 6:
            return None
        c = Q.mean(0)
        _, _, Vt = np.linalg.svd(Q - c)
        n = Vt[-1]
        d = (P - c) @ n                              # signed distances to the plane, all points
        res = np.abs(d)
        med = np.median(res[keep])
        mad = 1.4826 * np.median(np.abs(res[keep] - med)) + 1e-9
        keep = res <= med + k_mad * mad
    Q = P[keep]
    dist_pts = (Q - c) @ n
    # the plane n.x = e with e = n.c; the camera is at the origin, so its distance is |n.c| (sign chosen so it is positive)
    hg = abs(float(n @ c))
    if n @ c < 0:
        n = -n
    return {"normal": n, "hg": hg, "rms": float(np.sqrt(np.mean(dist_pts ** 2))), "inliers": int(keep.sum())}


def ground_plane_quality(fit, min_inliers: int = 20, max_rms_rel: float = 0.05):
    """Accept a ground fit only if it has enough inliers and is close to a plane (residual small against its distance)."""
    if fit is None or fit["inliers"] < min_inliers or fit["hg"] <= 0:
        return False, "FEW_OR_NO_GROUND_POINTS"
    if fit["rms"] / fit["hg"] > max_rms_rel:
        return False, "NOT_PLANAR"
    return True, "OK"


class RangeAidedScale:
    def __init__(self, s0: float = 1.0, sigma_s0_rel: float = 0.5, sigma_r: float = 0.05, gate_sigma: float = 4.0,
                 r_min: float = 0.3, r_max: float = 40.0, tilt_max_rad: float = math.radians(10.0),
                 conv_rel: float = 0.05):
        self.s = float(s0)
        self.P = (sigma_s0_rel * s0) ** 2
        self.sigma_r = float(sigma_r)
        self.gate = float(gate_sigma)
        self.r_min, self.r_max = float(r_min), float(r_max)
        self.tilt_max = float(tilt_max_rad)
        self.conv_rel = float(conv_rel)
        self.counts = {"ACCEPTED": 0, "REJECT_RANGE_LIMITS": 0, "REJECT_TILT": 0, "REJECT_GATE": 0,
                       "REJECT_GROUND": 0}

    def update(self, hg: float, range_m: float, roll_rad: float, pitch_rad: float, ground_ok: bool = True) -> str:
        """hg: the VIO's distance to the ground plane (VIO units) from ground_plane_quality-accepted features."""
        if not ground_ok or hg is None or hg <= 0:
            self.counts["REJECT_GROUND"] += 1
            return "REJECT_GROUND"
        if not (self.r_min <= range_m <= self.r_max):
            self.counts["REJECT_RANGE_LIMITS"] += 1
            return "REJECT_RANGE_LIMITS"
        if abs(roll_rad) > self.tilt_max or abs(pitch_rad) > self.tilt_max:
            self.counts["REJECT_TILT"] += 1
            return "REJECT_TILT"
        r_vert = range_m * math.cos(roll_rad) * math.cos(pitch_rad)
        S = hg * hg * self.P + self.sigma_r ** 2
        y = r_vert - self.s * hg
        if y * y / S > self.gate ** 2:
            self.counts["REJECT_GATE"] += 1
            return "REJECT_GATE"
        K = self.P * hg / S
        self.s = self.s + K * y
        self.P = (1.0 - K * hg) ** 2 * self.P + K * K * self.sigma_r ** 2     # Joseph form
        self.counts["ACCEPTED"] += 1
        return "ACCEPTED"

    def scale_state(self):
        return {"s": float(self.s), "sigma_s": float(math.sqrt(self.P))}

    def converged(self) -> bool:
        return self.s > 0 and math.sqrt(self.P) / self.s < self.conv_rel

    def scale_displacement(self, d_vio_xy):
        if not self.converged():
            return {"status": "UNSCALED", "d_m": None, "sigma_m": None}
        d = np.asarray(d_vio_xy, float)
        return {"status": "SCALED", "d_m": (float(d[0] * self.s), float(d[1] * self.s)),
                "sigma_m": float(np.linalg.norm(d)) * math.sqrt(self.P)}

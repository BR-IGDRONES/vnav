"""Range-aided scale for the VIO (Session 2, algo-a). Pure logic; loosely coupled to the VIO output.

The monocular VIO estimates position and height only up to an unknown scale s (metres per VIO unit). A downward
rangefinder measures the height above ground, r = s * zv + h0, where zv is the VIO's vertical coordinate and h0 is the
ground offset (flat ground assumed, stated). This is a linear two-state Kalman filter on x = [s, h0]:
  measurement  r_k = [zv_k, 1] x + noise (sigma_r),  innovation gate on the normalised innovation,
  validity     range limits, tilt limit (the range is corrected for tilt; beyond the tilt limit it is rejected).
Integrity outputs:
  scale_state()        s, sigma_s, h0, sigma_h0
  converged()          relative scale sigma below a limit (default 5 %)
  scale_displacement() metric horizontal displacement and its 1-sigma error; UNSCALED until converged.
OBSERVABILITY (stated and tested): the scale is observable only when zv changes, i.e. the vehicle changes altitude.
A level flight leaves the scale unconverged, whatever the rangefinder quality.
"""
from __future__ import annotations

import math

import numpy as np


class RangeAidedScale:
    def __init__(self, s0: float = 1.0, sigma_s0_rel: float = 0.5, h0_0: float = 0.0, sigma_h0_0: float = 5.0,
                 sigma_r: float = 0.05, gate_sigma: float = 4.0, r_min: float = 0.3, r_max: float = 40.0,
                 tilt_max_rad: float = math.radians(10.0), conv_rel: float = 0.05):
        self.x = np.array([float(s0), float(h0_0)])
        self.P = np.diag([(sigma_s0_rel * s0) ** 2, sigma_h0_0 ** 2])
        self.sigma_r = float(sigma_r)
        self.gate = float(gate_sigma)
        self.r_min, self.r_max = float(r_min), float(r_max)
        self.tilt_max = float(tilt_max_rad)
        self.conv_rel = float(conv_rel)
        self.counts = {"ACCEPTED": 0, "REJECT_RANGE_LIMITS": 0, "REJECT_TILT": 0, "REJECT_GATE": 0}

    def update(self, zv: float, range_m: float, roll_rad: float, pitch_rad: float) -> str:
        if not (self.r_min <= range_m <= self.r_max):
            self.counts["REJECT_RANGE_LIMITS"] += 1
            return "REJECT_RANGE_LIMITS"
        if abs(roll_rad) > self.tilt_max or abs(pitch_rad) > self.tilt_max:
            self.counts["REJECT_TILT"] += 1
            return "REJECT_TILT"
        # vertical component of the slant range (the rangefinder points along the body z axis)
        r_vert = range_m * math.cos(roll_rad) * math.cos(pitch_rad)
        H = np.array([zv, 1.0])
        y = r_vert - H @ self.x
        S = float(H @ self.P @ H) + self.sigma_r ** 2
        if y * y / S > self.gate ** 2:
            self.counts["REJECT_GATE"] += 1
            return "REJECT_GATE"
        K = self.P @ H / S
        self.x = self.x + K * y
        I_KH = np.eye(2) - np.outer(K, H)
        self.P = I_KH @ self.P @ I_KH.T + np.outer(K, K) * self.sigma_r ** 2   # Joseph form (stays symmetric, PSD)
        self.counts["ACCEPTED"] += 1
        return "ACCEPTED"

    def scale_state(self):
        return {"s": float(self.x[0]), "sigma_s": float(math.sqrt(self.P[0, 0])), "h0": float(self.x[1]),
                "sigma_h0": float(math.sqrt(self.P[1, 1]))}

    def converged(self) -> bool:
        st = self.scale_state()
        return st["s"] > 0 and st["sigma_s"] / st["s"] < self.conv_rel

    def scale_displacement(self, d_vio_xy):
        """Metric horizontal displacement and its 1-sigma error (from the scale error only), or UNSCALED."""
        st = self.scale_state()
        d = np.asarray(d_vio_xy, float) * st["s"]
        if not self.converged():
            return {"status": "UNSCALED", "d_m": None, "sigma_m": None}
        sigma = float(np.linalg.norm(d_vio_xy)) * st["sigma_s"]
        return {"status": "SCALED", "d_m": (float(d[0]), float(d[1])), "sigma_m": sigma}

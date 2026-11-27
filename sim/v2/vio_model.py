"""VIO ERROR MODEL (labelled, not image-based). Same role as demo-v4's model (src/vnav_vio_model.py):
the displacement is the TRUE displacement between two ticks with injected errors:
  scale error  : scale_frac x distance travelled (demo-v4: 1.5 %)
  heading error: heading_bias_deg rotation of the displacement (demo-v4: 1.0 deg)
  noise        : noise_m standard deviation per tick (demo-v4: 0.02 m); none when stationary (landed)
Seeded and deterministic. Used only in the simulation; the estimator never sees the injected values.
"""
from __future__ import annotations

import math

import numpy as np


class VioErrorModel:
    def __init__(self, scale_frac: float = 0.015, heading_bias_deg: float = 1.0, noise_m: float = 0.02, seed: int = 0):
        self.scale = float(scale_frac)
        self.heading = math.radians(float(heading_bias_deg))
        self.noise_m = float(noise_m)
        self.rng = np.random.default_rng(seed)
        self.prev: tuple[float, float] | None = None

    def process(self, e: float, n: float, stationary: bool) -> tuple[float, float, bool]:
        """Feed the true ENU position; return (dE, dN, ok) for the step since the previous call."""
        if self.prev is None:
            self.prev = (e, n)
            return 0.0, 0.0, True
        dE, dN = e - self.prev[0], n - self.prev[1]
        self.prev = (e, n)
        if not (math.isfinite(dE) and math.isfinite(dN)):
            return 0.0, 0.0, False
        c, s = math.cos(self.heading), math.sin(self.heading)
        dE, dN = c * dE - s * dN, s * dE + c * dN                 # heading bias
        k = 1.0 + self.scale                                        # scale error
        dE, dN = dE * k, dN * k
        if not stationary and self.noise_m > 0:
            dE += float(self.rng.normal(0.0, self.noise_m))
            dN += float(self.rng.normal(0.0, self.noise_m))
        return dE, dN, True

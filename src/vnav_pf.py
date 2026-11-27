"""
Module E: particle filter fusion (Master Guide Module E). State: east, north (metres, local ENU).

Cycle:
  predict   VIO displacement per sample, plus noise proportional to distance travelled (sigma_per_m * d + floor).
  delay     a VPS fix belongs to its capture time t. It is shifted to now with the VIO pose buffer:
            fix_now = fix_t + (VIO_now - VIO_t).
  gate      Mahalanobis gate (3 sigma) against the filter's predicted spread plus the fix covariance.
  update    weights by a Gaussian likelihood of the fix (fix covariance + small outlier floor).
  resample  systematic resampling when the effective particle count is below N/2.
  inject    when the spread is large and a strong fix arrives, replace a fraction of particles around the fix.
  coast     with no accepted fix, predict only: uncertainty grows honestly.
  output    weighted mean, covariance, effective particle count, multimodality flag.
"""
import math
from dataclasses import dataclass

import numpy as np

GATE_SIGMA = 3.0
INJECT_FRACTION = 0.15
INJECT_SPREAD_M = 50.0
OUTLIER_FLOOR = 1e-3


class PoseBuffer:
    """VIO pose history: (t_ns, E, N). Query the pose at any time within the buffer."""

    def __init__(self, max_seconds=5.0):
        self.max_ns = int(max_seconds * 1e9)
        self.t = []; self.E = []; self.N = []

    def add(self, t_ns, E, N):
        self.t.append(int(t_ns)); self.E.append(float(E)); self.N.append(float(N))
        while self.t and self.t[-1] - self.t[0] > self.max_ns:
            self.t.pop(0); self.E.pop(0); self.N.pop(0)

    def at(self, t_ns):
        """Linear interpolation. Returns None if t is outside the buffer (fix too old: reject)."""
        if not self.t or t_ns < self.t[0] or t_ns > self.t[-1]:
            return None
        return (float(np.interp(t_ns, self.t, self.E)), float(np.interp(t_ns, self.t, self.N)))


@dataclass
class Estimate:
    t_ns: int
    E: float
    N: float
    cov: np.ndarray
    sigma_m: float
    neff: float
    multimodal: bool


class ParticleFilter:
    def __init__(self, n=600, init_EN=(0.0, 0.0), init_sigma_m=5.0, seed=0, sigma_per_m=0.05, floor_m=0.05,
                 scale_sd=0.0, heading_sd_rad=0.0):
        """scale_sd, heading_sd_rad: systematic motion-error hypotheses carried per particle (prior, not truth).
        Each particle gets its own scale factor s ~ N(1, scale_sd) and heading offset h ~ N(0, heading_sd_rad).
        Its displacement is s * R(h) * (dE, dN). Spread then grows with distance travelled, as a bias does.
        Defaults (0) keep the original behaviour."""
        self.rng = np.random.default_rng(seed)
        self.n = int(n)
        self.p = self.rng.normal(0, 1, (self.n, 2)) * init_sigma_m + np.array(init_EN, float)
        self.w = np.full(self.n, 1.0 / self.n)
        self.sigma_per_m = sigma_per_m
        self.floor_m = floor_m
        self.scale_sd = float(scale_sd); self.heading_sd = float(heading_sd_rad)
        self._draw_hypotheses(np.arange(self.n))
        self.resamples = 0; self.injections = 0; self.gated = 0; self.accepted = 0

    def _draw_hypotheses(self, idx):
        if not hasattr(self, "s"):
            self.s = np.ones(self.n); self.h = np.zeros(self.n)
        self.s[idx] = 1.0 + (self.rng.normal(0, self.scale_sd, len(idx)) if self.scale_sd > 0 else 0.0)
        self.h[idx] = self.rng.normal(0, self.heading_sd, len(idx)) if self.heading_sd > 0 else 0.0

    # -------- predict
    def predict(self, dE, dN):
        d = math.hypot(dE, dN)
        sd = self.sigma_per_m * d + self.floor_m
        if self.scale_sd > 0 or self.heading_sd > 0:
            c, sn = np.cos(self.h), np.sin(self.h)
            mE = self.s * (c * dE - sn * dN); mN = self.s * (sn * dE + c * dN)
            self.p = self.p + np.stack([mE, mN], axis=1) + self.rng.normal(0, sd, self.p.shape)
        else:
            self.p = self.p + np.array([dE, dN]) + self.rng.normal(0, sd, self.p.shape)

    # -------- coast spread (VIO off): the vehicle could have moved at most max_speed_mps * dt, uniform in direction,
    # so each tick adds a random walk with per-axis sd = max_speed * dt / sqrt(3) (uniform-velocity equivalent).
    def coast_diffuse(self, max_speed_mps, dt_s):
        sd = float(max_speed_mps) * float(dt_s) / math.sqrt(3.0)
        self.p = self.p + self.rng.normal(0, sd, self.p.shape)

    # -------- posterior floor (method: measured VPS error as a floor on the spread).
    # Consecutive VPS fixes share correlated errors (tilt, map offset), so averaging them as independent
    # over-shrinks the spread. The floor keeps the per-axis spread at least at the measured fix error.
    def apply_floor(self, floor_m):
        m = np.average(self.p, axis=0, weights=self.w)
        dev = self.p - m
        var = np.average(dev ** 2, axis=0, weights=self.w)     # per-axis variance (E, N)
        need = np.maximum(float(floor_m) ** 2 - var, 0.0)
        if np.any(need > 0):
            self.p = self.p + self.rng.normal(0, 1, self.p.shape) * np.sqrt(need)[None, :]
            self.floored = getattr(self, "floored", 0) + 1

    # -------- estimate
    def estimate(self, t_ns):
        m = np.average(self.p, axis=0, weights=self.w)
        dev = self.p - m
        cov = (dev * self.w[:, None]).T @ dev / max(self.w.sum(), 1e-12)
        neff = 1.0 / float(np.sum(self.w ** 2))
        # multimodality: share of weight far (> 3 sigma and > 20 m) from the mean
        s = math.sqrt(max(float(np.trace(cov)) / 2.0, 1e-9))
        far = np.hypot(dev[:, 0], dev[:, 1]) > max(3 * s, 20.0)
        multimodal = bool(float(self.w[far].sum()) > 0.3)
        return Estimate(int(t_ns), float(m[0]), float(m[1]), cov, float(math.sqrt(max(np.trace(cov), 0.0))), neff, multimodal)

    # -------- fix handling
    def apply_fix(self, t_now_ns, fix_E, fix_N, fix_sigma_m, t_fix_ns, pose_buffer):
        """Delayed fix: shift to now with the VIO pose buffer, gate, weight, resample, inject.
        Returns (status, shifted_E, shifted_N). status in {'accepted', 'gated', 'stale'}."""
        p_t = pose_buffer.at(t_fix_ns); p_now = pose_buffer.at(t_now_ns)
        if p_t is None or p_now is None:
            return "stale", None, None
        sE = fix_E + (p_now[0] - p_t[0]); sN = fix_N + (p_now[1] - p_t[1])
        est = self.estimate(t_now_ns)
        Rm = np.array([[fix_sigma_m ** 2, 0.0], [0.0, fix_sigma_m ** 2]])
        S = est.cov + Rm
        try:
            Si = np.linalg.inv(S)
        except np.linalg.LinAlgError:
            Si = np.linalg.pinv(S)
        d = np.array([sE, sN]) - np.array([est.E, est.N])
        m2 = float(d @ Si @ d)
        if math.sqrt(m2) > GATE_SIGMA and est.sigma_m < INJECT_SPREAD_M:
            self.gated += 1
            return "gated", sE, sN
        # likelihood of the fix for each particle (diagonal fix covariance)
        dx = self.p[:, 0] - sE; dy = self.p[:, 1] - sN
        lik = np.exp(-0.5 * (dx * dx + dy * dy) / (fix_sigma_m ** 2))
        lik = (1 - OUTLIER_FLOOR) * lik + OUTLIER_FLOOR * np.exp(-0.5 * GATE_SIGMA ** 2)
        self.w = self.w * lik
        self.w = self.w / max(self.w.sum(), 1e-300)
        self.accepted += 1
        # inject when the spread is large (recovery after a long coast)
        if est.sigma_m > INJECT_SPREAD_M:
            k = int(INJECT_FRACTION * self.n)
            idx = self.rng.choice(self.n, k, replace=False)
            self.p[idx] = self.rng.normal(0, fix_sigma_m, (k, 2)) + np.array([sE, sN])
            self._draw_hypotheses(idx)
            self.w[idx] = 1.0 / self.n
            self.w = self.w / self.w.sum()
            self.injections += 1
        if 1.0 / float(np.sum(self.w ** 2)) < self.n / 2:
            self.resample()
        return "accepted", sE, sN

    def resample(self):
        """Systematic resampling."""
        positions = (self.rng.random() + np.arange(self.n)) / self.n
        c = np.cumsum(self.w); c[-1] = 1.0
        idx = np.searchsorted(c, positions)
        self.p = self.p[idx]
        if hasattr(self, "s"):
            self.s = self.s[idx]; self.h = self.h[idx]
        self.w = np.full(self.n, 1.0 / self.n)
        self.resamples += 1

"""Simulated IMU for Session 2 algorithm A5 (SYNTHETIC, labelled; not a sensor measurement).

Truth source: SITL SIM_STATE (10 Hz from the simulator): body angular rates xgyro/ygyro/zgyro [rad/s],
body accelerations xacc/yacc/zacc [m/s^2], attitude quaternion q1..q4 (body to NED, w first).
Output: IMU samples on a clean grid t_k = k / RATE_HZ (exact timestamps, no jitter).

Causality: samples are produced only up to the newest received truth time. Each sample is linearly
interpolated between the two truth samples that bracket it. Nothing from the future is used.

Measurement model (STATED; the estimator never sees the injected values):
  gyro  = w_true + b_g(t) + n_g,   n_g ~ N(0, sigma_g^2) per sample, sigma_g = ND_G * sqrt(RATE_HZ)
          ND_G = 3.5e-4 rad/s/sqrt(Hz)   (about 0.02 deg/s/sqrt(Hz); assumed MEMS grade)
          b_g(0) ~ N(0, 0.003 rad/s) (about 0.17 deg/s), random walk sigma_rw = 1e-5 rad/s/sqrt(s)
  accel = a_true + b_a + n_a,      n_a ~ N(0, sigma_a^2), sigma_a = ND_A * sqrt(RATE_HZ), ND_A = 0.02 m/s^2/sqrt(Hz)
          b_a ~ N(0, 0.05 m/s^2), constant over a run
Limitation (stated): truth is 10 Hz, so the simulated content above about 5 Hz is missing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RATE_HZ = 200
ND_G = 3.5e-4
ND_A = 0.02
BIAS_G0_SIG = 0.003
BIAS_G_RW = 1e-5
BIAS_A_SIG = 0.05


@dataclass
class TruthSample:
    t: float                # truth time base (s, SITL boot clock)
    q: np.ndarray           # attitude quaternion (w, x, y, z), body to NED
    w: np.ndarray           # body rates (rad/s)
    a: np.ndarray           # body accelerations (m/s^2)


@dataclass
class ImuSample:
    t: float
    gyro: np.ndarray        # rad/s, measured
    accel: np.ndarray       # m/s^2, measured


class SimIMU:
    """Causal 200 Hz IMU generator fed with 10 Hz truth samples."""

    def __init__(self, seed: int = 0, rate_hz: int = RATE_HZ):
        self.rate = int(rate_hz)
        self.dt = 1.0 / self.rate
        self.rng = np.random.default_rng(seed)
        self.bias_g = self.rng.normal(0.0, BIAS_G0_SIG, 3)
        self.bias_a = self.rng.normal(0.0, BIAS_A_SIG, 3)
        self.sig_g = ND_G * np.sqrt(self.rate)
        self.sig_a = ND_A * np.sqrt(self.rate)
        self.sig_rw = BIAS_G_RW * np.sqrt(self.dt)
        self._truth: list[TruthSample] = []
        self._next_k: int | None = None      # index of the next IMU sample to produce
        self.samples_made = 0

    def add_truth(self, s: TruthSample) -> list[ImuSample]:
        """Feed one truth sample; return the IMU samples that are now fully bracketed (causal)."""
        if self._truth and s.t <= self._truth[-1].t:
            return []                          # out-of-order or duplicate truth: ignored
        self._truth.append(s)
        if self._next_k is None:
            self._next_k = int(np.ceil(s.t * self.rate))
            self._truth = self._truth[-2:]
            return []
        out: list[ImuSample] = []
        a0, a1 = self._truth[-2], self._truth[-1]
        k = self._next_k
        while k / self.rate <= a1.t + 1e-12 and a0.t <= k / self.rate:
            t = k / self.rate
            f = (t - a0.t) / (a1.t - a0.t)
            w = (1.0 - f) * a0.w + f * a1.w
            a = (1.0 - f) * a0.a + f * a1.a
            self.bias_g = self.bias_g + self.rng.normal(0.0, self.sig_rw, 3)
            gyro = w + self.bias_g + self.rng.normal(0.0, self.sig_g, 3)
            accel = a + self.bias_a + self.rng.normal(0.0, self.sig_a, 3)
            out.append(ImuSample(t=t, gyro=gyro, accel=accel))
            k += 1
        self._next_k = k
        self._truth = self._truth[-2:]
        self.samples_made += len(out)
        return out

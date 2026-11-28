"""IMU noise model from Allan variance (Session 2, algo-a). Pure logic, unit-tested.

Inputs are real bench data: a static log of raw IMU samples (for example from the Cube Orange dataflash IMU message).
  allan_deviation(x, rate_hz, taus)  overlapping Allan deviation of one axis (x = rate or specific force)
  derive_params(taus, adev)          angle/velocity random walk N, bias instability B, rate/acceleration random walk K
  simulate(n, rate_hz, params, rng)  white noise N and random-walk bias K (bias instability is not simulated: stated)
Units: gyro N in rad/s/sqrt(Hz), K in rad/s^2... per IEEE 952: K in (rad/s)/sqrt(s); accel N in m/s/sqrt(s), K in m/s^2/sqrt(s).
"""
from __future__ import annotations

import math

import numpy as np


def allan_deviation(x, rate_hz: float, taus_s) -> dict:
    """Overlapping Allan deviation of x (rate signal) at each averaging time tau (seconds)."""
    x = np.asarray(x, float)
    theta = np.cumsum(x - x.mean()) / rate_hz                  # integrated signal (seconds x units)
    out = {}
    for tau in taus_s:
        m = int(round(tau * rate_hz))
        n = len(theta)
        if m < 1 or n < 2 * m + 2:
            continue
        d = theta[2 * m:] - 2.0 * theta[m:n - m] + theta[:n - 2 * m]
        out[float(tau)] = math.sqrt(np.mean(d * d) / (2.0 * (m / rate_hz) ** 2))
    return out


def derive_params(adev: dict) -> dict:
    """IEEE 952 parameters from an Allan curve {tau: sigma}. Reads the -1/2 slope region (white noise: N) and the
    +1/2 slope region (rate random walk: K); bias instability B = min(sigma) / 0.664. Returns None where a region is absent."""
    taus = np.array(sorted(adev))
    sig = np.array([adev[t] for t in taus])
    if len(taus) < 4:
        raise ValueError("need at least 4 averaging times")
    slope = np.gradient(np.log(sig), np.log(taus))
    white = (slope > -0.6) & (slope < -0.4)
    rw = (slope > 0.4) & (slope < 0.6)
    N = float(np.median(sig[white] * np.sqrt(taus[white]))) if white.any() else None
    K = float(np.median(sig[rw] * np.sqrt(3.0 / taus[rw]))) if rw.any() else None
    B = float(sig.min() / 0.664)
    return {"N": N, "K": K, "B": B, "white_points": int(white.sum()), "rw_points": int(rw.sum())}


def simulate(n: int, rate_hz: float, params: dict, rng: np.random.Generator) -> np.ndarray:
    """White noise with density N plus a random-walk bias with rate K. Bias instability is NOT simulated (stated)."""
    dt = 1.0 / rate_hz
    white = rng.normal(0.0, params["N"] / math.sqrt(dt), n) if params.get("N") else np.zeros(n)
    walk = np.cumsum(rng.normal(0.0, 1.0, n)) * (params["K"] * math.sqrt(dt)) if params.get("K") else np.zeros(n)
    return white + walk

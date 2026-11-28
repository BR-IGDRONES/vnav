"""A1 boresight calibration procedure (operator, GPS-available). Pure logic.

Observations: (agl, offset_e, offset_n) for each accepted VPS fix during the calibration climb, where the offset is the fix
minus the GPS reference position at the same time. Model: offset_e = slope * agl + intercept (+ noise). The camera
boresight error b (rad) shifts the view along the ground by agl * tan(b), so slope = tan(b). The result is the ordinary
least-squares regression over the WHOLE calibration (not the last update), with its standard error and a 95 % interval.
"""
from __future__ import annotations

import math

import numpy as np

T95 = 1.96          # large-sample two-sided 95 % (n is in the hundreds)


def calibrate(obs) -> dict:
    a = np.array([o[0] for o in obs], float)
    y = np.array([o[1] for o in obs], float)
    n = len(a)
    if n < 20 or (a.max() - a.min()) < 100.0:
        return {"ok": False, "reason": "NEED_20_FIXES_AND_100M_SPAN", "n": n}
    A = np.column_stack([a, np.ones_like(a)])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    slope, icpt = float(coef[0]), float(coef[1])
    resid = y - A @ coef
    s2 = float(resid @ resid) / max(n - 2, 1)
    cov = s2 * np.linalg.inv(A.T @ A)
    se_slope = math.sqrt(cov[0, 0])
    b = math.degrees(math.atan(slope))
    lo = math.degrees(math.atan(slope - T95 * se_slope))
    hi = math.degrees(math.atan(slope + T95 * se_slope))
    return {"ok": True, "n": n, "agl_span_m": float(a.max() - a.min()), "boresight_deg": b,
            "ci95_deg": [lo, hi], "half_width_deg": (hi - lo) / 2.0, "intercept_m": icpt,
            "residual_sigma_m": math.sqrt(s2)}

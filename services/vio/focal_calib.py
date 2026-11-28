"""A9 online focal-length calibration from wrong intrinsics (Session 2, algo-a). Pure logic.

A matched image shift of shift_px pixels between two frames, whose ground positions are known to d_known metres at
altitude AGL, gives f = shift_px * AGL / d_known (pinhole, nadir, planar ground). With a wrong assumed focal length, the
metric conversions are off by the same ratio, so the estimate is taken from the pairs directly. The estimator stays
DEGRADED until it has enough pairs over enough altitude and the pairs agree; then it reports CONVERGED with the spread.
Distortion (k1) is NOT estimated here: the renderer has no distortion model, so k1 cannot be tested in this lane.
"""
from __future__ import annotations

import math


class FocalCalibrator:
    def __init__(self, f_assumed_px: float, min_pairs: int = 30, min_d_m: float = 20.0,
                 min_agl_span_m: float = 60.0, max_rel_spread: float = 0.02):
        self.f_assumed = float(f_assumed_px)
        self.min_pairs = int(min_pairs)
        self.min_d = float(min_d_m)
        self.min_span = float(min_agl_span_m)
        self.max_spread = float(max_rel_spread)
        self.samples = []
        self.aglmin = None
        self.aglmax = None

    def add_pair(self, shift_px: float, agl_m: float, d_known_m: float) -> None:
        if d_known_m < self.min_d or agl_m <= 0 or not math.isfinite(shift_px) or shift_px <= 0:
            return
        self.samples.append(shift_px * agl_m / d_known_m)
        self.aglmin = agl_m if self.aglmin is None else min(self.aglmin, agl_m)
        self.aglmax = agl_m if self.aglmax is None else max(self.aglmax, agl_m)

    def estimate(self) -> dict:
        n = len(self.samples)
        if n == 0:
            return {"status": "DEGRADED", "reason": "NO_PAIRS", "n": 0, "f_px": self.f_assumed}
        f = sorted(self.samples)[n // 2]                       # median: robust to outlier pairs
        span = (self.aglmax - self.aglmin) if self.aglmax is not None else 0.0
        mad = sorted(abs(x - f) for x in self.samples)[n // 2]
        rel = mad / f if f > 0 else float("inf")
        if n < self.min_pairs:
            return {"status": "DEGRADED", "reason": "FEW_PAIRS", "n": n, "f_px": f, "rel_spread": rel}
        if span < self.min_span:
            return {"status": "DEGRADED", "reason": "NARROW_ALTITUDE", "n": n, "f_px": f, "rel_spread": rel}
        if rel > self.max_spread:
            return {"status": "DEGRADED", "reason": "PAIRS_DISAGREE", "n": n, "f_px": f, "rel_spread": rel}
        return {"status": "CONVERGED", "reason": "NONE", "n": n, "f_px": f, "rel_spread": rel,
                "f_error_vs_assumed": f / self.f_assumed - 1.0}

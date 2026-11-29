"""A7 memory, product-path wiring (Session 1, 28 Nov 2026). OFF unless VNAV_MEMORY_FIX=1 (the runners check the flag).

Uses Session 2's A7 functions unchanged (image_memory: make_keyframe, relative_displacement, select_memory_fix). Session 2's
wiring list (docs/algo_a_results.md, 'Product-path port for Session 1'):
  1. keyframes: AGL at least 60 m and the estimate moved at least 35 m since the last keyframe; frame = the processed frame the VIO
     uses, attitude = the FC's, sigma = the estimate's sigma at that time.
  2. memory matching only below the VPS band (145.8 m AGL) and only when the VPS gave no fix in the last second (the VPS has
     priority); the three nearest keyframes whose footprints overlap, rate-limited to one try per keyframe per 5 s.
  3. intake: fusion.accept_memory_fix with the keyframe sigma and the match sigma (2 + 0.01 x displacement).
  4. gate before intake: the candidate within max(30 m, 3 sigma) of the estimate.
"""
from __future__ import annotations

import math

import numpy as np

from services.flight_memory.image_memory import make_keyframe, relative_displacement, select_memory_fix

KF_AGL_MIN_M = 60.0
KF_SPACING_M = 35.0
VPS_BAND_MIN_M = 145.8
VPS_PRIORITY_S = 1.0
TRY_PERIOD_S = 5.0
K_NEAREST = 3
MIN_INLIERS = 40
GATE_MIN_M = 30.0
GATE_SIGMA = 3.0
MAX_KEYFRAMES = 80


def euler_to_R(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """Body to NED rotation from roll, pitch, yaw (ZYX, the aerospace convention, as Session 2's quat_to_R)."""
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])


class MemoryWiring:
    def __init__(self, f_px: float):
        self.f_px = float(f_px)
        self.frame = None            # (image, t_s): the latest usable processed frame
        self.R = None                # FC attitude matrix (body to NED)
        self.agl = None
        self.kfs: list = []
        self.last_kf_xy = None
        self.last_try: dict = {}
        self.last_vps_t = -1e9
        self.next_idx = 0
        self.counts = {"keyframes": 0, "tries": 0, "candidates": 0, "gate_rejected": 0, "accepted": 0}

    def on_frame(self, image: np.ndarray, t_s: float) -> None:
        self.frame = (image, float(t_s))

    def on_attitude(self, roll: float, pitch: float, yaw: float) -> None:
        if all(math.isfinite(v) for v in (roll, pitch, yaw)):
            self.R = euler_to_R(roll, pitch, yaw)

    def on_agl(self, agl: float) -> None:
        self.agl = float(agl) if agl is not None and math.isfinite(agl) else None

    def on_vps_accepted(self, t_s: float) -> None:
        self.last_vps_t = float(t_s)

    def on_estimate(self, t_s: float, e: float, n: float, sigma: float) -> bool:
        """Store a keyframe when the rules allow it. Returns True when one was stored."""
        if self.agl is None or self.agl < KF_AGL_MIN_M or self.frame is None or self.R is None:
            return False
        if not (math.isfinite(e) and math.isfinite(n)):
            return False
        if self.last_kf_xy is not None and math.hypot(e - self.last_kf_xy[0], n - self.last_kf_xy[1]) < KF_SPACING_M:
            return False
        img, _ = self.frame
        kf = make_keyframe(self.next_idx, float(t_s), float(e), float(n), self.agl, self.f_px, img, self.R,
                           sigma=float(sigma))
        self.kfs.append(kf)
        self.kfs = self.kfs[-MAX_KEYFRAMES:]
        self.next_idx += 1
        self.last_kf_xy = (e, n)
        self.counts["keyframes"] += 1
        return True

    def try_fix(self, t_s: float, e: float, n: float, sigma: float):
        """A memory fix for the current estimate, or None. Returns a dict with accepted True (passed the gate) or False."""
        if self.agl is None or self.agl >= VPS_BAND_MIN_M or self.frame is None or self.R is None or not self.kfs:
            return None
        if t_s - self.last_vps_t < VPS_PRIORITY_S:
            return None                                   # the VPS has priority in its window
        img, _ = self.frame
        R, agl = self.R, self.agl

        def try_match(kf):
            self.last_try[kf.idx] = t_s
            self.counts["tries"] += 1
            out = relative_displacement(kf, img, R, agl, self.f_px)
            inl = out[1] if isinstance(out, tuple) and len(out) == 2 else 0
            self.counts["inl_max"] = max(self.counts.get("inl_max", 0), int(inl or 0))   # diagnostic: best inlier count so far
            self.counts["inl_sum"] = self.counts.get("inl_sum", 0) + int(inl or 0)
            if out[0] is None:
                self.counts["no_match"] = self.counts.get("no_match", 0) + 1
            return out

        def can_try(kf):
            return t_s - self.last_try.get(kf.idx, -1e9) >= TRY_PERIOD_S

        res = select_memory_fix(self.kfs, e, n, agl, self.f_px, try_match, can_try,
                                k_nearest=K_NEAREST, min_inliers=MIN_INLIERS)
        if res is None:
            return None
        kf, (dE, dN), inl = res
        self.counts["candidates"] += 1
        ce, cn = kf.e + dE, kf.n + dN
        gate = max(GATE_MIN_M, GATE_SIGMA * float(sigma))
        if math.hypot(ce - e, cn - n) > gate:
            self.counts["gate_rejected"] += 1
            return {"accepted": False, "reason": "GATE", "east": ce, "north": cn, "kf_idx": kf.idx, "inliers": inl}
        self.counts["accepted"] += 1
        return {"accepted": True, "reason": "NONE", "east": ce, "north": cn, "kf_sigma": float(kf.sigma),
                "match_sigma": 2.0 + 0.01 * math.hypot(dE, dN), "kf_idx": kf.idx, "inliers": inl}

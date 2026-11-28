"""VPS core (v2): envelope check, fix verification and the wrong-fix guard. Pure logic.

A fix is accepted only if ALL of these hold (master guide Module D; system design F2):
  1. the AGL is inside the camera profile's VPS band (else OFF, reason ENVELOPE),
  2. enough inliers and inlier ratio,
  3. homography sanity: scale near 1 and rotation near 0 after normalisation, no extreme skew,
  4. grazing-angle and DEM-roughness rejection (A1; the threshold is an input here),
  5. consistency with the filter prior: the fix lies within the prior's 3-sigma plus a floor.
Every rejection carries a reason code. Thresholds are TARGETS, calibrated on correct and wrong-place pairs
(acceptance test, A3). Wrong fixes must be zero in the honest benchmark (SR-04).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class VpsParams:
    min_inliers: int = 25             # target
    min_inlier_ratio: float = 0.5     # target
    scale_tol: float = 0.15           # homography scale after normalisation within 1 +- tol (target)
    max_rotation_deg: float = 5.0     # target
    max_skew: float = 0.2             # target
    grazing_min_deg: float = 25.0     # elevation below this at the image centre is rejected (A1 sets it)
    band_min_agl_m: float = 145.8     # from the 2.8 mm profile (calculated, OV9281)
    band_max_agl_m: float = 466.7
    prior_floor_m: float = 5.0        # consistency floor added to the prior sigma
    gate_sigma: float = 3.0


@dataclass
class MatchResult:
    inliers: int
    total: int
    scale: float
    rotation_deg: float
    skew: float
    shift_e_m: float
    shift_n_m: float
    sigma_m: float


@dataclass
class Verdict:
    accepted: bool
    health: str        # OK / OFF / DEGRADED
    reason: str


def envelope(agl_m: float, p: VpsParams) -> Verdict | None:
    if not (p.band_min_agl_m <= agl_m <= p.band_max_agl_m):
        return Verdict(False, "OFF", "ENVELOPE")
    return None


def verify(m: MatchResult, agl_m: float, grazing_deg: float, prior_e: float, prior_n: float,
           prior_sigma_m: float, fix_e: float, fix_n: float, p: VpsParams) -> Verdict:
    """Return the verdict for one candidate fix. Order matters: cheap and absolute checks first."""
    env = envelope(agl_m, p)
    if env is not None:
        return env
    if not all(math.isfinite(x) for x in (m.scale, m.rotation_deg, m.skew, fix_e, fix_n, agl_m)):
        return Verdict(False, "DEGRADED", "NO_MATCH")
    if m.total <= 0 or m.inliers < p.min_inliers or m.inliers / m.total < p.min_inlier_ratio:
        return Verdict(False, "DEGRADED", "NO_MATCH")
    if abs(m.scale - 1.0) > p.scale_tol or abs(m.rotation_deg) > p.max_rotation_deg or m.skew > p.max_skew:
        return Verdict(False, "DEGRADED", "NO_MATCH")
    if grazing_deg < p.grazing_min_deg:
        return Verdict(False, "DEGRADED", "NO_MATCH")
    radius = p.gate_sigma * prior_sigma_m + p.prior_floor_m
    if math.hypot(fix_e - prior_e, fix_n - prior_n) > radius:
        return Verdict(False, "DEGRADED", "WRONG_FIX_RISK")
    return Verdict(True, "OK", "NONE")


def boresight_corrected(fix_e: float, agl_m: float, bore_est_deg: float) -> float:
    """East of the view centre corrected for the calibrated boresight estimate: the view centre is shifted east by
    agl * tan(bore). Must be applied BEFORE verify() (Session 3, 28 Nov 2026): at 3 km the shift is about 78 m, and a fix
    verified before the correction fails the prior gate as WRONG_FIX_RISK on every frame."""
    return fix_e - agl_m * math.tan(math.radians(bore_est_deg))


def search_radius(prior_sigma_m: float, footprint_m: float, p: VpsParams, lo: float = 10.0,
                  hi: float = 2000.0) -> float:
    """Search window radius around the prior: 3 sigma plus half the footprint, clamped (master guide D.3)."""
    return min(max(p.gate_sigma * prior_sigma_m + 0.5 * footprint_m, lo), hi)

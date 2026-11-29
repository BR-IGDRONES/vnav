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


# Band rule (product): the upper limit is where one map pixel covers one camera pixel, GSD x f_px; the lower limit is a fixed
# multiple of the GSD. The multiple is a TWO-POINT INFERENCE from the reference configuration (0.5 m map: 145.8 m lower limit),
# not a measured law: 291.6 = 145.8 / 0.5. With a 0.5 m map this rule returns the reference band (145.8 to 466.7 m).
BAND_MIN_PER_GSD = 291.6


def band_for_map(gsd_m: float, f_px: float) -> tuple[float, float]:
    """The VPS altitude band for a map with pixel size gsd_m, as (min_agl_m, max_agl_m)."""
    if gsd_m <= 0 or f_px <= 0:
        raise ValueError("gsd and focal length must be positive")
    return BAND_MIN_PER_GSD * gsd_m, gsd_m * f_px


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


def fix_uncertainty(sigma_match_m: float, agl_m: float, bore_resid_deg: float, gsd_m: float,
                    georef_sd_m: float = 0.0) -> tuple[float, float]:
    """Sigma and bias allowance of one VPS fix (28 Nov 2026; terms from Session 3's decomposition, algo_b_results.md).
    sigma (1 sigma, per axis, added in quadrature): the match term, the boresight residual times AGL, the map's georeferencing
    uncertainty (a per-map-package value: about 3 m for the Sentinel-2 pair, 0 for the synthetic world), and the pixel
    quantisation term 0.5 x GSD. bias (metres, the systematic part, summed without cancellation): the boresight term, the
    georeferencing term and the half-pixel centre term. The protection level adds the bias (fusion core), so it covers the
    systematic error and not only k x sigma. At 160 m on the 0.5 m synthetic map the bias is about 0.8 m; at 3,300 m on a
    10 m map it is about 19 m (11.3 + 3 + 5), against the measured -19.6 m east error."""
    bore = agl_m * math.tan(math.radians(max(bore_resid_deg, 0.0))) if math.isfinite(agl_m) and agl_m > 0 else 0.0
    half_px = 0.5 * max(gsd_m, 0.0)
    georef = max(georef_sd_m, 0.0)
    sigma = math.hypot(max(2.0, sigma_match_m * 0.5), bore, georef, half_px)
    bias = bore + georef + half_px
    return sigma, bias


def boresight_corrected(fix_e: float, agl_m: float, bore_est_deg: float) -> float:
    """East of the view centre corrected for the calibrated boresight estimate: the view centre is shifted east by
    agl * tan(bore). Must be applied BEFORE verify() (Session 3, 28 Nov 2026): at 3 km the shift is about 78 m, and a fix
    verified before the correction fails the prior gate as WRONG_FIX_RISK on every frame."""
    return fix_e - agl_m * math.tan(math.radians(bore_est_deg))


def search_radius(prior_sigma_m: float, footprint_m: float, p: VpsParams, lo: float = 10.0,
                  hi: float = 2000.0) -> float:
    """Search window radius around the prior: 3 sigma plus half the footprint, clamped (master guide D.3)."""
    return min(max(p.gate_sigma * prior_sigma_m + 0.5 * footprint_m, lo), hi)

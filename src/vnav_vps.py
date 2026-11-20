"""
Module D: VPS, absolute position from the map (Master Guide Module D).

Pipeline per frame (all steps are checked and every rejection carries a reason):
 1. Envelope (Module H): AGL must lie inside the VPS band of the active camera profile. Outside it, VPS is off.
 2. Normalise: scale the frame to the map resolution, using GSD = AGL / f_px. Frame is north-up (yaw 0 nominal).
 3. Search window: map crop around the prior, radius = 3 sigma + half the footprint, clamped.
 4. Matching: INTERIM matcher = SIFT + ratio test. (SuperPoint weights are non-commercial; LightGlue (Apache-2.0)
    with a permissive keypoint model, e.g. ALIKED (BSD-3-Clause), replaces SIFT after licence checks and install.)
 5. Geometry: RANSAC homography frame -> window; project the image centre to map and then to ENU.
 6. Verification, all must pass: inlier count, inlier ratio, homography sanity (scale near 1 after normalisation,
    small rotation), and gating against the prior (fix inside the gate).
Output: VpsFix (t_capture, E, N, sigma, inliers, ratio, accepted, reason).

The interim matcher's thresholds are provisional. They are set from correct-place vs wrong-place test pairs
(zero false accepts required). All tests here are SYNTHETIC.
"""
import math
from dataclasses import dataclass, asdict

import cv2
import numpy as np

MIN_INLIERS = 25
MIN_INLIER_RATIO = 0.5
MAX_SCALE_DEV = 0.10          # |scale - 1| after normalisation
MAX_ROT_DEG = 5.0             # nominal yaw is 0 (north-up); larger rotation is not trusted here
RANSAC_PX = 3.0
RATIO = 0.75


@dataclass
class VpsFix:
    t_capture_ns: int
    E: float
    N: float
    sigma_m: float
    inliers: int
    inlier_ratio: float
    accepted: bool
    reason: str

    def as_dict(self):
        return asdict(self)


def vps_band(prof, map_r):
    """VPS band in metres AGL for a profile and map resolution (Module H): lower = footprint 200 m, upper = GSD = map_r."""
    fpx = prof["intrinsics"]["fx_px"] if "intrinsics" in prof and prof["intrinsics"].get("fx_px") else \
        prof["lens"]["focal_mm_nominal"] / prof["config"]["pixel_pitch_mm_effective"]
    W = prof["config"]["width"]
    h_min = 200.0 * fpx / W
    h_max = map_r * fpx
    return h_min, h_max, fpx


def normalise(frame_gray, agl_m, f_px, map_r):
    """Scale the frame so that one frame px equals one map px. Returns (image, scale factor frame->map)."""
    gsd = agl_m / f_px                        # m per frame px at nadir
    s = gsd / map_r                           # map px per frame px
    img = cv2.resize(frame_gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    return img, s


class SiftMatcher:
    def __init__(self, n_features=2000):
        self.sift = cv2.SIFT_create(nfeatures=n_features)
        self.bf = cv2.BFMatcher(cv2.NORM_L2)

    def match(self, a, b):
        ka, da = self.sift.detectAndCompute(a, None)
        kb, db = self.sift.detectAndCompute(b, None)
        if da is None or db is None or len(ka) < 4 or len(kb) < 4:
            return None, None, 0
        pairs = self.bf.knnMatch(da, db, k=2)
        good = [m for m, n in (p for p in pairs if len(p) == 2) if m.distance < RATIO * n.distance]
        if len(good) < 4:
            return None, None, len(good)
        pa = np.float32([ka[m.queryIdx].pt for m in good]); pb = np.float32([kb[m.trainIdx].pt for m in good])
        return pa, pb, len(good)


def localize(frame_gray, t_ns, agl_m, prof, map_r, world, E0, N_top, prior_EN, sigma_prior_m,
             matcher=None, search_radius_m=None, footprint_fraction=0.5):
    """Localise one frame against a map raster `world` (north-up, metres per px = map_r).
    prior_EN: (E, N) prior. sigma_prior_m: 1-sigma of the prior. Returns VpsFix."""
    matcher = matcher or SiftMatcher()
    h_min, h_max, fpx = vps_band(prof, map_r)
    if not (h_min <= agl_m <= h_max):
        return VpsFix(t_ns, float("nan"), float("nan"), float("nan"), 0, 0.0, False, "outside_envelope")
    img, s = normalise(frame_gray, agl_m, fpx, map_r)
    fp_m = agl_m * frame_gray.shape[1] / fpx                       # footprint width (m)
    radius = search_radius_m or (3.0 * sigma_prior_m + footprint_fraction * fp_m)
    radius = min(max(radius, 10.0), 2000.0)
    E, N = prior_EN
    cx = (E - E0) / map_r; cy = (N_top - N) / map_r                  # prior in map px
    half = int(math.ceil(radius / map_r))
    x0, y0 = int(cx - half), int(cy - half)
    x1, y1 = int(cx + half), int(cy + half)
    H_map, W_map = world.shape
    x0c, y0c = max(0, x0), max(0, y0); x1c, y1c = min(W_map, x1), min(H_map, y1)
    if x1c - x0c < 32 or y1c - y0c < 32:
        return VpsFix(t_ns, float("nan"), float("nan"), float("nan"), 0, 0.0, False, "window_outside_map")
    win = np.ascontiguousarray(world[y0c:y1c, x0c:x1c])
    pa, pb, n_good = matcher.match(img, win)
    if pa is None:
        return VpsFix(t_ns, float("nan"), float("nan"), float("nan"), n_good, 0.0, False, "no_match")
    Hm, mask = cv2.findHomography(pa, pb, cv2.RANSAC, RANSAC_PX)
    if Hm is None:
        return VpsFix(t_ns, float("nan"), float("nan"), float("nan"), 0, 0.0, False, "no_homography")
    inl = int(mask.sum()); ratio = inl / len(pa)
    # homography sanity: scale and rotation of the frame->map transform
    A = Hm[:2, :2]
    sc = math.sqrt(abs(np.linalg.det(A)))
    rot = math.degrees(math.atan2(A[1, 0] - A[0, 1], A[0, 0] + A[1, 1]))
    # image centre of the normalised frame -> window -> map -> ENU
    cen = np.float32([[img.shape[1] / 2.0, img.shape[0] / 2.0]]).reshape(1, 1, 2)
    wpt = cv2.perspectiveTransform(cen, Hm).reshape(2)
    mx = x0c + wpt[0]; my = y0c + wpt[1]
    Efix = E0 + mx * map_r; Nfix = N_top - my * map_r
    gate = 3.0 * sigma_prior_m + footprint_fraction * fp_m
    d_prior = math.hypot(Efix - E, Nfix - N)
    reason = "accepted"
    if inl < MIN_INLIERS:
        reason = "few_inliers"
    elif ratio < MIN_INLIER_RATIO:
        reason = "low_inlier_ratio"
    elif abs(sc - 1.0) > MAX_SCALE_DEV or abs(rot) > MAX_ROT_DEG:
        reason = "homography_insane"
    elif d_prior > gate:
        reason = "outside_gate"
    sigma = max(1.0, 0.5 * fp_m / max(inl, 1) ** 0.5 + map_r)        # coarse, honest: shrinks with inliers
    return VpsFix(t_ns, float(Efix), float(Nfix), float(sigma), inl, float(ratio), reason == "accepted", reason)

"""A7 flight memory: image keyframes and relative position from a keyframe (Session 2, algo-a). Pure logic, offline.

On the climb the vehicle stores a keyframe: its estimated position, its AGL and its camera frame. On the descent
below the VPS band, the current frame is matched to the keyframe, and the displacement between them gives a relative
position measurement. The correction (keyframe position + displacement) is a candidate fix, accepted only through the
same kind of verification as a VPS fix (match quality, consistency with the estimate), never blindly.

Method (relative_displacement):
  1. Rectify each frame to the north-up nadir plane with its own attitude (FC attitude, time aligned).
  2. Bring both to a common ground resolution: scale each by (AGL / f) relative to the common GSD.
  3. Match with SIFT + RANSAC homography between the two rectified images.
  4. The displacement is the shift of the image centre under the homography, in metres.
Honest limits: a planar ground is assumed; the matcher is SIFT (not the learned matchers); the attitude error enters
the rectification (see docs/algo_a_results.md, A5 findings).
"""
from __future__ import annotations

from dataclasses import dataclass

import math

import cv2
import numpy as np

from services.vio.imu_aided import rectify_to_nadir

MIN_MATCH_AGL_M = 30.0  # below this the frame scale collapses (touchdown): no memory match
VPS_BAND_MIN_AGL_M = 145.8   # the descent below this uses the memory (the VPS band lower edge, sim/v2/live.py)


@dataclass
class ImageKeyframe:
    idx: int
    t_s: float
    e: float                 # estimated ENU position at the keyframe (m)
    n: float
    agl: float               # AGL at the keyframe (m)
    f_px: float              # focal length of the frames (px)
    R_fc: np.ndarray         # FC attitude of the keyframe (3x3, body to ENU)
    rect: np.ndarray         # the keyframe rectified to the nadir plane (uint8)
    sigma: float = 0.0       # the estimate's horizontal sigma when the keyframe was stored (m): never treated as more certain


def _sift_homography(a: np.ndarray, b: np.ndarray, min_inliers: int = 25):
    sift = cv2.SIFT_create(nfeatures=1500)
    ka, da = sift.detectAndCompute(a, None)
    kb, db = sift.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 8 or len(kb) < 8:
        return None, 0
    bf = cv2.BFMatcher(cv2.NORM_L2)
    pairs = bf.knnMatch(da, db, k=2)
    good = [m for m, n in (p for p in pairs if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(good) < min_inliers:
        return None, len(good)
    pa = np.float32([ka[m.queryIdx].pt for m in good])
    pb = np.float32([kb[m.trainIdx].pt for m in good])
    H, mask = cv2.findHomography(pa, pb, cv2.RANSAC, 3.0)
    if H is None:
        return None, 0
    inl = int(mask.sum())
    return (H if inl >= min_inliers else None), inl


def relative_displacement(kf: ImageKeyframe, img_cur: np.ndarray, R_cur: np.ndarray, agl_cur: float,
                          f_px: float, min_inliers: int = 25):
    """Displacement (dE, dN) of the current position from the keyframe position, in metres, with the inlier count.
    None if the match is not verified. Both images are rectified with their own attitude and scaled to a common GSD."""
    # the match is meaningful only well above the ground: at touchdown the scale of the current frame collapses
    if agl_cur < MIN_MATCH_AGL_M or kf.agl < MIN_MATCH_AGL_M:
        return None, 0
    cur_rect = rectify_to_nadir(img_cur, R_cur, f_px)
    # common ground resolution: the metres per pixel of the higher-altitude frame; the other is resized to match
    gsd = max(kf.agl, agl_cur) / f_px
    s_kf = (kf.agl / f_px) / gsd
    s_cur = (agl_cur / f_px) / gsd
    a = cv2.resize(kf.rect, None, fx=s_kf, fy=s_kf, interpolation=cv2.INTER_AREA)
    b = cv2.resize(cur_rect, None, fx=s_cur, fy=s_cur, interpolation=cv2.INTER_AREA)
    if min(a.shape[:2]) < 16 or min(b.shape[:2]) < 16:
        return None, 0
    H, inl = _sift_homography(a, b, min_inliers)
    if H is None:
        return None, inl
    # the centre of the keyframe image maps into the current image: its displacement is the relative position
    ca = np.array([a.shape[1] / 2.0, a.shape[0] / 2.0, 1.0])
    cb = H @ ca
    cb = cb[:2] / cb[2]
    # cb is in the CURRENT image's coordinates: compare it with the current image's centre
    cc = np.array([b.shape[1] / 2.0, b.shape[0] / 2.0])
    shift_px = cb - cc
    # image x is east and image y is south for the north-up nadir view (core.py convention)
    m_per_px = gsd
    dE = -shift_px[0] * m_per_px
    dN = shift_px[1] * m_per_px
    return (float(dE), float(dN)), inl


def make_keyframe(idx, t_s, e, n, agl, f_px, img, R_fc, sigma: float = 0.0) -> ImageKeyframe:
    return ImageKeyframe(idx, t_s, e, n, agl, f_px, R_fc, rectify_to_nadir(img, R_fc, f_px), sigma)


HALF_IMAGE_PX = 320.0       # half the image width of the 640 x 400 camera (px)


def footprint_half_extent_m(agl_m: float, f_px: float) -> float:
    """Half the ground extent of the frame along its width at nadir: agl * half_width_px / f_px."""
    return agl_m * HALF_IMAGE_PX / f_px


def select_memory_fix(kfs, est_e: float, est_n: float, agl_cur: float, f_px: float, try_match, can_try,
                      k_nearest: int = 3, min_inliers: int = 40):
    """A7 selection (services/flight_memory core, pure logic).

    kfs: keyframes with .e, .n, .agl. Candidates are keyframes whose ground footprints overlap the current frame:
    distance <= footprint(kf) + footprint(current). They are ranked by distance from the estimate. Keyframes that are
    rate-limited (can_try returns False) are SKIPPED, not allowed to stop the search. The first k_nearest that can be tried
    are matched with try_match(kf) -> (displacement or None, inliers). The verified match with the most inliers wins.

    Returns (kf, (dE, dN), inliers) or None.
    """
    cur_half = footprint_half_extent_m(agl_cur, f_px)
    cands = []
    for kf in kfs:
        d = math.hypot(kf.e - est_e, kf.n - est_n)
        reach = footprint_half_extent_m(kf.agl, f_px) + cur_half
        if d <= reach:
            cands.append((d, kf))
    cands.sort(key=lambda x: x[0])
    tried = 0
    best = None
    for _, kf in cands:
        if tried >= k_nearest:
            break
        if not can_try(kf):
            continue                      # rate-limited: skip it, keep searching
        tried += 1
        res, inl = try_match(kf)
        if res is not None and inl >= min_inliers and (best is None or inl > best[2]):
            best = (kf, res, inl)
    return best

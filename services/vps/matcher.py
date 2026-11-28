"""VPS matcher (v2): query frame against the map window around the prior, through a backend (SIFT on the VPS).
The query is scaled to the map resolution from the altitude and focal length (same geometry as the validated harness,
sim/v2/live.py). Returns (MatchResult, fix_e, fix_n) in the map frame, or None. The core verify() decides acceptance."""
from __future__ import annotations

import math

import cv2
import numpy as np

from services.vps.backends import SiftBackend, geometry_from_homography
from services.vps.core import MatchResult, VpsParams


WINDOW_CAP_M = 2000.0      # largest map window (m half-width); the map tiles bound it in practice


class SiftTileMatcher:
    def __init__(self, tiles, f_px: float, backend=None, params: VpsParams | None = None):
        self.tiles = tiles
        self.f_px = f_px
        self.backend = backend or SiftBackend()
        self.p = params or VpsParams()

    def window_half_m(self, prior_sigma_m: float, agl_m: float | None = None, image_width_px: int | None = None) -> float:
        """Half-width of the map window around the prior. The old term (3 sigma + 109 m, floor 60 m, cap 400 m) is kept, so the
        160 m reference is unchanged. At higher altitude the footprint is larger than that window, and no query can match
        (Session 3: zero acceptance at 3 km). So the window is at least the footprint half-width plus 6 sigma (Session 3's
        sizing, 28 Nov 2026), capped at WINDOW_CAP_M."""
        s = max(prior_sigma_m, 1.0)
        base = self.p.gate_sigma * s + 109.0
        if agl_m is not None and image_width_px is not None and agl_m > 0 and math.isfinite(agl_m):
            footprint_half = agl_m * (image_width_px / 2.0) / self.f_px
            base = max(base, footprint_half + 6.0 * s)
        return min(max(base, 60.0), WINDOW_CAP_M if base > 400.0 else 400.0)

    def __call__(self, image: np.ndarray, prior_e: float, prior_n: float, prior_sigma_m: float, agl_m: float):
        if agl_m <= 0 or not math.isfinite(agl_m):
            return None
        win, (x0, y0) = self.tiles.window(prior_e, prior_n,
                                          self.window_half_m(prior_sigma_m, agl_m, image.shape[1]))
        if win.size == 0:
            return None
        mpp = self.tiles.mpp
        scale = (agl_m / self.f_px) / mpp
        q = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        hom = self.backend.match(q, win)
        if hom is None:
            return None
        g = geometry_from_homography(hom.H, q.shape[1], mpp)
        pm = hom.H @ np.array([q.shape[1] / 2.0, q.shape[0] / 2.0, 1.0])
        pm = pm[:2] / pm[2]
        fe, fn = self.tiles.pixel_to_en(x0 + pm[0], y0 + pm[1])
        mr = MatchResult(inliers=int(hom.inliers), total=int(hom.total), scale=g["scale"],
                         rotation_deg=g["rotation_deg"], skew=g["skew"], shift_e_m=0.0, shift_n_m=0.0,
                         sigma_m=float(prior_sigma_m))
        return mr, fe, fn

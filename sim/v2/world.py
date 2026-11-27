"""Synthetic world and camera view (honest simulation layer, v2). SYNTHETIC: a textured raster, not a real
place. The camera view differs from the map (lighting gain/offset, 1.5 deg boresight, a constant AGL error
of 2 %), as the honest benchmark requires (docs/benchmark_suite.md §1). Labels: SYNTHETIC, HONEST SIMULATION.
"""
from __future__ import annotations

import math

import cv2
import numpy as np


class World:
    """North-up raster in local ENU. Pixel (x, y) -> E = E0 + x*r, N = N_top - y*r."""

    def __init__(self, size_px: int = 1600, r_m_per_px: float = 0.5, seed: int = 7,
                 E0: float = -400.0, N_top: float = 400.0):
        rng = np.random.default_rng(seed)
        base = rng.random((size_px // 8, size_px // 8)).astype(np.float32)
        tex = cv2.resize(base, (size_px, size_px), interpolation=cv2.INTER_CUBIC)
        blob = cv2.GaussianBlur((rng.random((size_px, size_px)) * 255).astype(np.uint8), (0, 0), 1.2)
        self.raster = np.clip(0.6 * tex * 255 + 0.4 * blob, 0, 255).astype(np.uint8)
        self.r = r_m_per_px
        self.E0 = E0
        self.N_top = N_top

    def px_of(self, e: float, n: float) -> tuple[float, float]:
        return (e - self.E0) / self.r, (self.N_top - n) / self.r

    def map_window(self, e: float, n: float, half_m: float) -> tuple[np.ndarray, tuple[float, float]]:
        """Crop of the map centred on (e, n), and the pixel of (e, n) inside the crop."""
        cx, cy = self.px_of(e, n)
        h = int(math.ceil(half_m / self.r))
        x0, y0 = int(cx) - h, int(cy) - h
        x0 = max(0, min(x0, self.raster.shape[1] - 2 * h))
        y0 = max(0, min(y0, self.raster.shape[0] - 2 * h))
        crop = self.raster[y0:y0 + 2 * h, x0:x0 + 2 * h]
        return crop, (cx - x0, cy - y0)


def render_view(world: World, e: float, n: float, agl_m: float, f_px: float, size=(240, 320),
                boresight_deg: float = 1.5, lighting_gain: float = 1.0, lighting_offset: float = 0.0) -> np.ndarray:
    """Nadir camera view at ground position (e, n), height agl_m, focal f_px. Ground pixel scale = agl/f_px.
    The boresight error shifts the image centre on the ground by agl*tan(boresight)."""
    h_img, w_img = size
    m_per_px_cam = agl_m / f_px
    shift_m = agl_m * math.tan(math.radians(boresight_deg))
    cx, cy = world.px_of(e + shift_m, n)
    scale = m_per_px_cam / world.r          # world pixels per camera pixel
    M = np.array([[scale, 0, cx - scale * (w_img / 2)],
                  [0, scale, cy - scale * (h_img / 2)]], dtype=np.float32)
    view = cv2.warpAffine(world.raster, M, (w_img, h_img), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)
    out = np.clip(view.astype(np.float32) * lighting_gain + lighting_offset, 0, 255).astype(np.uint8)
    return out


def route_points(waypoints: list[tuple[float, float]], speed_mps: float, dt_s: float):
    """Constant-speed polyline trajectory sampled every dt_s. Yields (t_s, e, n) and is deterministic."""
    t = 0.0
    pts = list(waypoints)
    seg = 0
    pos = pts[0]
    while seg < len(pts) - 1:
        tgt = pts[seg + 1]
        dx, dy = tgt[0] - pos[0], tgt[1] - pos[1]
        d = math.hypot(dx, dy)
        step = speed_mps * dt_s
        if d <= step:
            pos = tgt
            seg += 1
        else:
            pos = (pos[0] + dx / d * step, pos[1] + dy / d * step)
        t += dt_s
        yield t, pos[0], pos[1]

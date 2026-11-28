"""Synthetic world and camera view (honest simulation layer, v2). SYNTHETIC: a textured raster, not a real
place. The camera view differs from the map (lighting gain/offset, 1.5 deg boresight, a constant AGL error
of 2 %), as the honest benchmark requires (docs/benchmark_suite.md §1). Labels: SYNTHETIC, HONEST SIMULATION.
"""
from __future__ import annotations

import math

import cv2
import numpy as np


class World:
    """Synthetic ground. The camera renders from a FINE texture (fine_r m/px). The VPS map is the same ground
    downsampled to map_r m/px (D-007). Pixel (x, y) of the map -> E = E0 + x*map_r, N = N_top - y*map_r.
    Extent: E from E0 to E0 + width_m, N from N_top - height_m to N_top."""

    def __init__(self, width_m: float = 500.0, height_m: float = 400.0, fine_r: float = 0.05, map_r: float = 0.5,
                 seed: int = 7, E0: float = -100.0, N_top: float = 300.0):
        fw, fh = int(round(width_m / fine_r)), int(round(height_m / fine_r))
        # multi-scale ground: fine detail (about 0.1 m), medium structure (about 0.5 m) and coarse structure (about 3 m).
        # A map that is the same ground downsampled keeps the medium and coarse structure, so it has features.
        def blobs(sigma_px, seed_off):
            n = np.random.default_rng(seed + seed_off).standard_normal((fh, fw)).astype(np.float32)
            b = cv2.GaussianBlur(n, (0, 0), sigma_px)
            return b / (b.std() + 1e-6)
        comp = 0.35 * blobs(1.6, 1) + 0.45 * blobs(max(1.0, 0.5 / fine_r), 2) + 0.9 * blobs(max(1.0, 3.0 / fine_r), 3)
        fine = np.clip(128 + 40 * comp, 0, 255).astype(np.uint8)
        self.fine = fine
        mw, mh = int(round(width_m / map_r)), int(round(height_m / map_r))
        self.raster = cv2.resize(fine, (mw, mh), interpolation=cv2.INTER_AREA)   # the map: same ground, coarser
        self.r = map_r
        self.fine_r = fine_r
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


# SIMULATION sensor model (labelled; decided 28 Nov 2026): read noise and shot noise on every rendered frame. A live sensor
# always has noise, so consecutive frames are never bit-identical unless the camera is frozen. Values are stated targets for the
# simulation, not measured sensor data; calibrate on the Jetson camera.
CAMERA_NOISE_READ_SIGMA = 1.5     # grey levels, read noise (Gaussian)
CAMERA_NOISE_SHOT_K = 0.3         # grey levels per sqrt(grey level), shot noise (Gaussian approximation)


def add_sensor_noise(view, rng, read_sigma: float = CAMERA_NOISE_READ_SIGMA, shot_k: float = CAMERA_NOISE_SHOT_K):
    """Add the simulation sensor model to a uint8 view. rng: a numpy Generator (seeded, so runs are reproducible)."""
    x = view.astype(np.float32)
    shot = rng.normal(0.0, 1.0, x.shape).astype(np.float32) * shot_k * np.sqrt(np.maximum(x, 1.0))
    read = rng.normal(0.0, read_sigma, x.shape).astype(np.float32)
    return np.clip(np.rint(x + shot + read), 0, 255).astype(np.uint8)


def render_view(world: World, e: float, n: float, agl_m: float, f_px: float, size=(240, 320),
                boresight_deg: float = 1.5, lighting_gain: float = 1.0, lighting_offset: float = 0.0) -> np.ndarray:
    """Nadir camera view at ground position (e, n), height agl_m, focal f_px. Ground pixel scale = agl/f_px.
    The boresight error shifts the image centre on the ground by agl*tan(boresight)."""
    h_img, w_img = size
    m_per_px_cam = agl_m / f_px
    shift_m = agl_m * math.tan(math.radians(boresight_deg))
    # fine texture pixel of the (boresight-shifted) ground point
    cx = (e + shift_m - world.E0) / world.fine_r
    cy = (world.N_top - n) / world.fine_r
    scale = m_per_px_cam / world.fine_r     # fine-texture pixels per camera pixel
    M = np.array([[scale, 0, cx - scale * (w_img / 2)],
                  [0, scale, cy - scale * (h_img / 2)]], dtype=np.float32)
    # M maps camera (destination) pixels to fine-texture (source) pixels: WARP_INVERSE_MAP
    view = cv2.warpAffine(world.fine, M, (w_img, h_img),
                          flags=(cv2.INTER_AREA if scale > 1 else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP,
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

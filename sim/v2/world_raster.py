"""Raster world for the harness (Session 1, for Session 3's real-imagery runs). The same interface as sim/v2/world.World
(E0, N_top, fine, fine_r, raster, r, px_of, map_window), so render_view and the map window work unchanged.

  camera raster : the image the camera sees (fine_r m/px), e.g. the December Sentinel-2 scene at 10 m
  map raster    : the map the VPS matches (r m/px), e.g. the May Sentinel-2 scene at 10 m
Both share one north-up grid origin (E0, N_top): the pixel (x, y) is at E = E0 + x * px, N = N_top - y * px.

Labels: REAL IMAGERY (Copernicus Sentinel-2 L2A, two dates) for Session 3's AOI; the simulated viewpoint is the harness's.
A raster world at 10 m is coarser than a camera at low altitude: the view is then the source resolution, stated in every result.
"""
from __future__ import annotations

import json
import math

import numpy as np


class RasterWorld:
    def __init__(self, camera_npy: str, camera_grid: str, map_npy: str | None = None, map_grid: str | None = None,
                 takeoff_utm: tuple[float, float] | None = None):
        """takeoff_utm: the take-off point in the raster's projected coordinates. The flight frame is ENU about the take-off
        point, so this point becomes (0, 0). Default: the centre of the camera raster (inside the AOI)."""
        self.fine = np.load(camera_npy)
        g = json.load(open(camera_grid))
        self.fine_r = float(g["pixel_m"])
        x_min, y_max = float(g["x_min"]), float(g["y_max"])
        h_c, w_c = self.fine.shape
        if takeoff_utm is None:
            takeoff_utm = (x_min + w_c * self.fine_r / 2.0, y_max - h_c * self.fine_r / 2.0)
        self.takeoff_utm = takeoff_utm
        self.E0 = x_min - takeoff_utm[0]          # ENU of the raster's west edge
        self.N_top = y_max - takeoff_utm[1]       # ENU of the raster's north edge
        if map_npy is None:
            self.raster = self.fine
            self.r = self.fine_r
        else:
            self.raster = np.load(map_npy)
            mg = json.load(open(map_grid))
            if abs(float(mg["x_min"]) - x_min) > 1e-6 or abs(float(mg["y_max"]) - y_max) > 1e-6:
                raise ValueError("camera and map grids must share the same origin (x_min, y_max)")
            self.r = float(mg["pixel_m"])
        self.label = "REAL IMAGERY (Copernicus Sentinel-2 L2A, two dates): " + camera_grid

    def px_of(self, e: float, n: float) -> tuple[float, float]:
        return (e - self.E0) / self.r, (self.N_top - n) / self.r

    def map_window(self, e: float, n: float, half_m: float) -> tuple[np.ndarray, tuple[float, float]]:
        """Crop of the map centred on (e, n), and the pixel of (e, n) inside the crop (as World.map_window)."""
        cx, cy = self.px_of(e, n)
        h = int(math.ceil(half_m / self.r))
        x0, y0 = int(cx) - h, int(cy) - h
        x0 = max(0, min(x0, self.raster.shape[1] - 2 * h))
        y0 = max(0, min(y0, self.raster.shape[0] - 2 * h))
        crop = self.raster[y0:y0 + 2 * h, x0:x0 + 2 * h]
        return crop, (cx - x0, cy - y0)

    def inside(self, e: float, n: float, margin_m: float = 0.0) -> bool:
        h, w = self.raster.shape
        return (self.E0 + margin_m <= e <= self.E0 + w * self.r - margin_m
                and self.N_top - h * self.r + margin_m <= n <= self.N_top - margin_m)

"""Elevation of a Gazebo heightmap as the renderer reads it (simulator only).

A 16-bit heightmap pixel p maps to elevation zmin + p / 65535 * size_z, with the samples spanning the sdf size in x and y. The home
point is the centre of the world. The home ground used for SITL's home altitude and for the terrain pose is the rendered value,
not a DSM value: the two can differ (Session 3's hires world: DSM 199.65 m, rendered 198.20 m at home).
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def elevation_array(png_path: str, zmin_m: float, size_z_m: float) -> np.ndarray:
    px = np.asarray(Image.open(png_path)).astype(np.float64)
    return zmin_m + px / 65535.0 * size_z_m


def home_ground(png_path: str, zmin_m: float, size_z_m: float) -> float:
    """Rendered elevation at the world centre (sample n//2, n//2 of an n x n heightmap centred on home)."""
    el = elevation_array(png_path, zmin_m, size_z_m)
    n = el.shape[0]
    return float(el[n // 2, n // 2])

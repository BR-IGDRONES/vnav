"""Tile source for vps (v2). The map package is verified on open (signature, checksums, coverage) and then read as a
memory map: map.npy (uint8, north-up) with metadata bounds and m_per_px. Pixel (x, y) is at
E = e_min + x * m_per_px and N = n_max - y * m_per_px. Pure numpy; no sockets.
"""
from __future__ import annotations

import os

import numpy as np

from services.map.core import verify_package


class TileSource:
    def __init__(self, package_dir: str, key: bytes, route_en=None, margin_m: float = 500.0):
        self.meta = verify_package(package_dir, key, route_en, margin_m)   # raises PackageError on any failure
        b = self.meta["bounds"]
        self.e_min, self.e_max = float(b["e_min"]), float(b["e_max"])
        self.n_min, self.n_max = float(b["n_min"]), float(b["n_max"])
        self.mpp = float(self.meta["m_per_px"])
        self.map = np.load(os.path.join(package_dir, "map.npy"), mmap_mode="r")
        h, w = self.map.shape
        if abs(w * self.mpp - (self.e_max - self.e_min)) > self.mpp or abs(h * self.mpp - (self.n_max - self.n_min)) > self.mpp:
            raise ValueError("map.npy size does not match the bounds and m_per_px in the signed metadata")
        self.package_id = self.meta["signature"]

    def covers(self, e: float, n: float, margin_m: float = 0.0) -> bool:
        return (self.e_min + margin_m <= e <= self.e_max - margin_m
                and self.n_min + margin_m <= n <= self.n_max - margin_m)

    def window(self, e: float, n: float, half_m: float) -> tuple[np.ndarray, tuple[int, int]]:
        """Square window around (e, n), clipped to the map. Returns (pixels, (x0, y0) of its top-left pixel)."""
        h, w = self.map.shape
        cx = (e - self.e_min) / self.mpp
        cy = (self.n_max - n) / self.mpp
        half = half_m / self.mpp
        x0 = int(max(0, round(cx - half)))
        x1 = int(min(w, round(cx + half)))
        y0 = int(max(0, round(cy - half)))
        y1 = int(min(h, round(cy + half)))
        return np.asarray(self.map[y0:y1, x0:x1]), (x0, y0)

    def pixel_to_en(self, x: float, y: float) -> tuple[float, float]:
        return self.e_min + x * self.mpp, self.n_max - y * self.mpp

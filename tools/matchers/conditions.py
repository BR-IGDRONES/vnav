"""Hard-case degradations for the honest-simulation matcher comparison (A3 part 2).

Each condition takes the clean (query, window) pair of one frame and returns a degraded pair. Frames are generated ONCE
per condition with a fixed RNG and then scored by every backend, so all backends see the same frames.
SYNTHETIC world, HONEST SIMULATION. The degradations are model choices, not measurements of real imagery.

Conditions (name: what changes, which side):
  clean                 : none (reference)
  seasonal_view         : 20 % of the query re-textured from an independent texture (view side)
  seasonal_map          : 20 % of the window re-textured from an independent texture, mean shift +15 (map side, "other date")
  lighting_gradient     : query multiplied by a left-to-right gradient 0.6 -> 1.3, gain 0.8, offset -15 (view side)
  cast_shadow           : six soft elliptical shadows x0.7 on the query (view side)
  haze                  : query blended 0.6 with a flat 200 level, contrast reduced (view side)
  motion_blur           : 9 px linear blur along a random direction (view side)
  rotation_0_180        : query rotated by a uniform angle in [0, 180) about its centre (before north-up correction)
  rotation_residual     : query rotated by +-(5..10) deg about its centre (after north-up correction)
  scale_error           : query scaled by 0.85 or 1.15 about its centre (+-15 %)
"""
from __future__ import annotations

import math

import cv2
import numpy as np

CONDITIONS = [
    "clean", "seasonal_view", "seasonal_map", "lighting_gradient", "cast_shadow", "haze",
    "motion_blur", "rotation_0_180", "rotation_residual", "scale_error",
]


def _blob_mask(shape, frac: float, rng: np.random.Generator) -> np.ndarray:
    """Smooth random mask covering about `frac` of the area (True inside)."""
    h, w = shape
    field = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), max(h, w) / 6.0)
    thr = np.quantile(field, 1.0 - frac)
    return field >= thr


def _rotate(img: np.ndarray, deg: float) -> np.ndarray:
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), deg, 1.0)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def _scale(img: np.ndarray, s: float) -> np.ndarray:
    h, w = img.shape[:2]
    M = np.array([[s, 0, (1 - s) * w / 2.0], [0, s, (1 - s) * h / 2.0]], np.float32)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def degrade(name: str, case: dict, rng: np.random.Generator, alt_query: np.ndarray, alt_window: np.ndarray) -> dict:
    """Return a copy of the case with the named condition applied.
    alt_query / alt_window: the same geometry rendered from an independent texture (used for seasonal changes)."""
    q = case["query"].astype(np.float32)
    w = case["window"].astype(np.float32)
    if name == "clean":
        pass
    elif name == "seasonal_view":
        m = _blob_mask(q.shape[:2], 0.20, rng)
        q = np.where(m, alt_query.astype(np.float32), q)
    elif name == "seasonal_map":
        m = _blob_mask(w.shape[:2], 0.20, rng)
        w = np.where(m, alt_window.astype(np.float32), w)
        w = np.clip(w + 15.0, 0, 255)
    elif name == "lighting_gradient":
        g = np.linspace(0.6, 1.3, q.shape[1], dtype=np.float32)[None, :]
        q = np.clip(q * g * 0.8 - 15.0, 0, 255)
    elif name == "cast_shadow":
        h, wd = q.shape
        mask = np.ones_like(q)
        for _ in range(6):
            cx, cy = rng.uniform(0.15, 0.85) * wd, rng.uniform(0.15, 0.85) * h
            ax, ay = rng.uniform(0.08, 0.2) * wd, rng.uniform(0.08, 0.2) * h
            ell = np.zeros_like(q)
            cv2.ellipse(ell, (int(cx), int(cy)), (int(ax), int(ay)), float(rng.uniform(0, 180)), 0, 360, 1.0, -1)
            mask = np.minimum(mask, 1.0 - 0.3 * cv2.GaussianBlur(ell, (0, 0), 3))
        q = q * mask
    elif name == "haze":
        q = 0.6 * q + 0.4 * 200.0
    elif name == "motion_blur":
        k = np.zeros((9, 9), np.float32)
        ang = math.radians(float(rng.uniform(0, 180)))
        for t in np.linspace(-4, 4, 33):
            x = int(round(4 + t * math.cos(ang)))
            y = int(round(4 + t * math.sin(ang)))
            k[y, x] = 1.0
        k /= k.sum()
        q = cv2.filter2D(q, -1, k)
    elif name == "rotation_0_180":
        q = _rotate(q, float(rng.uniform(0, 180)))
    elif name == "rotation_residual":
        sgn = 1.0 if rng.uniform() < 0.5 else -1.0
        q = _rotate(q, sgn * float(rng.uniform(5, 10)))
    elif name == "scale_error":
        q = _scale(q, 0.85 if rng.uniform() < 0.5 else 1.15)
    else:
        raise ValueError(name)
    out = dict(case)
    out["query"] = np.clip(q, 0, 255).astype(np.uint8)
    out["window"] = np.clip(w, 0, 255).astype(np.uint8)
    return out

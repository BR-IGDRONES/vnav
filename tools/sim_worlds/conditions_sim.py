"""Condition variants for the high-fidelity simulator. Each function takes the ideal grey image (uint8) and returns the
degraded image; each carries a label. Values are model choices (ASSUMED unless stated), not measurements.

  haze(img, level)            contrast reduced toward a flat grey, veil added (level 0..1)       ASSUMED model
  low_light(img, lux_frac)    gain and gamma reduction plus noise-ready darkening                 ASSUMED model
  season_swap(img, alt)       map or view texture replaced in a masked 20 % area from another
                              date (the real Dec and May scenes when given)                       REAL DATA (Sentinel-2)
  repeating_field(img, period_px, x0, x1)  a block repeated along x inside [x0, x1)              SYNTHETIC trap
"""
from __future__ import annotations
import cv2
import numpy as np

LABELS = {"haze": "ASSUMED model (contrast and veil)", "low_light": "ASSUMED model (gain, gamma)",
          "season_swap": "REAL DATA: Sentinel-2 two-date texture, simulated viewpoint",
          "repeating_field": "SYNTHETIC look-alike trap (labelled synthetic)"}

def haze(img, level=0.4, veil=200.0):
    x = img.astype(np.float32)
    x = (1 - level) * x + level * veil
    return np.clip(x, 0, 255).astype(np.uint8)

def low_light(img, lux_frac=0.1, gamma=2.2):
    x = img.astype(np.float32) / 255.0
    x = np.power(x, gamma) * max(lux_frac, 1e-3) * 4.0
    return np.clip(x * 255.0, 0, 255).astype(np.uint8)

def season_swap(img, alt, rng, frac=0.20):
    h, w = img.shape
    field = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), max(h, w) / 6.0)
    m = field >= np.quantile(field, 1.0 - frac)
    a = alt if alt.shape == img.shape else cv2.resize(alt, (w, h), interpolation=cv2.INTER_AREA)
    return np.where(m, a, img).astype(np.uint8)

def repeating_field(img, period_px: int, x0: int, x1: int):
    out = img.copy()
    x0 = max(0, x0); x1 = min(img.shape[1], x1)
    base = img[:, x0:x0 + period_px].copy()
    for c in range(x0, x1):
        out[:, c] = base[:, (c - x0) % period_px]
    return out

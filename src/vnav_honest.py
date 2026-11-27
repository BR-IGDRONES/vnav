"""
HONEST SIMULATION (N-1, N-2). SYNTHETIC. Not a real place, not a flight result.

The earlier runs used one synthetic raster for BOTH the camera view and the VPS map. That is the easy case.
This module makes the camera view differ from the map, and adds sensor errors:

  Map vs view (N-1), applied to the camera view only, never to the map:
    - lighting: smooth multiplicative gain (0.8-1.2) and an offset (+-15 grey levels) over the area;
    - season / colour: 20 % of the area is re-textured (new fine grain, mean shift +-20 grey levels);
    - geometry: 10 % of the buildings removed, 5 % new ones added;
    - shadows: six soft dark ellipses (x0.7);
  Sensor errors (applied in the runner):
    - boresight: fixed camera-to-body mounting error of 1.5 deg (roll) and -1.0 deg (pitch), used in the render
      only; the attitude the pipeline uses does not know it;
    - AGL: the measured height has a 2 % scale bias (plus the existing 0.15 m noise);
    - timestamp jitter: each VPS fix is stamped with an error of N(0, 30 ms) (its use in the filter is checked
      against the pose buffer at that stamp).

  Look-alike map (N-2): the map has a copy of a 320 m block, shifted 110 m east, written over the map. The camera
  view is unchanged, so the true place and the copy both match. Wrong fixes must be rejected by the gate and by
  the matcher checks; the benchmark counts them (must be 0).

All functions are deterministic for a given seed.
"""
import numpy as np
import cv2

HONEST_LABEL = "HONEST SIMULATION (synthetic map vs view differences, sensor errors)"
BORESIGHT_DEG = (1.5, -1.0, 0.0)     # roll, pitch, yaw (camera mounting error, render only)
AGL_SCALE_BIAS = 0.02                # measured AGL = truth * (1 + bias) + noise
VPS_STAMP_JITTER_S = 0.030           # 1-sigma timestamp error of each VPS fix
DECOY_SHIFT_M = 110.0                # look-alike copy shift (east)
DECOY_BLOCK_M = 320.0                # look-alike block size


def make_view_world(world, r_m_per_px, seed=11):
    """Return a camera-view raster that differs from `world` (the map). `world` is not modified."""
    rng = np.random.default_rng(seed)
    h, w = world.shape
    v = world.astype(np.float32).copy()
    # lighting: smooth gain and offset across the area
    small = rng.normal(0, 1, (8, 8)).astype(np.float32)
    field = cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
    field = (field - field.min()) / max(1e-6, float(field.max() - field.min()))
    gain = 0.8 + 0.4 * field
    offset = -15.0 + 30.0 * (1.0 - field)
    v = v * gain + offset
    # season / colour: re-texture 20 % of the area in blobs
    n_blobs = int(0.20 * h * w / (120 * 120))
    for _ in range(n_blobs):
        x, y = int(rng.integers(0, w - 120)), int(rng.integers(0, h - 120))
        bw, bh = int(rng.integers(60, 160)), int(rng.integers(60, 160))
        x1, y1 = min(w, x + bw), min(h, y + bh)
        shift = float(rng.uniform(-20, 20))
        grain = rng.normal(0, 7, (y1 - y, x1 - x)).astype(np.float32)
        v[y:y1, x:x1] = v[y:y1, x:x1] + shift + grain
    # geometry: remove ~10 % of bright buildings (set to local ground level), add ~5 % new ones
    bright = np.argwhere(v > 190)
    if len(bright):
        pick = rng.choice(len(bright), size=max(1, int(0.10 * len(bright))), replace=False)
        for py, px in bright[pick]:
            y0, x0 = max(0, py - 6), max(0, px - 6)
            v[y0:py + 6, x0:px + 6] = np.median(v[max(0, y0 - 20):y0 + 20, max(0, x0 - 20):x0 + 20])
    for _ in range(int(0.05 * 900)):
        x, y = int(rng.integers(0, w - 40)), int(rng.integers(0, h - 40))
        bw, bh = int(rng.integers(8, 36)), int(rng.integers(8, 36))
        v[y:y + bh, x:x + bw] = float(rng.integers(160, 235))
    # shadows: six soft dark ellipses
    mask = np.zeros((h, w), np.float32)
    for _ in range(6):
        cx, cy = int(rng.integers(0, w)), int(rng.integers(0, h))
        ax, ay = int(rng.integers(40, 120)), int(rng.integers(40, 120))
        cv2.ellipse(mask, (cx, cy), (ax, ay), float(rng.uniform(0, 180)), 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), 8)
    v = v * (1.0 - 0.3 * mask)
    return np.clip(v, 0, 255).astype(np.uint8)


def make_lookalike_map(world, E0, N_top, r, center_EN, seed=12):
    """Return a copy of the map with a look-alike block written 110 m east of the block at center_EN.
    The camera view is NOT changed by this (the view keeps the true block)."""
    h, w = world.shape
    out = world.copy()
    half = int(round(DECOY_BLOCK_M / r / 2))
    shift = int(round(DECOY_SHIFT_M / r))
    cx = int(round((center_EN[0] - E0) / r)); cy = int(round((N_top - center_EN[1]) / r))
    x0, y0 = cx - half, cy - half
    x1, y1 = cx + half, cy + half
    if x0 < 0 or y0 < 0 or x1 + shift > w or y1 > h:
        raise ValueError("look-alike block does not fit inside the map")
    block = world[y0:y1, x0:x1].copy()
    out[y0:y1, x0 + shift:x1 + shift] = block
    meta = {"block_centre_EN": [float(center_EN[0]), float(center_EN[1])],
            "copy_centre_EN": [float(center_EN[0] + DECOY_SHIFT_M), float(center_EN[1])],
            "block_m": DECOY_BLOCK_M, "shift_m": DECOY_SHIFT_M, "label": "LOOK-ALIKE map (synthetic)"}
    return out, meta

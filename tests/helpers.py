"""Shared test helpers: deterministic synthetic texture and warps (no camera, no installs)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import numpy as np, cv2

W, H = 960, 540


def texture(seed=3):
    """Deterministic textured image with strong corners (blurred noise + hard edges)."""
    rng = np.random.default_rng(seed)
    img = rng.normal(128, 40, (H, W)).astype(np.float32)
    img = cv2.GaussianBlur(img, (0, 0), 1.2)
    img = (img - img.min()) / (img.max() - img.min()) * 255
    for _ in range(300):                       # hard-edged rectangles give strong corners
        x, y = rng.integers(0, W - 40), rng.integers(0, H - 40)
        w, h = rng.integers(6, 30), rng.integers(6, 30)
        img[y:y + h, x:x + w] = rng.integers(0, 255)
    return np.clip(img, 0, 255).astype(np.uint8)


def shift(img, dx, dy):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)

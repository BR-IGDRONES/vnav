"""VPS matcher backends behind ONE interface (A3). Each backend returns a MatchResult-like dict of
correspondences and a homography; geometry and verification live in vps/core.py.

Implemented and tested on the VPS now:
  - SiftBackend (OpenCV SIFT + ratio test + RANSAC homography). CPU emergency fallback, Apache-2.0.
Written, NOT tested (no model file, no Jetson): OnnxBackend (ALIKED+LightGlue, XFeat+LighterGlue,
  LoFTR outdoor), TensorRTBackend (same ONNX built on the Jetson). They raise BackendUnavailable until a
  model file is provided; the service then falls back to SIFT and reports DEGRADED (reason NO_MATCH).
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass

import cv2
import numpy as np


class BackendUnavailable(RuntimeError):
    pass


@dataclass
class Homography:
    H: np.ndarray            # 3x3, maps query pixels to map pixels
    inliers: int
    total: int


class SiftBackend:
    name = "sift"

    def __init__(self, ratio: float = 0.75, ransac_px: float = 3.0):
        self.sift = cv2.SIFT_create()
        self.ratio = ratio
        self.ransac_px = ransac_px
        self.matcher = cv2.BFMatcher(cv2.NORM_L2)

    def match(self, query: np.ndarray, window: np.ndarray) -> Homography | None:
        kq, dq = self.sift.detectAndCompute(query, None)
        km, dm = self.sift.detectAndCompute(window, None)
        if dq is None or dm is None or len(kq) < 8 or len(km) < 8:
            return None
        knn = self.matcher.knnMatch(dq, dm, k=2)
        good = [m for m, n in (p for p in knn if len(p) == 2) if m.distance < self.ratio * n.distance]
        if len(good) < 8:
            return None
        src = np.float32([kq[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst = np.float32([km[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        H, mask = cv2.findHomography(src, dst, cv2.RANSAC, self.ransac_px)
        if H is None or mask is None:
            return None
        return Homography(H=H, inliers=int(mask.sum()), total=len(good))


class OnnxBackend:
    """ALIKED + LightGlue on ONNX Runtime (VPS CPU), implemented in services/vps/onnx_aliked.py (A3).
    Parity with the torch model is checked in tools/matchers/aliked_onnx/verify_onnx.py. Model files are not in git."""
    name = "onnx"

    def __init__(self, model_dir: str):
        from services.vps.onnx_aliked import AlikedLightGlueOnnx
        self.impl = AlikedLightGlueOnnx(model_dir)

    def match(self, query, window):
        return self.impl.match(query, window)


class TensorRTBackend:
    """ALIKED + LightGlue on TensorRT FP16 engines (Jetson). UNTESTED: implemented in services/vps/trt_aliked.py;
    raises BackendUnavailable on the VPS (no tensorrt / cuda-python there)."""
    name = "tensorrt"

    def __init__(self, engine_dir: str):
        from services.vps.trt_aliked import AlikedLightGlueTrt
        self.impl = AlikedLightGlueTrt(engine_dir)

    def match(self, query, window):
        return self.impl.match(query, window)


def pick_backend(preferred: list[str], model_dir: str | None = None):
    """Choose the first usable backend in order. Falls back to SIFT, always available on the VPS."""
    for name in preferred:
        try:
            if name == "sift":
                return SiftBackend()
            if name == "tensorrt" and model_dir:
                return TensorRTBackend(model_dir)
            if name == "onnx" and model_dir:
                return OnnxBackend(model_dir)
        except (BackendUnavailable, ImportError):
            continue
    return SiftBackend()


def geometry_from_homography(H: np.ndarray, footprint_px: float, map_m_per_px: float) -> dict:
    """Scale, rotation and skew of the query-to-map transform, from the homography's top-left 2x2 block."""
    A = H[:2, :2] / (H[2, 2] if abs(H[2, 2]) > 1e-12 else 1.0)
    sx = math.hypot(A[0, 0], A[1, 0])
    sy = math.hypot(A[0, 1], A[1, 1])
    scale = 0.5 * (sx + sy)
    rot = math.degrees(math.atan2(A[1, 0], A[0, 0]))
    skew = abs(sx - sy) / max(scale, 1e-9)
    return {"scale": scale, "rotation_deg": rot, "skew": skew}

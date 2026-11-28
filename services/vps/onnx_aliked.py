"""ALIKED + LightGlue matcher on ONNX Runtime (VPS CPU). Implements the VPS backend interface:
    match(query, window) -> Homography | None   (query pixels -> window pixels), same as services/vps/backends.SiftBackend.

Graphs (exported by tools/matchers/aliked_onnx/export_aliked.py, parity-checked by verify_onnx.py):
  aliked_dense_<H>x<W>.onnx          image -> feature map, score map (fixed size)
  aliked_desc_<H>x<W>_k<N>.onnx      feature map + normalised keypoints -> descriptors (fixed N)
  lightglue_aliked_k<N>.onnx         full-depth LightGlue on fixed N keypoints per image -> log assignment
Keypoint selection follows ALIKED's DKD in top-N mode: NMS (radius 2, two suppression passes as in the reference),
border removal, top-N, soft-argmax refinement over a 5x5 patch (temperature 0.1). Matches follow LightGlue's
filter_matches (mutual nearest neighbours, exp(score) > filter_threshold).

Inputs are resized to the fixed network sizes: the query to fit QUERY_HW (zero padded), the window to WINDOW_HW.
The returned homography is mapped back to the caller's pixel frames.
Licences: ALIKED BSD-3 (weights PARTIAL), LightGlue Apache-2.0 (weights VERIFIED per README); see docs/licences.md.
"""
from __future__ import annotations

import os

import cv2
import numpy as np

from services.vps.backends import BackendUnavailable, Homography

QUERY_HW = (256, 320)
WINDOW_HW = (512, 512)
NUM_KP = 1024
NMS_RADIUS = 2
TEMPERATURE = 0.1
FILTER_THRESHOLD = 0.1
MODEL_FILES = {
    "dense_q": f"aliked_dense_{QUERY_HW[0]}x{QUERY_HW[1]}.onnx",
    "desc_q": f"aliked_desc_{QUERY_HW[0]}x{QUERY_HW[1]}_k{NUM_KP}.onnx",
    "dense_w": f"aliked_dense_{WINDOW_HW[0]}x{WINDOW_HW[1]}.onnx",
    "desc_w": f"aliked_desc_{WINDOW_HW[0]}x{WINDOW_HW[1]}_k{NUM_KP}.onnx",
    "lightglue": f"lightglue_aliked_k{NUM_KP}.onnx",
}


def _maxpool(x: np.ndarray, r: int) -> np.ndarray:
    k = 2 * r + 1
    return cv2.dilate(x, np.ones((k, k), np.uint8))


def simple_nms(scores: np.ndarray, r: int) -> np.ndarray:
    """numpy version of ALIKED's simple_nms (two suppression passes)."""
    max_mask = scores == _maxpool(scores, r)
    for _ in range(2):
        supp_mask = _maxpool(max_mask.astype(np.float32), r) > 0
        supp_scores = np.where(supp_mask, 0.0, scores).astype(np.float32)
        new_max = supp_scores == _maxpool(supp_scores, r)
        max_mask = max_mask | (new_max & ~supp_mask)
    return np.where(max_mask, scores, 0.0).astype(np.float32)


def select_keypoints(score: np.ndarray, n: int = NUM_KP, r: int = NMS_RADIUS, temperature: float = TEMPERATURE):
    """Top-n keypoints from a score map (H x W). Returns (n x 2) pixel coordinates (x, y), sub-pixel."""
    score = score.astype(np.float32)
    h, w = score.shape
    nms = simple_nms(score, r)
    nms[:r, :] = 0
    nms[:, :r] = 0
    nms[-r:, :] = 0
    nms[:, -r:] = 0
    flat = nms.ravel()
    idx = np.argpartition(-flat, n - 1)[:n]
    idx = idx[np.argsort(-flat[idx], kind="stable")]
    ys, xs = idx // w, idx % w
    # soft-argmax over the (2r+1)^2 patch of the raw score map (zero padded, row-major taps)
    k = 2 * r + 1
    padded = np.pad(score, r, mode="constant")
    offs = np.arange(k, dtype=np.float32) - r
    gx, gy = np.meshgrid(offs, offs)               # gx varies along columns (x offsets)
    grid = np.stack([gx.ravel(), gy.ravel()], axis=1)   # k*k x 2, (x_off, y_off), row-major taps
    patches = np.stack([padded[y:y + k, x:x + k].ravel() for y, x in zip(ys, xs)])   # n x k*k
    mx = patches.max(axis=1, keepdims=True)
    e = np.exp((patches - mx) / temperature)
    res = (e @ grid) / e.sum(axis=1, keepdims=True)
    kpts = np.stack([xs, ys], axis=1).astype(np.float32) + res.astype(np.float32)
    return kpts


def filter_matches(scores: np.ndarray, th: float = FILTER_THRESHOLD):
    """LightGlue filter_matches on a log assignment (M+1 x N+1). Returns (idx0, idx1) of accepted matches."""
    s = scores[:-1, :-1]
    m0 = s.argmax(axis=1)
    m1 = s.argmax(axis=0)
    ar = np.arange(s.shape[0])
    mutual0 = ar == m1[m0]
    max0_exp = np.exp(s.max(axis=1))
    valid = mutual0 & (max0_exp > th)
    i0 = np.nonzero(valid)[0]
    return i0, m0[i0]


class AlikedLightGlueOnnx:
    name = "onnx-aliked-lightglue"

    def __init__(self, model_dir: str, ransac_px: float = 3.0, min_matches: int = 8):
        import onnxruntime as ort
        paths = {k: os.path.join(model_dir, v) for k, v in MODEL_FILES.items()}
        missing = [p for p in paths.values() if not os.path.isfile(p)]
        if missing:
            raise BackendUnavailable(f"ONNX models missing: {missing}")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("VNAV_ORT_THREADS", "3"))   # shared VPS: 3 threads (lane rule)
        opts.inter_op_num_threads = 1
        # ORT_ENABLE_ALL fails in MatMulBnFusion on the DCN graph (see tools/matchers/aliked_onnx/verify_onnx.py)
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        self.s = {k: ort.InferenceSession(p, opts, providers=["CPUExecutionProvider"]) for k, p in paths.items()}
        self.ransac_px = ransac_px
        self.min_matches = min_matches

    def _features(self, dense_key: str, desc_key: str, img: np.ndarray, size_hw):
        """img: float32 HxW in [0,1], already at the network size."""
        h, w = size_hw
        x = np.repeat(img[None, None].astype(np.float32), 3, axis=1)
        feat, score = self.s[dense_key].run(None, {"image": x})
        kpts = select_keypoints(score[0, 0])
        kn = (kpts / np.array([w - 1, h - 1], np.float32)) * 2.0 - 1.0
        desc, = self.s[desc_key].run(None, {"feature": feat, "keypoints_norm": kn[None].astype(np.float32)})
        return kpts, desc[0]

    def match(self, query: np.ndarray, window: np.ndarray) -> Homography | None:
        if query.ndim == 3:
            query = cv2.cvtColor(query, cv2.COLOR_BGR2GRAY)
        if window.ndim == 3:
            window = cv2.cvtColor(window, cv2.COLOR_BGR2GRAY)
        qh, qw = query.shape[:2]
        wh_, ww = window.shape[:2]
        if qh < 8 or qw < 8 or wh_ < 8 or ww < 8:
            return None
        # query: fit into QUERY_HW keeping aspect, zero pad at the bottom/right, top-left origin
        sq = min(QUERY_HW[0] / qh, QUERY_HW[1] / qw)
        qr = cv2.resize(query, (max(1, int(round(qw * sq))), max(1, int(round(qh * sq)))),
                        interpolation=cv2.INTER_AREA)
        qn = np.zeros(QUERY_HW, np.float32)
        qn[:qr.shape[0], :qr.shape[1]] = qr.astype(np.float32) / 255.0
        # window: resize to WINDOW_HW exactly
        sx, sy = WINDOW_HW[1] / ww, WINDOW_HW[0] / wh_
        wr = cv2.resize(window, (WINDOW_HW[1], WINDOW_HW[0]), interpolation=cv2.INTER_AREA)
        wn = wr.astype(np.float32) / 255.0

        kq, dq = self._features("dense_q", "desc_q", qn, QUERY_HW)
        kw, dw = self._features("dense_w", "desc_w", wn, WINDOW_HW)

        def norm(k, size_hw):
            h, w = size_hw
            size = np.array([w, h], np.float32)
            return (k - size / 2) / (size.max() / 2)
        scores, = self.s["lightglue"].run(None, {
            "kpts0": norm(kq, QUERY_HW)[None].astype(np.float32),
            "kpts1": norm(kw, WINDOW_HW)[None].astype(np.float32),
            "desc0": dq[None].astype(np.float32),
            "desc1": dw[None].astype(np.float32),
        })
        i0, i1 = filter_matches(scores[0], FILTER_THRESHOLD)
        total = int(len(i0))
        if total < self.min_matches:
            return None
        src = kq[i0].astype(np.float32).reshape(-1, 1, 2)
        dst = kw[i1].astype(np.float32).reshape(-1, 1, 2)
        Hn, mask = cv2.findHomography(src, dst, cv2.RANSAC, self.ransac_px)
        if Hn is None or mask is None:
            return None
        inl = int(mask.sum())
        # map back to the caller's frames: query px -> network px is Sq (scale sq); network window px -> window px
        # is Sw_inv. Hn maps network query px -> network window px, so H = Sw_inv @ Hn @ Sq (query px -> window px).
        Sq = np.diag([sq, sq, 1.0])
        Sw_inv = np.diag([1.0 / sx, 1.0 / sy, 1.0])
        H = Sw_inv @ Hn @ Sq
        return Homography(H=H, inliers=inl, total=total)

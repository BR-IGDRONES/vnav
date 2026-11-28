"""XFeat + LighterGlue matcher on ONNX Runtime (VPS CPU). Same backend interface as onnx_aliked.AlikedLightGlueOnnx:
    match(query, window) -> Homography | None   (query px -> window px).

Graphs (tools/matchers/xfeat_onnx/export_xfeat.py, Apache-2.0 code; WEIGHT LICENCE NOT STATED: open product decision,
docs/licences.md section 9):
  xfeat_dense_<H>x<W>.onnx          image (raw 0-255) -> feats (64), logits (65), reliability (1)
  lighterglue_xfeat_k<N>.onnx       full-depth LighterGlue on N keypoints per image

Numpy mirror of XFeat.detectAndCompute (modules/xfeat.py), with two stated differences:
  1. Descriptor sampling uses cv2 bicubic remap on the 1/8-resolution feature map (XFeat uses torch bicubic sampling
     through InterpolateSparse2d); the sub-pixel difference is small but it is not verified bit-for-bit here.
  2. Fixed N keypoints for LighterGlue: the top N by NMS score are taken even when fewer than N exceed the 0.05
     detection threshold. XFeat would return fewer keypoints; this keeps the ONNX shapes fixed.
"""
from __future__ import annotations

import os

import cv2
import numpy as np

from services.vps.backends import BackendUnavailable, Homography
from services.vps.onnx_aliked import QUERY_HW, WINDOW_HW, filter_matches

NUM_KP = 1024
DET_THRESHOLD = 0.05
MODEL_FILES = {
    "dense_q": f"xfeat_dense_{QUERY_HW[0]}x{QUERY_HW[1]}.onnx",
    "dense_w": f"xfeat_dense_{WINDOW_HW[0]}x{WINDOW_HW[1]}.onnx",
    "lightglue": f"lighterglue_xfeat_k{NUM_KP}.onnx",
}


def _maxpool5(x: np.ndarray) -> np.ndarray:
    return cv2.dilate(x, np.ones((5, 5), np.uint8))


def keypoints_and_descriptors(sess_dense, img: np.ndarray, size_hw):
    """img: float32 HxW raw 0-255, already at the network size. Returns (kpts N x 2 px, desc N x 64)."""
    H, W = size_hw
    x = img[None, None].astype(np.float32)
    feats, logits, rel = sess_dense.run(None, {"image": x})
    feats = feats[0]                                   # 64 x h x w
    logits = logits[0]                                 # 65 x h x w
    rel = rel[0, 0]                                    # h x w
    h, w = rel.shape
    # softmax over the 65 bins, drop the dustbin, un-shuffle 8x8 cells to full resolution
    e = np.exp(logits - logits.max(axis=0, keepdims=True))
    prob = (e / e.sum(axis=0, keepdims=True))[:64]     # 64 x h x w
    cells = prob.transpose(1, 2, 0).reshape(h, w, 8, 8)
    heat = cells.transpose(0, 2, 1, 3).reshape(H, W)   # full-resolution heatmap
    local_max = _maxpool5(heat)
    cand = np.where(heat == local_max, heat, 0.0).astype(np.float32)
    # top N by candidate score (threshold applied as a preference, see module docstring)
    flat = cand.ravel()
    idx = np.argpartition(-flat, NUM_KP - 1)[:NUM_KP]
    idx = idx[np.argsort(-flat[idx], kind="stable")]
    xs = (idx % W).astype(np.float32)
    ys = (idx // W).astype(np.float32)
    # reliability weight at the keypoint (bilinear on the 1/8 map)
    sx = (xs * (w / W)).reshape(-1, 1).astype(np.float32)
    sy = (ys * (h / H)).reshape(-1, 1).astype(np.float32)
    rel_s = cv2.remap(rel.astype(np.float32), sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)[:, 0]
    kpts = np.stack([xs, ys], axis=1)
    # descriptors: bicubic sample of the feature map, L2 normalised
    feat_hwc = np.ascontiguousarray(feats.transpose(1, 2, 0))       # h x w x 64
    # cv2.remap takes at most 4 channels: sample in chunks of 4 (identical result)
    parts = [cv2.remap(np.ascontiguousarray(feat_hwc[:, :, c:c + 4]), sx, sy, cv2.INTER_CUBIC,
                       borderMode=cv2.BORDER_REFLECT).reshape(NUM_KP, -1) for c in range(0, 64, 4)]
    d = np.concatenate(parts, axis=1)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    return kpts.astype(np.float32), d.astype(np.float32), rel_s


class XfeatLighterGlueOnnx:
    name = "onnx-xfeat-lighterglue"

    def __init__(self, model_dir: str, ransac_px: float = 3.0, min_matches: int = 8):
        import onnxruntime as ort
        paths = {k: os.path.join(model_dir, v) for k, v in MODEL_FILES.items()}
        missing = [p for p in paths.values() if not os.path.isfile(p)]
        if missing:
            raise BackendUnavailable(f"ONNX models missing: {missing}")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("VNAV_ORT_THREADS", "3"))
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        self.s = {k: ort.InferenceSession(p, opts, providers=["CPUExecutionProvider"]) for k, p in paths.items()}
        self.ransac_px = ransac_px
        self.min_matches = min_matches

    def match(self, query: np.ndarray, window: np.ndarray):
        if query.ndim == 3:
            query = cv2.cvtColor(query, cv2.COLOR_BGR2GRAY)
        if window.ndim == 3:
            window = cv2.cvtColor(window, cv2.COLOR_BGR2GRAY)
        qh, qw = query.shape[:2]
        wh_, ww = window.shape[:2]
        if min(qh, qw, wh_, ww) < 8:
            return None
        sq = min(QUERY_HW[0] / qh, QUERY_HW[1] / qw)
        qr = cv2.resize(query, (max(1, int(round(qw * sq))), max(1, int(round(qh * sq)))),
                        interpolation=cv2.INTER_AREA)
        qn = np.zeros(QUERY_HW, np.float32)
        qn[:qr.shape[0], :qr.shape[1]] = qr.astype(np.float32)
        sx, sy = WINDOW_HW[1] / ww, WINDOW_HW[0] / wh_
        wn = cv2.resize(window, (WINDOW_HW[1], WINDOW_HW[0]), interpolation=cv2.INTER_AREA).astype(np.float32)

        kq, dq, _ = keypoints_and_descriptors(self.s["dense_q"], qn, QUERY_HW)
        kw, dw, _ = keypoints_and_descriptors(self.s["dense_w"], wn, WINDOW_HW)

        def norm(k, size_hw):
            h, w = size_hw
            size = np.array([w, h], np.float32)
            return (k - size / 2) / (size.max() / 2)
        scores, = self.s["lightglue"].run(None, {
            "kpts0": norm(kq, QUERY_HW)[None].astype(np.float32),
            "kpts1": norm(kw, WINDOW_HW)[None].astype(np.float32),
            "desc0": dq[None], "desc1": dw[None],
        })
        i0, i1 = filter_matches(scores[0], 0.1)
        total = int(len(i0))
        if total < self.min_matches:
            return None
        src = kq[i0].reshape(-1, 1, 2)
        dst = kw[i1].reshape(-1, 1, 2)
        Hn, mask = cv2.findHomography(src, dst, cv2.RANSAC, self.ransac_px)
        if Hn is None or mask is None:
            return None
        Sq = np.diag([sq, sq, 1.0])
        Sw_inv = np.diag([1.0 / sx, 1.0 / sy, 1.0])
        return Homography(H=Sw_inv @ Hn @ Sq, inliers=int(mask.sum()), total=total)

#!/usr/bin/env python3
"""Parity check: each exported ONNX graph under ONNX Runtime vs the torch module it came from.
Run in the EXPORT venv (it needs torch and lightglue). Prints max abs error per graph; fails above TOL."""
from __future__ import annotations

import os
import sys

import numpy as np
import onnxruntime as ort
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from export_aliked import DEFAULT_MODEL_DIR, DENSE_SIZES, NUM_KP, Dense, Desc, LGWrap, replace_dcn  # noqa: E402
from lightglue import ALIKED, LightGlue  # noqa: E402

TOL = 1e-3


def run(sess, feeds):
    return sess.run(None, feeds)


def main() -> int:
    torch.manual_seed(0)
    aliked = ALIKED(model_name="aliked-n16", max_num_keypoints=NUM_KP, detection_threshold=-1).eval()
    replace_dcn(aliked)
    lg = LightGlue(features="aliked").eval()
    lg.conf.depth_confidence = -1
    lg.conf.width_confidence = -1
    opts = ort.SessionOptions()
    # ORT_ENABLE_ALL fails in MatMulBnFusion on the 4-D contraction of the portable DCN; basic is used everywhere
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    ok = True
    report = {}
    for (h, w) in DENSE_SIZES:
        img = torch.rand(1, 3, h, w)
        with torch.no_grad():
            tf, ts = Dense(aliked).eval()(img)
        sess = ort.InferenceSession(os.path.join(DEFAULT_MODEL_DIR, f"aliked_dense_{h}x{w}.onnx"), opts,
                                    providers=["CPUExecutionProvider"])
        of, os_ = run(sess, {"image": img.numpy()})
        e = max(np.abs(of - tf.numpy()).max(), np.abs(os_ - ts.numpy()).max())
        report[f"dense_{h}x{w}"] = float(e)
        ok &= e < TOL

        feat = tf
        kn = torch.rand(1, NUM_KP, 2) * 2 - 1
        with torch.no_grad():
            td = Desc(aliked).eval()(feat, kn)
        sess = ort.InferenceSession(os.path.join(DEFAULT_MODEL_DIR, f"aliked_desc_{h}x{w}_k{NUM_KP}.onnx"), opts,
                                    providers=["CPUExecutionProvider"])
        od, = run(sess, {"feature": feat.numpy(), "keypoints_norm": kn.numpy()})
        e = np.abs(od - td.numpy()).max()
        report[f"desc_{h}x{w}"] = float(e)
        ok &= e < TOL

    k0 = torch.rand(1, NUM_KP, 2) * 2 - 1
    k1 = torch.rand(1, NUM_KP, 2) * 2 - 1
    d0 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 128), dim=-1)
    d1 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 128), dim=-1)
    with torch.no_grad():
        tl = LGWrap(lg).eval()(k0, k1, d0, d1)
    sess = ort.InferenceSession(os.path.join(DEFAULT_MODEL_DIR, f"lightglue_aliked_k{NUM_KP}.onnx"), opts,
                                providers=["CPUExecutionProvider"])
    ol, = run(sess, {"kpts0": k0.numpy(), "kpts1": k1.numpy(), "desc0": d0.numpy(), "desc1": d1.numpy()})
    e = np.abs(ol - tl.numpy()).max()
    report["lightglue"] = float(e)
    ok &= e < TOL

    for k, v in report.items():
        print(f"{k:24s} max_abs_err={v:.3e}  {'OK' if v < TOL else 'FAIL'}")
    print("PARITY", "PASS" if ok else "FAIL", f"(tolerance {TOL})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

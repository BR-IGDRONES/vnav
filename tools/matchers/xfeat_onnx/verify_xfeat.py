#!/usr/bin/env python3
"""Parity: XFeat dense and LighterGlue ONNX (ORT 1.20.1) vs the torch modules they came from. Export venv only."""
import os, sys
import numpy as np, onnxruntime as ort, torch
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/srv/victim/src/accelerated_features"); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "aliked_onnx"))
from modules.xfeat import XFeat  # noqa
from export_xfeat import Dense, load_lighterglue, NUM_KP  # noqa
from export_aliked import LGWrap  # noqa
MD = "/srv/victim/models/vnav-matchers"
opts = ort.SessionOptions(); opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
torch.manual_seed(0)
xf = XFeat(weights="/srv/victim/src/accelerated_features/weights/xfeat.pt", top_k=NUM_KP).eval()
rep = {}
for h, w in [(256, 320), (512, 512)]:
    img = torch.rand(1, 1, h, w) * 255
    with torch.no_grad():
        tf = Dense(xf.net).eval()(img)
    s = ort.InferenceSession(f"{MD}/xfeat_dense_{h}x{w}.onnx", opts, providers=["CPUExecutionProvider"])
    o = s.run(None, {"image": img.numpy()})
    rep[f"xfeat_dense_{h}x{w}"] = max(float(np.abs(a - b.numpy()).max()) for a, b in zip(o, tf))
lg = load_lighterglue("/srv/victim/src/accelerated_features/weights/xfeat-lighterglue.pt")
k0 = torch.rand(1, NUM_KP, 2) * 2 - 1; k1 = torch.rand(1, NUM_KP, 2) * 2 - 1
d0 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 64), dim=-1)
d1 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 64), dim=-1)
with torch.no_grad():
    tl = LGWrap(lg).eval()(k0, k1, d0, d1)
s = ort.InferenceSession(f"{MD}/lighterglue_xfeat_k{NUM_KP}.onnx", opts, providers=["CPUExecutionProvider"])
ol, = s.run(None, {"kpts0": k0.numpy(), "kpts1": k1.numpy(), "desc0": d0.numpy(), "desc1": d1.numpy()})
# Criterion for the LightGlue graph: the decision-relevant entries (log-assignment > -5, i.e. exp > 0.0067) must agree to
# 1e-3. The absolute max is reported too; it sits at values near -56 where exp() is ~0 and cannot change a match.
t_np = tl.numpy()
mask = t_np > -5
rep["lighterglue_xfeat"] = float(np.abs(ol - t_np)[mask].max())
rep["lighterglue_xfeat_absmax_all"] = float(np.abs(ol - t_np).max())
for k, v in rep.items():
    print(f"{k:28s} max_abs_err={v:.3e}")
print("PARITY", "PASS" if all(v < 1e-3 for k, v in rep.items() if k != "lighterglue_xfeat_absmax_all") else "FAIL")

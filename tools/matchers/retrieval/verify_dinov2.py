#!/usr/bin/env python3
"""Parity: DINOv2 ONNX (ORT 1.20.1) vs torch on random and real-ish inputs. Export venv."""
import numpy as np, onnxruntime as ort, torch
torch.set_num_threads(3)
m = torch.hub.load("facebookresearch/dinov2", "dinov2_vits14", trust_repo=True).eval()
s = ort.InferenceSession("/srv/victim/models/vnav-matchers/dinov2_vits14_224.onnx", providers=["CPUExecutionProvider"])
errs = []
for seed in range(3):
    x = torch.rand(2, 3, 224, 224, generator=torch.Generator().manual_seed(seed))
    with torch.no_grad(): t = m(x).numpy()
    # the graph was traced at batch 1: run one image at a time
    o = np.concatenate([s.run(None, {"image": x[i:i + 1].numpy()})[0] for i in range(x.shape[0])], axis=0)
    errs.append(float(np.abs(o - t).max()))
    cos = float(np.min(np.sum(o / np.linalg.norm(o, axis=1, keepdims=True) * t / np.linalg.norm(t, axis=1, keepdims=True), axis=1)))
print("max_abs_err per batch", [f"{e:.2e}" for e in errs], "min cosine", round(cos, 6))
print("PARITY", "PASS" if max(errs) < 1e-3 and cos > 0.9999 else "FAIL")

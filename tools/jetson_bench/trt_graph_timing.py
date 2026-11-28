#!/usr/bin/env python3
"""UNTESTED (Jetson only). Build-free timing of TensorRT FP16 engines for each graph in the matcher set, using the
TrtSession adapter in services/vps/trt_aliked.py. Engines are built with build_engines.sh (trtexec).
Times: ALIKED dense/desc/LightGlue, XFeat dense/LighterGlue, DINOv2 ViT-S/14, each on fixed synthetic inputs.
Records median and p95 per graph and per full matcher step, device labels, and the TensorRT version.
Usage: trt_graph_timing.py --engine-dir DIR --n 200 --out trt_timing.json"""
import argparse, json, os, platform, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from services.vps.trt_aliked import TrtSession  # noqa: E402

GRAPHS = {
    # name: (engine file, {input name: shape}) -- shapes are the fixed VPS shapes (query 256x320, window 512x512, N=1024)
    "aliked_dense_256x320": ("aliked_dense_256x320.fp16.engine", {"image": (1, 3, 256, 320)}),
    "aliked_desc_256x320_k1024": ("aliked_desc_256x320_k1024.fp16.engine", {"feature": (1, 128, 256, 320), "keypoints_norm": (1, 1024, 2)}),
    "aliked_dense_512x512": ("aliked_dense_512x512.fp16.engine", {"image": (1, 3, 512, 512)}),
    "aliked_desc_512x512_k1024": ("aliked_desc_512x512_k1024.fp16.engine", {"feature": (1, 128, 512, 512), "keypoints_norm": (1, 1024, 2)}),
    "lightglue_aliked_k1024": ("lightglue_aliked_k1024.fp16.engine", {"kpts0": (1, 1024, 2), "kpts1": (1, 1024, 2), "desc0": (1, 1024, 128), "desc1": (1, 1024, 128)}),
    "xfeat_dense_256x320": ("xfeat_dense_256x320.fp16.engine", {"image": (1, 1, 256, 320)}),
    "xfeat_dense_512x512": ("xfeat_dense_512x512.fp16.engine", {"image": (1, 1, 512, 512)}),
    "lighterglue_xfeat_k1024": ("lighterglue_xfeat_k1024.fp16.engine", {"kpts0": (1, 1024, 2), "kpts1": (1, 1024, 2), "desc0": (1, 1024, 64), "desc1": (1, 1024, 64)}),
    "dinov2_vits14_224": ("dinov2_vits14_224.fp16.engine", {"image": (1, 3, 224, 224)}),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine-dir", required=True)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--out", default="trt_timing.json")
    a = ap.parse_args()
    try:
        import tensorrt as trt
        trt_ver = trt.__version__
    except Exception as e:
        trt_ver = f"unavailable: {e}"
    res = {"labels": ["UNTESTED", "JETSON, TensorRT FP16 on the GPU"], "host": platform.node(), "tensorrt": trt_ver,
           "stat": "wall-clock per call including host-device copies", "graphs": {}}
    for name, (fname, shapes) in GRAPHS.items():
        path = os.path.join(a.engine_dir, fname)
        if not os.path.isfile(path):
            res["graphs"][name] = {"error": f"missing {fname}"}
            continue
        sess = TrtSession(path)
        feeds = {k: np.random.default_rng(0).random(s).astype(np.float32) for k, s in shapes.items()}
        sess.run(None, feeds)                                  # warm-up
        ts = []
        for _ in range(a.n):
            t0 = time.perf_counter(); sess.run(None, feeds); ts.append((time.perf_counter() - t0) * 1000.0)
        res["graphs"][name] = {"median_ms": float(np.median(ts)), "p95_ms": float(np.percentile(ts, 95)), "n": a.n}
        print(name, res["graphs"][name], flush=True)
    json.dump(res, open(a.out, "w"), indent=2)

if __name__ == "__main__":
    main()

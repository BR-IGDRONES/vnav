#!/usr/bin/env python3
"""UNTESTED until the Jetson. Times one matcher backend on fixed synthetic frames: median and p95 per match.
Run on the Jetson with the engine directory built by build_trt_engines.sh. Labels the result with the device, not the VPS."""
import argparse, json, os, platform, sys, time
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from services.vps.trt_aliked import AlikedLightGlueTrt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--engine-dir", required=True)
ap.add_argument("--n", type=int, default=50)
ap.add_argument("--out", default=None)
a = ap.parse_args()
rng = np.random.default_rng(0)
win = (rng.random((512, 512)) * 255).astype(np.uint8)
q = win[100:250, 120:250].copy()
m = AlikedLightGlueTrt(a.engine_dir)
m.match(q, win)
ts = []
for _ in range(a.n):
    t0 = time.perf_counter(); m.match(q, win); ts.append((time.perf_counter() - t0) * 1000.0)
res = {"labels": ["JETSON, TensorRT FP16 (pending run)" if os.path.exists("/etc/nv_tegra_release") else "NOT A JETSON"],
       "host": platform.node(), "n": a.n, "median_ms": float(np.median(ts)), "p95_ms": float(np.percentile(ts, 95))}
print(json.dumps(res, indent=2))
if a.out:
    open(a.out, "w").write(json.dumps(res, indent=2))

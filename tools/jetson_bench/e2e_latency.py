#!/usr/bin/env python3
"""UNTESTED (Jetson only). End-to-end latency of the VPS fix path on recorded frames: capture timestamp -> matcher output.
Reads frames from a directory of PNGs (named <t_capture_monotonic>.png, recorded by camera_check or the capture service),
runs the TensorRT matcher (services/vps/trt_aliked.py) against a fixed map window, and writes median and p99 latency.
The fast-path budget (architecture doc section 15) is 100 ms typical, 150 ms p99 on the Jetson; this measures the VPS part only.
Usage: e2e_latency.py --engine-dir DIR --frames DIR --window map_window.png --out e2e.json"""
import argparse, glob, json, os, sys, time
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from services.vps.trt_aliked import AlikedLightGlueTrt  # noqa: E402

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine-dir", required=True); ap.add_argument("--frames", required=True)
    ap.add_argument("--window", required=True); ap.add_argument("--out", default="e2e.json")
    a = ap.parse_args()
    m = AlikedLightGlueTrt(a.engine_dir)
    win = cv2.imread(a.window, cv2.IMREAD_GRAYSCALE)
    lat = []
    for p in sorted(glob.glob(os.path.join(a.frames, "*.png"))):
        t_cap = float(os.path.splitext(os.path.basename(p))[0])
        q = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        m.match(q, win)
        lat.append((time.monotonic() - t_cap) * 1000.0)
    res = {"labels": ["UNTESTED", "JETSON, VPS fix path only"], "n": len(lat),
           "median_ms": float(np.median(lat)) if lat else None, "p99_ms": float(np.percentile(lat, 99)) if lat else None,
           "note": "capture timestamp is the file name; monotonic clock on the same host"}
    json.dump(res, open(a.out, "w"), indent=2); print(res)

if __name__ == "__main__":
    main()

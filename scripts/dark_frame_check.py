#!/usr/bin/env python3
"""
Dark-frame check for a raw Bayer (RG10, RGGB) capture from V4L2.

Input : one or more .raw files written by `v4l2-ctl --stream-to`
        (uint16 little-endian, 1920x1080, consecutive frames).
Output: per file, black level, temporal noise, hot and stuck pixels per
        colour plane. Pixels flagged in every input file are reported as
        persistent (sensor defects rather than gain-dependent noise).

Units: the container is 16-bit with 10-bit data in steps of 64, so
DN = container // 64 (10-bit digital number). All thresholds are in DN.

Method (per colour plane of the Bayer mosaic):
  * DN per pixel; temporal median and temporal std over frames;
  * reference = 5x5 spatial median of the temporal median (same colour);
  * threshold = max(5 * median temporal noise std, 3 DN), set per setting;
  * hot   = temporal median exceeds reference by >= threshold;
  * cold  = temporal median is below reference by >= threshold;
  * stuck = temporal std is exactly 0 AND the constant value differs from its
           reference by >= 1 DN (below one DN, quantisation alone makes many
           normal pixels constant, so constant alone is not a defect).

Usage:
  python3 -I scripts/dark_frame_check.py logs/.../dark_*.raw [--skip 5]
"""
import argparse
import json
import os

import cv2
import numpy as np

W, H = 1920, 1080
PLANES = {  # RGGB: (row offset, col offset)
    "R": (0, 0),
    "G1": (0, 1),
    "G2": (1, 0),
    "B": (1, 1),
}


def load_frames(path, skip):  # returns raw uint16 memmap view
    frame_bytes = W * H * 2
    size = os.path.getsize(path)
    n = size // frame_bytes
    if n * frame_bytes != size:
        raise SystemExit(f"{path}: size {size} is not a whole number of frames")
    mm = np.memmap(path, dtype="<u2", mode="r", shape=(n, H, W))
    if n <= skip:
        raise SystemExit(f"{path}: only {n} frames, need more than {skip}")
    return mm[skip:], n


def analyse(path, skip):
    frames, n_total = load_frames(path, skip)
    n = frames.shape[0]
    # temporal statistics on the full mosaic, float64
    acc = np.zeros((H, W), dtype=np.float64)
    acc2 = np.zeros((H, W), dtype=np.float64)
    tmed = np.empty((H, W), dtype=np.float32)
    stack = (np.asarray(frames) // 64).astype(np.float32)  # DN, n x H x W
    tmed[:] = np.median(stack, axis=0)
    for i in range(n):
        f = stack[i].astype(np.float64)
        acc += f
        acc2 += f * f
    mean = acc / n
    std = np.sqrt(np.maximum(acc2 / n - mean * mean, 0.0))
    del stack

    result = {
        "file": os.path.basename(path),
        "frames_total": int(n_total),
        "frames_used": int(n),
        "planes": {},
    }
    hot_sets = {}
    stuck_sets = {}
    for name, (r, c) in PLANES.items():
        t = tmed[r::2, c::2]
        s = std[r::2, c::2]
        ref = cv2.medianBlur(t.astype(np.float32), 5)
        diff = t - ref
        noise = float(np.median(s))
        thr = max(5.0 * noise, 3.0)
        hot_mask = diff >= thr
        cold_mask = diff <= -thr
        stuck_mask = (s == 0.0) & (np.abs(diff) >= 1.0)
        ys, xs = np.nonzero(hot_mask)
        hot_list = sorted(zip(ys, xs), key=lambda p: -diff[p])[:10]
        # coordinates in full-sensor pixel space
        hot_sets[name] = {(int(2 * y + r), int(2 * x + c)) for y, x in zip(ys, xs)}
        sy, sx = np.nonzero(stuck_mask)
        stuck_sets[name] = {(int(2 * y + r), int(2 * x + c)) for y, x in zip(sy, sx)}
        cy, cx = np.nonzero(cold_mask)
        result["planes"][name] = {
            "black_level_dn_median": round(float(np.median(t)), 2),
            "black_level_dn_p1_p99": [round(float(np.percentile(t, 1)), 1),
                                      round(float(np.percentile(t, 99)), 1)],
            "temporal_noise_sd_dn_median": round(noise, 3),
            "threshold_dn": round(float(thr), 2),
            "hot_pixels": int(hot_mask.sum()),
            "cold_pixels": int(cold_mask.sum()),
            "stuck_pixels": int(stuck_mask.sum()),
            "worst_hot_top10": [
                {"x": int(2 * x + c), "y": int(2 * y + r), "excess_dn": round(float(diff[y, x]), 1)}
                for y, x in hot_list
            ],
        }
    total_px = W * H
    result["total_hot"] = sum(p["hot_pixels"] for p in result["planes"].values())
    result["total_stuck"] = sum(p["stuck_pixels"] for p in result["planes"].values())
    result["total_cold"] = sum(p["cold_pixels"] for p in result["planes"].values())
    result["hot_fraction_ppm"] = round(1e6 * result["total_hot"] / total_px, 1)
    result["_hot_sets"] = hot_sets
    result["_stuck_sets"] = stuck_sets
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--skip", type=int, default=5, help="frames to skip while settings apply")
    ap.add_argument("--out", help="write JSON summary here")
    a = ap.parse_args()

    results = [analyse(f, a.skip) for f in a.files]

    # persistence across all inputs (same pixel flagged in every file)
    persist_hot = {}
    persist_stuck = {}
    for name in PLANES:
        s_hot = [r["_hot_sets"][name] for r in results]
        s_stk = [r["_stuck_sets"][name] for r in results]
        persist_hot[name] = len(set.intersection(*s_hot)) if s_hot else 0
        persist_stuck[name] = len(set.intersection(*s_stk)) if s_stk else 0
    for r in results:
        r.pop("_hot_sets")
        r.pop("_stuck_sets")

    summary = {
        "inputs": results,
        "persistent_hot_in_all_files": persist_hot,
        "persistent_stuck_in_all_files": persist_stuck,
    }
    for r in results:
        print(f"== {r['file']}: frames {r['frames_used']}/{r['frames_total']}, "
              f"hot {r['total_hot']} ({r['hot_fraction_ppm']} ppm), cold {r['total_cold']}, "
              f"stuck {r['total_stuck']}")
        for name, p in r["planes"].items():
            print(f"   {name:2s} black={p['black_level_dn_median']:6.2f} DN "
                  f"noise_sd={p['temporal_noise_sd_dn_median']:5.3f} DN "
                  f"thr={p['threshold_dn']:5.2f} "
                  f"hot={p['hot_pixels']:6d} cold={p['cold_pixels']:6d} stuck={p['stuck_pixels']:6d}")
    print("persistent across all files (hot):", persist_hot)
    print("persistent across all files (stuck):", persist_stuck)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(summary, fh, indent=2)
        print("wrote", a.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Decompose the error of accepted VPS fixes (offline, from a finished run's per-tick records).
Terms (east = boresight-shift direction; north = orthogonal):
  (a) boresight residual: AGL x tan(0.2 deg) along east (the harness's assumed residual)
  (b) Dec-May inter-scene registration offset: 3 m along east (measured ~0.3 px at 10 m GSD). Real-imagery runs only.
  (c) pixel-centre convention, systematic: half a pixel = GSD/2 along east (a constant, not random);
      and the random quantisation term: GSD/sqrt(12) std per axis.
  (d) remainder = measured mean east error - (a) - (b) - (c_sys); and the north mean (should be ~0).
Usage: decompose_fix_error.py RUN_DIR GSD_M REAL_IMAGERY(0|1)
"""
import json, math, os, statistics, sys

def decompose(path, gsd, real):
    rows = [json.loads(l) for l in open(os.path.join(path, "inputs_outputs.jsonl"))]
    acc = [r for r in rows if r["phase"] == "flight" and r["fix"] is not None]
    eE = [r["fix"][0] - r["truth_e"] for r in acc]
    eN = [r["fix"][1] - r["truth_n"] for r in acc]
    agl = statistics.mean(r["agl"] for r in acc)
    a = agl * math.tan(math.radians(0.2))
    b = 3.0 if real else 0.0
    c_sys = gsd / 2.0
    mE, mN = statistics.mean(eE), statistics.mean(eN)
    return {
        "run": os.path.basename(path), "gsd_m": gsd, "real_imagery": bool(real), "accepted_fixes": len(acc),
        "mean_agl_m": round(agl, 1),
        "measured_east_mean_m": round(mE, 2), "measured_east_std_m": round(statistics.pstdev(eE), 2),
        "measured_north_mean_m": round(mN, 2), "measured_north_std_m": round(statistics.pstdev(eN), 2),
        "median_error_norm_m": round(statistics.median(math.hypot(x, y) for x, y in zip(eE, eN)), 2),
        "a_boresight_0p2deg_m": round(a, 2),
        "b_registration_m": b,
        "c_halfpixel_centre_sys_m": round(c_sys, 2),
        "c_quantisation_std_per_axis_m": round(gsd / math.sqrt(12.0), 2),
        "d_remainder_east_m": round(abs(mE) - (a + b + c_sys), 2),
        "d_remainder_north_m": round(mN, 2),
    }

if __name__ == "__main__":
    out = [decompose(sys.argv[1], float(sys.argv[2]), int(sys.argv[3])),
           decompose(sys.argv[4], float(sys.argv[5]), int(sys.argv[6]))]
    print(json.dumps(out, indent=2))

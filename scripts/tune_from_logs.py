"""Offline tuning from a logged run (NOT used inside the filter). Two things are measured:
1) VIO systematic error: least-squares 2x2 map M from truth displacement to VIO displacement over ticks where both
   exist. Decompose M ~ s*R(h): scale s = sqrt(det M), heading h = atan2(M10 - M01, M00 + M11).
2) VPS fix error (accepted fixes, route phase): RMS per axis (1 sigma per axis) and the radial RMS.
Usage: python3 -I scripts/tune_from_logs.py <run folder>"""
import json, math, sys, os
import numpy as np
run = sys.argv[1]
T = [json.loads(l) for l in open(os.path.join(run, "ticks.jsonl"))]
rows = [r for r in T if "truth_dE" in r and "vio_dE" in r]
if len(rows) < 10:
    raise SystemExit("not enough model-VIO ticks with truth displacement (run with --vio model after 24 Nov runner change)")
A = np.array([[r["truth_dE"], r["truth_dN"]] for r in rows])
B = np.array([[r["vio_dE"], r["vio_dN"]] for r in rows])
moving = np.hypot(A[:, 0], A[:, 1]) > 0.02
M, *_ = np.linalg.lstsq(A[moving], B[moving], rcond=None)   # B = A M  (row form)
M = M.T                                                      # column form: B_i = M A_i
s = math.sqrt(max(np.linalg.det(M), 0))
h = math.atan2(M[1, 0] - M[0, 1], M[0, 0] + M[1, 1])
out = {"vio_model_fit": {"scale_minus_1_pct": round(100 * (s - 1), 3), "heading_deg": round(math.degrees(h), 3),
                         "moving_ticks": int(moving.sum())}}
V = [json.loads(l) for l in open(os.path.join(run, "vps.jsonl"))] if os.path.exists(os.path.join(run, "vps.jsonl")) else []
acc = [v for v in V if v["accepted"] and v["err_m"] is not None]
if acc:
    e = np.array([[v["E"] - v["truth_E"], v["N"] - v["truth_N"]] for v in acc])
    rms_axis = np.sqrt(np.mean(e ** 2, axis=0))
    out["vps_fix_error"] = {"accepted": len(acc), "rms_E_m": round(float(rms_axis[0]), 3), "rms_N_m": round(float(rms_axis[1]),
                            3), "sigma_per_axis_m": round(float(np.mean(rms_axis)), 3),
                            "median_radial_m": round(float(np.median([v["err_m"] for v in acc])), 3),
                            "p95_radial_m": round(float(np.percentile([v["err_m"] for v in acc], 95)), 3),
                            "max_radial_m": round(float(max(v["err_m"] for v in acc)), 3),
                            "reported_sigma_median_m": round(float(np.median([v["sigma_m"] for v in acc])), 3)}
print(json.dumps(out, indent=1))

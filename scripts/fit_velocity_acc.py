"""Offline fit of the velocity accuracy sent in GPS_INPUT (25 Nov 2026). Not used inside the filter.
Velocity from the VIO model displacement (vio_dE, vio_dN per tick), smoothed over 5 ticks as in the runner,
compared with the truth velocity (truth_dE, truth_dN per tick, same smoothing). Per-axis rms error = velocity accuracy.
Usage: python3 -I scripts/fit_velocity_acc.py <run folder>. Marked: replaced by measured real-VIO values later."""
import json, sys, os
import numpy as np
TICK = 0.1
run = sys.argv[1]
T = [json.loads(l) for l in open(os.path.join(run, "ticks.jsonl"))]
R = [r for r in T if "vio_dE" in r and "truth_dE" in r]
vio = np.array([[r["vio_dE"], r["vio_dN"]] for r in R]) / TICK
tru = np.array([[r["truth_dE"], r["truth_dN"]] for r in R]) / TICK
def smooth(x, n=5):
    out = np.full_like(x, np.nan)
    for i in range(n - 1, len(x)):
        out[i] = x[i - n + 1:i + 1].mean(axis=0)
    return out
e = (smooth(vio) - smooth(tru))[4:]
e = e[np.all(np.isfinite(e), axis=1)]
rms = np.sqrt(np.mean(e ** 2, axis=0))
print(json.dumps({"run": os.path.basename(run.rstrip("/")), "n": int(len(e)),
                  "velocity_rms_E_mps": round(float(rms[0]), 3), "velocity_rms_N_mps": round(float(rms[1]), 3),
                  "velocity_acc_mps_per_axis": round(float(np.mean(rms)), 3),
                  "note": "fitted from SIM logs (VIO error model vs truth); to be replaced by measured real-VIO values"}, indent=1))

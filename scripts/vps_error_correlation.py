"""Split the logged VPS fix error into a correlated (bias) part and an uncorrelated part (offline, 25 Nov 2026).
For consecutive accepted fixes, lag-1 correlation rho of the per-axis errors (E and N). The bias sd is sqrt(rho)*sigma
(error variance shared between neighbours); the uncorrelated sd is sigma*sqrt(1-rho). Offline only; not used by the filter
except through the floor chosen from these numbers. Usage: python3 -I scripts/vps_error_correlation.py <run folder> [...]"""
import json, sys, os
import numpy as np
for run in sys.argv[1:]:
    p = os.path.join(run, "vps.jsonl")
    V = [json.loads(l) for l in open(p)] if os.path.exists(p) else []
    A = [v for v in V if v["accepted"] and v["E"] is not None]
    if len(A) < 20:
        print(run, "too few accepted fixes"); continue
    e = np.array([[v["E"] - v["truth_E"], v["N"] - v["truth_N"]] for v in A])
    sig = np.sqrt(np.mean(e ** 2, axis=0))
    out = {"run": os.path.basename(run.rstrip("/")), "n": len(A), "total_sd_per_axis": [round(float(x), 3) for x in sig]}
    for i, ax in enumerate("EN"):
        x = e[:-1, i]; y = e[1:, i]
        rho = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 else 0.0
        rho = max(0.0, min(1.0, rho))
        out[ax] = {"lag1_rho": round(rho, 3), "bias_sd": round(float(np.sqrt(rho) * sig[i]), 3),
                   "uncorrelated_sd": round(float(np.sqrt(1 - rho) * sig[i]), 3)}
    print(json.dumps(out))

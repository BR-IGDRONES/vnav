"""
End-to-end scenarios (SYNTHETIC world, SYNTHETIC renders, synthetic 6 mm profile, interim VIO and SIFT VPS).
Scenarios: nominal; VPS fixes removed 25 / 50 / 75 %; companion stream stopped at 40 s.
Nothing is sent to a flight controller. Outputs: logs/e2e/<scenario>/ and logs/e2e/summary.json.
Usage: python3 -I scripts/e2e_run.py [scenario ...]
"""
import sys, os, json, math
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np
import vnav_world as vw, vnav_pipeline as pl
from vnav_profile import synthetic_6mm_profile
PROF = synthetic_6mm_profile()
fpx = PROF["intrinsics"]["fx_px"]
K = np.array([[fpx, 0, 959.5], [0, fpx, 539.5], [0, 0, 1]])
R = 0.5; E0 = -750.0; N_TOP = 600.0
world, _ = vw.make_world(size_px=(3000, 2400), r_m_per_px=R, seed=4)            # SYNTHETIC
route = [(-300.0, -200.0), (300.0, -200.0)]
traj = vw.route_trajectory(route, 8.0, 250.0, dt=0.1)                          # 10 Hz frames
SCEN = {
    "nominal": dict(fix_drop_share=0.0, stream_stop_t=None),
    "fixes_drop_25": dict(fix_drop_share=0.25, stream_stop_t=None),
    "fixes_drop_50": dict(fix_drop_share=0.50, stream_stop_t=None),
    "fixes_drop_75": dict(fix_drop_share=0.75, stream_stop_t=None),
    "stream_stop_40s": dict(fix_drop_share=0.0, stream_stop_t=40.0),
}
names = sys.argv[1:] or list(SCEN)
root = os.path.expanduser("~/vnav/logs/e2e"); os.makedirs(root, exist_ok=True)
summ = {}
for nm in names:
    d = os.path.join(root, nm)
    pl.run_flight(traj, world, E0, N_TOP, R, K, PROF, R, d, seed=1, label=f"SYNTHETIC {nm}", **SCEN[nm])
    rows = [json.loads(l) for l in open(os.path.join(d, "frames.jsonl"))]
    err = np.array([r["err_m"] for r in rows])
    sig = np.array([r["pf_sigma_m"] for r in rows])
    inside2 = np.mean([math.hypot(r["pf_E"] - r["truth_E"], r["pf_N"] - r["truth_N"]) <= 2 * max(r["pf_sigma_m"], 1e-6) for r in rows])
    states = {s: round(float(np.mean([r["health"] == s for r in rows])), 3) for s in ("GOOD", "DEGRADED", "LOST", "UNRECOVERED", "COMPANION_DOWN")}
    s = json.load(open(os.path.join(d, "summary.json")))
    summ[nm] = {"frames": len(rows), "err_median_m": round(float(np.median(err)), 2), "err_p95_m": round(float(np.percentile(err, 95)), 2),
                "err_max_m": round(float(err.max()), 2), "err_final_m": round(float(err[-1]), 2),
                "sigma_final_m": round(float(sig[-1]), 2), "truth_within_2sigma_share": round(float(inside2), 3),
                "health_share": states, "vps_accepted": s["vps_accepted_total"], "vps_gated": s["vps_gated_total"],
                "max_jump_m_per_frame": s["max_published_jump_m_per_frame"]}
    print(nm, json.dumps(summ[nm]), flush=True)
with open(os.path.join(root, "summary.json"), "w") as fh:
    json.dump({"label": "SYNTHETIC end-to-end", "profile_id": PROF["profile_id"], "scenarios": summ}, fh, indent=1)
print("done")

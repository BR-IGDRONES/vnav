#!/usr/bin/env python3
"""Stage C metrics from one live.py run directory (inputs_outputs.jsonl + result.json).

Flight ticks only (phase == 'flight'). Metrics (finish_plan C4):
  error median, p95, max (estimate vs truth, horizontal, m); coverage (fraction of flight ticks with GPS_INPUT sent);
  VPS accepted fixes and their error (median, max); wrong fixes (accepted fix with error > 5 m, the threshold used in the
  matcher work; 10 map px = 5 m on the 0.5 m synthetic map, so this is the strict reading);
  protection-level violations (error > pl_m on a tick with GPS_INPUT sent; target 0); ladder transitions; EKF failsafe
  messages; landed/disarm; pass flag.
Labels: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VIO = the mode in the record. Code path is recorded from the run.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics

WRONG_M = 5.0


def summarise(run_dir: str) -> dict:
    res = json.load(open(os.path.join(run_dir, "result.json")))
    rows = [json.loads(l) for l in open(os.path.join(run_dir, "inputs_outputs.jsonl"))]
    fl = [r for r in rows if r.get("phase") == "flight"]
    errs = [math.hypot(r["east_m"] - r["truth_e"], r["north_m"] - r["truth_n"]) for r in fl]
    cov = sum(1 for r in fl if r.get("gps_input")) / max(1, len(fl))
    acc = [r for r in fl if r.get("fix") is not None]
    acc_err = [math.hypot(r["fix"][0] - r["truth_e"], r["fix"][1] - r["truth_n"]) for r in acc]
    pl_viol = sum(1 for r in fl if r.get("gps_input") and math.hypot(r["east_m"] - r["truth_e"], r["north_m"] - r["truth_n"]) > r["pl_m"])
    ladder = [r["ladder"] for r in fl]
    transitions = sum(1 for a, b in zip(ladder, ladder[1:]) if a != b)
    return {
        "run_dir": run_dir,
        "code_commit": res.get("code_commit"),
        "code_path": "reference harness sim/v2/live.py, unmodified, launched by tools/bench/run_live_b.py (lane 5840)",
        "mode": res.get("mode"), "vio_mode": res.get("vio_mode"), "seed": res.get("seed"),
        "boresight_deg_in_render": res.get("boresight_deg_in_render"), "boresight_mode": res.get("boresight_mode"),
        "passed": res.get("passed"), "disarm_sim_s": res.get("disarm_sim_s"),
        "flight_ticks": len(fl),
        "error_median_m": statistics.median(errs) if errs else None,
        "error_p95_m": sorted(errs)[int(0.95 * (len(errs) - 1))] if errs else None,
        "error_max_m": max(errs) if errs else None,
        "coverage_gps_input": cov,
        "vps_accepted_fixes": len(acc),
        "vps_attempts": res.get("vps_attempts"),
        "vps_accepted_error_median_m": statistics.median(acc_err) if acc_err else None,
        "vps_accepted_error_max_m": max(acc_err) if acc_err else None,
        "wrong_fixes_gt_5m": sum(1 for e in acc_err if e > WRONG_M),
        "protection_level_violations": pl_viol,
        "ladder_transitions": transitions,
        "ladder_levels_seen": sorted(set(ladder)),
        "ekf_failsafe_messages": res.get("ekf_failsafe_messages"),   # integer count written by live.py
        "gps_gap_ms_max": res.get("gps_gap_ms_max"),
        "labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION", "not a flight result"],
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = [summarise(d) for d in a.run_dirs]
    txt = json.dumps(out, indent=2)
    print(txt)
    if a.out:
        open(a.out, "w").write(txt)

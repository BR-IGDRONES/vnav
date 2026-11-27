#!/usr/bin/env python3
"""Deterministic replay of a recorded v2 run (SITL run inputs). Reads inputs_outputs.jsonl, rebuilds the
Input sequence (pre-arm and flight phases, in order) and runs the Pipeline. Two checks:

  1. replay vs replay: running the same recorded inputs twice gives bit-for-bit identical outputs
     (the determinism property, D-002).
  2. replay vs live: the live run's logged outputs compared to the replay. The live run wrote t_s rounded to
     milliseconds, so the replay can differ by the rounding; the maximum difference is reported, not hidden.

Labels: SITL-recorded inputs, SYNTHETIC world, HONEST SIMULATION.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.fusion.core import FusionParams  # noqa: E402
from sim.v2.pipeline import Input, Pipeline  # noqa: E402


def load_records(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def inputs_from(records):
    out = []
    for r in records:
        vio = tuple(r["vio"]) if r.get("vio") is not None else None
        fix = tuple(r["fix"]) if r.get("fix") is not None else None
        agl = r.get("agl_m", r.get("agl"))
        out.append(Input(t_s=float(r["t_s"]), vio=vio, fix=fix, agl_m=agl))
    return out


def run(inputs, seed=11, boresight_unc_deg=0.2):
    p = Pipeline(FusionParams(seed=seed, n_particles=500), init_en=(0.0, 0.0), t0=0.0,
                 boresight_unc_deg=boresight_unc_deg)
    res = []
    for x in inputs:
        o = p.tick(x)
        res.append({"t_s": o.t_s, "east_m": o.east_m, "north_m": o.north_m, "sigma_h_m": o.sigma_h_m,
                    "pl_m": o.protection_level_m, "ladder": o.ladder, "reason": o.reason,
                    "gps_input": o.gps_input is not None})
    return res


def compare_bitwise(a, b):
    diffs = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            diffs.append(i)
    return diffs


def replay_check(path):
    recs = load_records(path)
    ins = inputs_from(recs)
    # the boresight uncertainty must match the live run (calibrated 0.2 deg, D-015); read it from the run's result
    res_path = os.path.join(os.path.dirname(path), "result.json")
    bunc = 0.2
    if os.path.exists(res_path):
        with open(res_path, encoding="utf-8") as f:
            bunc = 0.2 if json.load(f).get("boresight_mode", "calibrated") == "calibrated" else 2.0
    r1 = run(ins, boresight_unc_deg=bunc)
    r2 = run(ins, boresight_unc_deg=bunc)
    bitwise_diffs = compare_bitwise(r1, r2)
    live_max = {"east_m": 0.0, "north_m": 0.0, "sigma_h_m": 0.0}
    ladder_mismatch = 0
    for live, rep in zip(recs, r1):
        if live.get("ladder") != rep["ladder"]:
            ladder_mismatch += 1
        for k in live_max:
            if k in live:
                live_max[k] = max(live_max[k], abs(float(live[k]) - float(rep[k])))
    return {"records": len(recs), "boresight_unc_deg": bunc, "replay_vs_replay_identical": not bitwise_diffs,
            "first_difference_index": (bitwise_diffs[0] if bitwise_diffs else None),
            "live_vs_replay_max_abs_diff": live_max, "ladder_mismatches_live_vs_replay": ladder_mismatch,
            "labels": ["SITL-recorded inputs", "SYNTHETIC world", "HONEST SIMULATION"]}


if __name__ == "__main__":
    print(json.dumps(replay_check(sys.argv[1]), indent=2))

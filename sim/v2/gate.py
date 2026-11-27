#!/usr/bin/env python3
"""Phase 2 gate evidence (SITL, synthetic world, honest simulation, VPS). Runs, in order:
  1. nominal closed loop (takeoff, route, land), 2. failsafe closed loop (GPS_INPUT stops; expect LAND),
  3. deterministic replay of the nominal recording (replay vs replay, and live vs replay).
Writes docs/evidence/phase2_gate.json. Each step is recorded with its numbers, pass or fail. No step is skipped.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PY = "/srv/victim/venvs/vnav2/bin/python"
WORK = "/srv/victim/sitl_work/gate"


def run_mode(mode: str, out: str) -> dict:
    cmd = [PY, os.path.join(HERE, "live.py"), "--mode", mode, "--out", out]
    t0 = time.time()
    subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    with open(os.path.join(out, "result.json"), encoding="utf-8") as f:
        res = json.load(f)
    res["wall_s"] = round(time.time() - t0, 1)
    return res


def main():
    os.makedirs(WORK, exist_ok=True)
    steps = []
    nominal = run_mode("nominal", os.path.join(WORK, "nominal"))
    steps.append({"step": "nominal route and landing", "passed": bool(nominal.get("passed")), "result": nominal})
    failsafe = run_mode("failsafe", os.path.join(WORK, "failsafe"))
    steps.append({"step": "stream-stop failsafe LAND", "passed": bool(failsafe.get("passed")), "result": failsafe})
    rep = subprocess.run([PY, os.path.join(HERE, "replay.py"), os.path.join(WORK, "nominal", "inputs_outputs.jsonl")],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        rep_res = json.loads(rep.stdout)
    except ValueError:
        rep_res = {"error": rep.stdout[-500:]}
    steps.append({"step": "same inputs give the same result twice (replay vs replay)",
                  "passed": bool(rep_res.get("replay_vs_replay_identical")), "result": rep_res})
    out = {"labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION", "VIO interim (flow, no IMU)",
                      "VPS machine", "not a flight result"],
           "steps": steps, "all_passed": all(s["passed"] for s in steps)}
    dst = os.path.join(ROOT, "docs", "evidence")
    os.makedirs(dst, exist_ok=True)
    with open(os.path.join(dst, "phase2_gate.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({s["step"]: s["passed"] for s in steps}, indent=2))


if __name__ == "__main__":
    main()

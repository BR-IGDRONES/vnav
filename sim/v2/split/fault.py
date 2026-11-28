"""Fault injector for the split runs (Session 1). Runs as its own named unit. Waits for a trigger in the flight recording (the
aircraft at cruise), then stops one service unit by name, waits, and restarts it EXACTLY as it was started (from the unit
record written by the launcher, units.json). Writes every action with its time to faults.json. SITL only.

  python -m sim.v2.split.fault --tag s1x --out <run dir> --unit vps --kill-after 20 --down 30
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import time

from sim.v2.split import launch


def cruise_reached(out: str) -> bool:
    for path in glob.glob(os.path.join(out, "flights", "*", "part0000.jsonl")):
        with open(path) as f:
            for line in f:
                if '"FcState"' in line:
                    m = json.loads(line)
                    if (m.get("agl_m") or 0) >= 100.0:
                        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--unit", required=True, help="service suffix, e.g. vps, flight_memory, recorder, fusion")
    ap.add_argument("--kill-after", type=float, default=20.0, help="seconds after cruise before the stop")
    ap.add_argument("--down", type=float, default=30.0, help="seconds the unit stays down")
    a = ap.parse_args()
    unit = f"vnav-{a.tag}-{a.unit}"
    log = {"unit": unit, "actions": []}

    def save():
        with open(os.path.join(a.out, "faults.json"), "w") as f:
            json.dump(log, f, indent=1)

    while not cruise_reached(a.out):
        time.sleep(1)
    time.sleep(a.kill_after)
    log["actions"].append({"action": "stop", "unit": unit, "t_wall": time.time()})
    subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, text=True)
    save()
    time.sleep(a.down)
    with open(os.path.join(a.out, launch.UNITS_FILE)) as f:
        rec = json.load(f)[unit]
    launch._RECORD["path"] = None                       # do not rewrite the record while restarting
    launch.systemd_run(unit, rec["cmd"], rec["env"], rec["cwd"])
    log["actions"].append({"action": "restart", "unit": unit, "t_wall": time.time()})
    save()
    return 0


if __name__ == "__main__":
    sys.exit(main())

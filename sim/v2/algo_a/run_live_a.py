#!/usr/bin/env python3
"""Session 2 (algorithms A) lane runner. SITL ONLY (ArduCopter 4.7.3), never a real flight controller.

Runs the UNMODIFIED harness sim/v2/live.py on SITL instance 4 (TCP 5800), so this lane never touches the
default ports 5760-5799 used by other sessions. Only the SITL launch and the MAVLink URL are replaced here;
every other line of the harness runs as written.

Usage (one flight at a time, in a named unit):
  systemd-run --user --unit=vnav-a-<name> --collect -- python3 sim/v2/algo_a/run_live_a.py --mode nominal --out <dir> ...
"""
from __future__ import annotations

import functools
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from sim.v2 import live  # noqa: E402  (validated harness, not modified)

INSTANCE = 4                       # SITL -I4: TCP 5800 for the flight link (5760 + 10 * instance)
FLIGHT_URL = "tcp:127.0.0.1:5800"  # Session 2 port range is 5800-5839


def start_sitl_a(work):
    os.makedirs(work, exist_ok=True)
    cmd = [live.BIN, "-S", "--model", "+", "--speedup", "1",
           "--home", f"{live.HOME[0]},{live.HOME[1]},{live.HOME[2]},353",
           "--defaults", live.DEFAULTS, "-w", f"-I{INSTANCE}"]
    return subprocess.Popen(cmd, cwd=work, stdout=open(os.path.join(work, "sitl.log"), "w"),
                            stderr=subprocess.STDOUT)


_orig_connect = live.connect
live.start_sitl = start_sitl_a
live.connect = functools.partial(_orig_connect, url=FLIGHT_URL)

if __name__ == "__main__":
    live.main()

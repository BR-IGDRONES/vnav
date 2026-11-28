#!/usr/bin/env python3
"""Session 2 (algorithms A) lane runner. SITL ONLY (ArduCopter 4.7.3), never a real flight controller.

Runs the UNMODIFIED harness sim/v2/live.py on SITL instance 4 (TCP 5800), so this lane never touches the
default ports 5760-5799 used by other sessions. Only the SITL launch and the MAVLink connect are replaced here;
every other line of the harness runs as written.

Fail-closed ownership guard (checked before every connect attempt and before the SITL launch):
  * this process must run inside a systemd user unit named vnav-a-*.service;
  * whatever listens on the flight port must be a process of that SAME unit;
  * anything else on the port (another session, a stray process, no owner found) is a refusal, not a retry.

Usage (one flight at a time, in a named unit):
  systemd-run --user --unit=vnav-a-<name> --collect -- python3 sim/v2/algo_a/run_live_a.py --mode nominal --out <dir> ...
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from sim.v2 import live  # noqa: E402  (validated harness, not modified)

INSTANCE = 4                       # SITL -I4: TCP 5800 for the flight link (5760 + 10 * instance)
FLIGHT_PORT = 5800                 # Session 2 port range is 5800-5839
FLIGHT_URL = f"tcp:127.0.0.1:{FLIGHT_PORT}"
UNIT_RE = re.compile(r"(vnav-a-[A-Za-z0-9_.-]+)\.service")


class OwnershipError(RuntimeError):
    """Refusal: the port or the process is not this lane's. Never retried, never worked around."""


def _own_unit() -> str:
    """The vnav-a-* unit this process runs in, or refuse."""
    with open("/proc/self/cgroup") as f:
        for line in f:
            m = UNIT_RE.search(line)
            if m:
                return m.group(1)
    raise OwnershipError("not running inside a vnav-a-* systemd unit; refusing to touch the SITL port")


def _listeners(port: int) -> list[int]:
    out = subprocess.run(["ss", "-ltnpH", f"sport = :{port}"], capture_output=True, text=True,
                         timeout=10).stdout
    return [int(p) for p in re.findall(r"pid=(\d+)", out)]


def _unit_of_pid(pid: int) -> str | None:
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            for line in f:
                m = UNIT_RE.search(line)
                if m:
                    return m.group(1)
    except OSError:
        return None
    return None


def check_port_owned_by_this_unit(port: int = FLIGHT_PORT) -> None:
    """Fail closed. Nothing listening is allowed (the caller then waits for its own SITL). Anything listening
    must be exactly one process, in the same vnav-a-* unit as this process."""
    own = _own_unit()
    pids = _listeners(port)
    if not pids:
        return
    if len(pids) != 1:
        raise OwnershipError(f"port {port} has {len(pids)} listeners {pids}; refusing")
    unit = _unit_of_pid(pids[0])
    if unit is None:
        raise OwnershipError(f"port {port} listener pid {pids[0]} has no vnav-a unit; refusing")
    if unit != own:
        raise OwnershipError(f"port {port} belongs to unit {unit}, this is {own}; refusing")


def start_sitl_a(work):
    _own_unit()
    check_port_owned_by_this_unit(FLIGHT_PORT)          # must be free (or ours); never another session's
    os.makedirs(work, exist_ok=True)
    cmd = [live.BIN, "-S", "--model", "+", "--speedup", "1",
           "--home", f"{live.HOME[0]},{live.HOME[1]},{live.HOME[2]},353",
           "--defaults", live.DEFAULTS, "-w", f"-I{INSTANCE}"]
    return subprocess.Popen(cmd, cwd=work, stdout=open(os.path.join(work, "sitl.log"), "w"),
                            stderr=subprocess.STDOUT)


def connect_a(url: str = FLIGHT_URL, tries: int = 90):
    """Same retry loop as the harness connect, with the ownership check before every attempt."""
    from pymavlink import mavutil
    for _ in range(tries):
        check_port_owned_by_this_unit(FLIGHT_PORT)      # raises (no retry) on a foreign listener
        try:
            m = mavutil.mavlink_connection(url, source_system=255, source_component=191)
            m.wait_heartbeat(timeout=3)
            return m
        except OwnershipError:
            raise
        except Exception:  # noqa: BLE001  (SITL not up yet)
            time.sleep(1)
    raise RuntimeError("no SITL heartbeat")


live.start_sitl = start_sitl_a
live.connect = connect_a

if __name__ == "__main__":
    live.main()

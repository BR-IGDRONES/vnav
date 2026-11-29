"""Lane guard for SITL runs (Session 1, INTEGRATION). A SITL run may connect only to its own lane: ports 5760-5799, and only
when the process listening on the port belongs to one of this session's systemd units (vnav-s1x-*). Measured incident: another
session's instance held port 5760 for a minute and received parameter writes and a SETUP_SIGNING with a different key
(docs/algo_a_results.md in that session). SITL only; never a flight controller."""
from __future__ import annotations

import os
import re
import subprocess

LANE_PORTS = range(5760, 5800)
OWN_UNIT_PREFIX = "vnav-s1x-"


def listener_pid(port: int) -> int | None:
    r = subprocess.run(["ss", "-H", "-ltnp", f"sport = :{port}"], capture_output=True, text=True)
    m = re.search(r"pid=(\d+)", r.stdout)
    return int(m.group(1)) if m else None


def owner_unit(pid: int) -> str | None:
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            for line in f:
                names = re.findall(r"([\w@.-]+\.service)", line)
                if names:
                    return names[-1]          # the deepest unit: the user manager (user@1001.service) comes first
    except OSError:
        return None
    return None


def unit_from_cgroup(text: str) -> str | None:
    """The owning unit from a /proc/<pid>/cgroup body (the deepest *.service component)."""
    names = [n for line in text.splitlines() for n in re.findall(r"([\w@.-]+\.service)", line)]
    return names[-1] if names else None


def assert_lane(port: int, prefix: str | None = None) -> None:
    """Raise unless `port` is in this session's lane and, if anything listens there, it is one of our units."""
    if port not in LANE_PORTS:
        raise PermissionError(f"lane guard: port {port} is outside 5760-5799")
    if prefix is None:   # this run's own units: vnav-<run tag>- (the launcher sets VNAV_RUN_ID); default: session 1 units
        tag = os.environ.get("VNAV_RUN_ID")
        prefix = f"vnav-{tag}-" if tag else OWN_UNIT_PREFIX
    pid = listener_pid(port)
    if pid is None:
        return                                    # nothing listening yet (SITL not started): allowed
    unit = owner_unit(pid)
    if unit is None or not unit.startswith(prefix):
        raise PermissionError(f"lane guard: port {port} is held by {unit or 'an unknown process'} (pid {pid}), "
                              f"not by {prefix}*")


def guard_enabled() -> bool:
    return os.environ.get("VNAV_LANE_GUARD") == "1"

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
                m = re.search(r"([\w@.-]+\.service)", line)
                if m:
                    return m.group(1)
    except OSError:
        return None
    return None


def assert_lane(port: int, prefix: str = OWN_UNIT_PREFIX) -> None:
    """Raise unless `port` is in this session's lane and, if anything listens there, it is one of our units."""
    if port not in LANE_PORTS:
        raise PermissionError(f"lane guard: port {port} is outside 5760-5799")
    pid = listener_pid(port)
    if pid is None:
        return                                    # nothing listening yet (SITL not started): allowed
    unit = owner_unit(pid)
    if unit is None or not unit.startswith(prefix):
        raise PermissionError(f"lane guard: port {port} is held by {unit or 'an unknown process'} (pid {pid}), "
                              f"not by {prefix}*")


def guard_enabled() -> bool:
    return os.environ.get("VNAV_LANE_GUARD") == "1"

"""Lane guard for Session 3 (algo-b) SITL work. Refuses any connection that is not clearly ours.

Rules (operator, 28 Nov 2026):
  1. the port must be in 5840-5879 (Session 3's SITL ports);
  2. the process listening on that port must belong to one of this session's systemd user units, vnav-b-*
     (checked through the process's cgroup path, which systemd sets for transient units).
Nothing connects to a port the guard has not approved. Sessions 1 (5760-5799) and 2 (5800-5839) are refused.
"""
from __future__ import annotations

import os
import re
import subprocess

ALLOWED_PORTS = range(5840, 5880)
UNIT_RE = re.compile(r"vnav-b-[A-Za-z0-9_.-]+")


class LaneViolation(RuntimeError):
    pass


def port_from_url(url: str) -> int:
    m = re.fullmatch(r"tcp:(?:127\.0\.0\.1|localhost):(\d+)", url)
    if not m:
        raise LaneViolation(f"refusing non-local or unknown URL: {url}")
    return int(m.group(1))


def check_port(port: int) -> None:
    if port not in ALLOWED_PORTS:
        raise LaneViolation(f"port {port} is outside Session 3's lane 5840-5879")


def listening_pid(port: int) -> int | None:
    out = subprocess.run(["ss", "-ltnpH", f"sport = :{port}"], capture_output=True, text=True).stdout
    m = re.search(r"pid=(\d+)", out)
    return int(m.group(1)) if m else None


def owner_unit(pid: int) -> str | None:
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            text = f.read()
    except OSError:
        return None
    m = UNIT_RE.search(text)
    return m.group(0) if m else None


def approve(url: str) -> str:
    """Return the owning vnav-b unit for a URL, or raise LaneViolation. Call before every connect."""
    port = port_from_url(url)
    check_port(port)
    pid = listening_pid(port)
    if pid is None:
        raise LaneViolation(f"nothing listens on {port}; start SITL in a vnav-b-* unit first")
    unit = owner_unit(pid)
    if unit is None:
        raise LaneViolation(f"process {pid} on port {port} is not in a vnav-b-* unit; refusing")
    return unit

"""Lane guard for SITL runs (Session 1, INTEGRATION). A SITL run may connect only to its own lane: ports 5760-5799, and only
when the process listening on the port belongs to one of this session's systemd units (vnav-s1x-*). Measured incident: another
session's instance held port 5760 for a minute and received parameter writes and a SETUP_SIGNING with a different key
(docs/algo_a_results.md in that session). SITL only; never a flight controller."""
from __future__ import annotations

import os
import re
import subprocess

LANE_PORTS = range(5760, 5800)        # S1 (integration), kept for the Session 1 callers
OWN_UNIT_PREFIX = "vnav-s1x-"

# Lanes (Session 1 integration, Session 2 algo-a, Session 3 algo-b). Each lane has a 40-port range; the ports a run uses are
# fixed offsets from the lane base, so S1 keeps exactly its current ports (5760 SITL serial 0, 5762 companion, 5763 ground,
# 5790 web, 5791 Gazebo JSON). Units of a run are vnav-<tag>-*; a tag for S2 starts with "a-", for S3 with "b-".
LANE_BASE = {"s1": 5760, "s2": 5800, "s3": 5840}
LANE_TAG_PREFIX = {"s1": "", "s2": "a-", "s3": "b-"}


def current_lane() -> str:
    """The lane of this process (VNAV_LANE, set by the launcher for every unit and subprocess); default S1."""
    lane = os.environ.get("VNAV_LANE", "s1")
    if lane not in LANE_BASE:
        raise ValueError(f"unknown lane {lane!r} (s1, s2, s3)")
    return lane


def lane_ports(lane: str) -> dict:
    """The ports of one lane: sim = SITL serial 0 (simulator clock), fc = serial 1 (companion), ground = serial 2 (director,
    signing probe), web = web view, json = Gazebo vehicle JSON link (fdm_port_in and SITL sim-port-out)."""
    b = LANE_BASE[lane]
    return {"sim": b, "fc": b + 2, "ground": b + 3, "web": b + 30, "json": b + 31}


def lane_range(lane: str) -> range:
    b = LANE_BASE[lane]
    return range(b, b + 40)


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
    lane = current_lane()
    if port not in lane_range(lane):
        lo = lane_range(lane)[0]
        raise PermissionError(f"lane guard: port {port} is outside the {lane} lane ({lo}-{lo + 39})")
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

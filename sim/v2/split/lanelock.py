"""Lane lock for every SITL launcher (Session 1, 28 Nov 2026). One lock file per lane, held for the whole run by the process that
starts SITL. A second launch on the same lane is refused at start, before any SITL or unit is started. The kernel releases the lock
when the holder exits or crashes, so a failed run cannot leave a stale lock. Lanes match the agreed port ranges:
integration 5760-5799 (Session 1), algo-a 5800-5839 (Session 2), algo-b 5840-5879 (Session 3).

Used by sim/v2/split/launch.py and sim/v2/live.py. SITL only; never a flight controller."""
from __future__ import annotations

import fcntl
import os
import time

LOCK_DIR = os.environ.get("VNAV_LOCK_DIR", "/srv/victim/locks")
LANES = {"integration": (5760, 5799), "algo-a": (5800, 5839), "algo-b": (5840, 5879)}
_HELD: list[int] = []


class LaneBusy(RuntimeError):
    """The lane is held by another run."""


def lane_of(port: int) -> str:
    for name, (lo, hi) in LANES.items():
        if lo <= port <= hi:
            return name
    raise ValueError(f"port {port} is outside every lane (5760-5879)")


def hold_lane(port: int, tag: str = "") -> str:
    """Take the lane's lock for this process. Raises LaneBusy if another run holds it. Returns the lane name."""
    lane = lane_of(port)
    os.makedirs(LOCK_DIR, exist_ok=True)
    path = os.path.join(LOCK_DIR, f"lane-{lane}.lock")
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        holder = os.read(fd, 4096).decode(errors="replace").strip()
        os.close(fd)
        raise LaneBusy(f"lane {lane} is held by another run ({holder or 'holder unknown'}); not starting") from None
    os.ftruncate(fd, 0)
    os.write(fd, f"pid={os.getpid()} tag={tag} port={port} since={time.strftime('%Y-%m-%dT%H:%M:%S')}\n".encode())
    os.fsync(fd)
    _HELD.append(fd)              # held until this process exits
    return lane

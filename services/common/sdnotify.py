"""systemd notify protocol without a dependency (sd_notify). Used for READY=1, WATCHDOG=1 and STATUS=.
Outside systemd (NOTIFY_SOCKET unset) every call is a no-op, so tests and the VPS runs still work."""
from __future__ import annotations

import os
import socket


def _send(msg: str) -> bool:
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return False
    if addr.startswith("@"):
        addr = "\0" + addr[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
        s.connect(addr)
        s.sendall(msg.encode("utf-8"))
    return True


def ready() -> bool:
    return _send("READY=1")


def watchdog() -> bool:
    return _send("WATCHDOG=1")


def status(text: str) -> bool:
    return _send("STATUS=" + text[:200])


def stopping() -> bool:
    return _send("STOPPING=1")


def watchdog_interval_s() -> float | None:
    """Half of WATCHDOG_USEC, the interval systemd expects a ping at; None when the watchdog is off."""
    usec = os.environ.get("WATCHDOG_USEC")
    if not usec:
        return None
    return int(usec) / 2e6

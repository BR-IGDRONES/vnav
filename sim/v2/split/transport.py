"""Transport for simulator-side processes: publishes to the flight bus, reads from one or more buses (the simulator bus
carries truth; the flight bus carries the flight messages a sim_* process needs, such as FcState)."""
from __future__ import annotations

import time

from services.common.bus import Publisher, Subscriber


class SplitTransport:
    def __init__(self, pub_dir: str, name: str, subs: list):
        """subs: list of (bus_dir, [publisher names]) to read from."""
        self.pub = Publisher(pub_dir, name)
        self.subs = [Subscriber(d, list(names)) for d, names in subs if names]

    def publish(self, msg_type: str, body: dict, health: str = "OK", reason: str = "NONE") -> int:
        return self.pub.send(msg_type, body, health=health, reason=reason)

    def receive(self, timeout_ms: int = 0):
        end = time.monotonic() + timeout_ms / 1000.0
        while True:
            for s in self.subs:
                m = s.recv(0)
                if m is not None:
                    return m
            if time.monotonic() >= end:
                return None
            time.sleep(0.001)

    def close(self) -> None:
        for s in self.subs:
            s.close()
        self.pub.close()

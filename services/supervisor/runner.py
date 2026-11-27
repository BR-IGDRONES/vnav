"""supervisor as a service process. Input: Heartbeat messages from every service. Tracks the time since each service
last reported (core Watchdog) and publishes SupervisorState with the list of silent services. It never stops a service
itself: systemd restarts failed units, and ArduPilot failsafes are not touched (SR-12)."""
from __future__ import annotations

import time

from services.common.health import Health
from services.common.runner import ServiceBody
from services.supervisor.core import Watchdog


class SupervisorBody(ServiceBody):
    name = "supervisor"

    def __init__(self, expected: list[str], timeout_s: float = 5.0):
        self.expected = list(expected)
        self.watchdog = Watchdog(timeout_s=timeout_s)
        self.bus = None
        self.silent: list[str] = []
        self.health_seen: dict[str, str] = {}

    def setup(self, bus):
        self.bus = bus

    def step(self, now_ns: int) -> None:
        now = time.monotonic()
        for _ in range(256 if self.bus is not None else 0):
            m = self.bus.receive(0)
            if m is None:
                break
            if m.get("type") == "Heartbeat" and m.get("service"):
                self.watchdog.beat(m["service"], now)
                self.health_seen[m["service"]] = m.get("health", "OK")
        silent = [s for s in self.expected if s not in self.watchdog.last] or self.watchdog.silent(now)
        self.silent = sorted(set(silent) & set(self.expected))
        if self.bus is not None:
            self.bus.publish("SupervisorState", {"silent": self.silent, "n_expected": len(self.expected)})

    def status(self):
        if self.silent:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"

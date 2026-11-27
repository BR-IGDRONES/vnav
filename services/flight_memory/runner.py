"""flight_memory as a service process (A7 groundwork). Input: FusedState on the bus. Adds a keyframe every spacing_m
metres (take-off point first). Output: KeyframeAdded messages. Its return path is available through return_path(), used
by the teach-and-repeat return; loop closures are only accepted with verification (wrong-fix guard)."""
from __future__ import annotations

from services.common.health import Health
from services.common.runner import ServiceBody
from services.flight_memory.core import FlightMemory


class FlightMemoryBody(ServiceBody):
    name = "flight_memory"

    def __init__(self, memory: FlightMemory | None = None):
        self.memory = memory or FlightMemory()
        self.bus = None
        self.fused_seen = 0

    def setup(self, bus):
        self.bus = bus

    def step(self, now_ns: int) -> None:
        for _ in range(64 if self.bus is not None else 0):
            m = self.bus.receive(0)
            if m is None:
                break
            if m.get("type") != "FusedState":
                continue
            self.fused_seen += 1
            kf = self.memory.maybe_add(now_ns / 1e9, float(m["east_m"]), float(m["north_m"]),
                                       gps=bool(m.get("gps", False)))
            if kf is not None and self.bus is not None:
                self.bus.publish("KeyframeAdded", {"idx": kf.idx, "e": kf.e, "n": kf.n})

    def status(self):
        if self.fused_seen == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"

"""capture as a service process. Input: SimCamera frame metadata on the bus (seq, t_ns, mean_grey), which is the
same interface the Jetson camera driver will publish. Output: CaptureVerdict (usable, health, reason). LOST when no
frame arrives within stale_s (checked against the runner clock)."""
from __future__ import annotations

import time

from services.capture.core import CaptureChecker, CaptureParams
from services.common.health import Health
from services.common.runner import ServiceBody


class CaptureBody(ServiceBody):
    name = "capture"

    def __init__(self, params: CaptureParams | None = None):
        self.checker = CaptureChecker(params or CaptureParams())
        self.bus = None
        self.last_verdict = None
        self.last_rx: float | None = None      # arrival time on this host (not the camera clock)

    def setup(self, bus):
        self.bus = bus

    def step(self, now_ns: int) -> None:
        for _ in range(64 if self.bus is not None else 0):
            m = self.bus.receive(0)
            if m is None:
                break
            if m.get("type") != "SimCamera":
                continue
            v = self.checker.check(int(m["seq"]), int(m["t_ns"]), m.get("mean_grey"), m.get("sharpness"))
            self.last_rx = time.monotonic()
            self.last_verdict = v
            if self.bus is not None:
                self.bus.publish("CaptureVerdict", {"seq": int(m["seq"]), "usable": v.usable, "reason": v.reason,
                                                    "gap": v.gap}, health=v.health, reason=v.reason)

    def status(self):
        if self.last_verdict is None or self.last_rx is None or time.monotonic() - self.last_rx > self.checker.p.stale_s:
            return Health.LOST, "NO_INPUT"
        return Health(self.last_verdict.health), self.last_verdict.reason

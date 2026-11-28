"""gcs_status as a service process (P9, OR-08). Input: Heartbeat messages. Output: STATUSTEXT strings (50 characters
max) and NAMED_VALUE_FLOAT values for the ground station, through a rate-limited sink. The sink is injected: on the VPS
it is the SITL link; on the Jetson it is the MAVLink link to the FC."""
from __future__ import annotations

import time

from services.common.health import Health
from services.common.service import Service, ALL_SERVICES, SIM
from services.gcs_status.core import RateLimiter, statustext


class GcsStatusBody(Service):
    name = "gcs_status"
    subscribes = ALL_SERVICES + [SIM]

    def __init__(self, sink, min_interval_s: float = 1.0):
        super().__init__()
        self.sink = sink                       # callable(text: str)
        self.limiter = RateLimiter(min_interval_s=min_interval_s)
        self.sent = 0
        self.suppressed = 0

    def setup(self):
        pass

    def step(self, now_ns: int) -> None:
        now = time.monotonic()
        for _ in range(256 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "BitState":
                if not m.get("go"):
                    first = (m.get("failed") or [{"reason": "BIT_FAIL"}])[0]
                    self.sink(statustext("bit", "NO-GO", first.get("reason", "BIT_FAIL")))
                    self.sent += 1
                continue
            if m.get("type") != "Heartbeat" or not m.get("service"):
                continue
            key = m["service"]
            if not self.limiter.allow(key, now):
                self.suppressed += 1
                continue
            self.sink(statustext(key, m.get("health", "OK"), m.get("reason", "NONE")))
            self.sent += 1

    def assess(self):
        return Health.OK, "NONE"

"""imu as a service process. Input: SimImu samples on the bus (t_ns, accel[3], gyro[3]), the same interface the
Jetson IMU driver will use. Output: ImuVerdict per sample as ImuState. LOST on clock jump, DEGRADED on rate, duplicate or
saturation; no sample for stale_s is LOST."""
from __future__ import annotations

import time

from services.common.health import Health
from services.common.runner import ServiceBody
from services.imu.core import ImuChecker, ImuParams


class ImuBody(ServiceBody):
    name = "imu"
    STALE_S = 0.5

    def __init__(self, params: ImuParams | None = None):
        self.checker = ImuChecker(params or ImuParams())
        self.bus = None
        self.last_rx = None
        self.last_verdict = None

    def setup(self, bus):
        self.bus = bus

    def step(self, now_ns: int) -> None:
        for _ in range(64 if self.bus is not None else 0):
            m = self.bus.receive(0)
            if m is None:
                break
            if m.get("type") != "SimImu":
                continue
            v = self.checker.check(int(m["t_ns"]), m["accel"], m["gyro"])
            self.last_rx = time.monotonic()
            self.last_verdict = v
            if self.bus is not None:
                self.bus.publish("ImuState", {"usable": v.usable, "reason": v.reason}, health=v.health,
                                 reason=v.reason)

    def status(self):
        if self.last_rx is None or time.monotonic() - self.last_rx > self.STALE_S:
            return Health.LOST, "NO_INPUT"
        return Health(self.last_verdict.health), self.last_verdict.reason

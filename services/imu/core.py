"""IMU core (v2): rate, timestamp and saturation checks on the inertial stream. Pure logic.

Edge cases handled: duplicate timestamps (seen in the v1 synthetic feed), backwards time (clock jump),
saturation at the sensor range (the IMU saturation edge case), rate below minimum, NaN/inf values.
Thresholds are TARGETS; sensor ranges come from the IMU datasheet, not from this file.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class ImuParams:
    nominal_hz: float = 200.0         # target; the OpenVINS test used 200 Hz, the real IMU is chosen in A5
    min_rate_ratio: float = 0.8
    accel_range_mps2: float = 156.9   # +-16 g; datasheet value to be set per IMU (target)
    gyro_range_radps: float = 34.9    # +-2000 dps (target)


@dataclass
class ImuVerdict:
    usable: bool
    health: str
    reason: str


class ImuChecker:
    def __init__(self, p: ImuParams):
        self.p = p
        self.last_t_ns: int | None = None
        self.n = 0
        self.dupes = 0
        self.saturated = 0
        self.bad_values = 0

    def check(self, t_ns: int, accel, gyro) -> ImuVerdict:
        self.n += 1
        if any(not math.isfinite(x) for x in list(accel) + list(gyro)):
            self.bad_values += 1
            return ImuVerdict(False, "DEGRADED", "NO_INPUT")
        if self.last_t_ns is not None:
            if t_ns < self.last_t_ns:
                return ImuVerdict(False, "LOST", "CLOCK_JUMP")
            if t_ns == self.last_t_ns:
                self.dupes += 1
                return ImuVerdict(False, "DEGRADED", "DUPLICATE")
            dt = (t_ns - self.last_t_ns) / 1e9
            if dt > 2.0 / (self.p.nominal_hz * self.p.min_rate_ratio):
                self.last_t_ns = t_ns
                return ImuVerdict(True, "DEGRADED", "RATE_LOW")
        self.last_t_ns = t_ns
        if max(abs(x) for x in accel) >= self.p.accel_range_mps2 or max(abs(x) for x in gyro) >= self.p.gyro_range_radps:
            self.saturated += 1
            return ImuVerdict(True, "DEGRADED", "SATURATED")
        return ImuVerdict(True, "OK", "NONE")

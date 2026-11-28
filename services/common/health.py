"""Health states and reason codes (v2). Every service reports one of these; every non-OK state carries a
reason code from REASONS so the ground station and the logs can show a fixed, named cause."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Health(str, Enum):
    OK = "OK"
    DEGRADED = "DEGRADED"   # running, output usable with reduced accuracy or inputs
    LOST = "LOST"           # no usable output
    OFF = "OFF"             # deliberately disabled (for example VPS outside its envelope)
    FAILED = "FAILED"       # internal fault; the supervisor decides what to do


REASONS = {
    "NONE": "no reason",
    "NO_INPUT": "required input not received",
    "STALE_INPUT": "input older than its timeout",
    "BAD_TIMESTAMP": "timestamp not monotonic or out of range",
    "DUPLICATE": "duplicate sequence or timestamp",
    "SEQ_GAP": "sequence gap (messages lost)",
    "SCHEMA": "message failed schema or version check",
    "CHECKSUM": "map package checksum or signature failed",
    "COVERAGE": "map does not cover the planned route with margin",
    "ENVELOPE": "outside the camera profile envelope",
    "FEATURES_LOW": "too few tracked features",
    "BLUR": "image too blurred for matching",
    "CAMERA_FROZEN": "camera repeats its content (frozen image); never zero motion (SR-41)",
    "PENDING": "take-off check not yet decided (median of the first five fixes, SR-37); fix not used; not a failure",
    "SATURATED": "sensor value at its saturation limit",
    "RATE_LOW": "sensor rate below its minimum",
    "NO_MATCH": "no accepted match",
    "WRONG_FIX_RISK": "protection level above alert limit",
    "DIVERGED": "estimator diverged or non-finite state",
    "COAST_TIME": "coast time limit reached",
    "COAST_DIST": "coast distance limit reached",
    "LINK_LOST": "MAVLink link lost",
    "DISK_LOW": "disk free space below floor",
    "TEMP_HIGH": "temperature above limit",
    "OVERLOAD": "CPU or latency budget exceeded",
    "CRASH_RECOVERED": "service restarted after a crash",
    "BIT_FAIL": "built-in test failed",
    "SPOOF": "GPS inconsistent with vision beyond protection level",
    "CLOCK_JUMP": "clock moved backwards or jumped",
    "PARAM_WRONG": "ArduPilot parameter read back differs from the required value",
    "CHANNEL_ZERO": "the companion link is on channel 0 (USB), which accepts bad signatures; use a telemetry port",
    "MAP_OFFSET": "the map georeference disagrees with the known take-off position or with GNSS: fixes refused",
    "KEY_MISMATCH": "the autopilot did not accept a command signed with the expected key",
    "UNEXPECTED_CLIENT": "a MAVLink client other than the companion is connected to the flight link",
    "GPS_DRIVER_WRONG": "the active GPS driver is not the MAVLink one (GPS_RAW_INT does not match what fc_bridge sends)",
    "SERVICE_DOWN": "a required service is not running or reports FAILED or LOST",
}


@dataclass(frozen=True)
class Status:
    service: str
    health: Health
    reason: str = "NONE"

    def __post_init__(self):
        if self.reason not in REASONS:
            raise ValueError(f"unknown reason code {self.reason!r}")
        if self.health is Health.OK and self.reason != "NONE":
            raise ValueError("an OK status carries no reason")

    def as_dict(self):
        return {"service": self.service, "health": self.health.value, "reason": self.reason,
                "reason_text": REASONS[self.reason]}

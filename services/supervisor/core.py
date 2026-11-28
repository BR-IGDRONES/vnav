"""Supervisor core (v2): pre-flight built-in test (P2, no-go on any failure), in-flight built-in test
feeding the health ladder (P3), watchdog tracking, load shedding (order: VPS rate, then recording,
never the fast path), and the Run-Time Assurance monitor (SR-12, ArduPilot failsafes untouched).
Pure logic. Thresholds are TARGETS.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BitCheck:
    name: str
    ok: bool
    reason: str = "NONE"
    detail: str = ""


@dataclass
class PreflightReport:
    checks: list = field(default_factory=list)

    @property
    def go(self) -> bool:
        return bool(self.checks) and all(c.ok for c in self.checks)

    @property
    def failures(self) -> list:
        return [c for c in self.checks if not c.ok]

    def add(self, name: str, ok: bool, reason: str = "NONE", detail: str = "") -> None:
        self.checks.append(BitCheck(name, ok, reason if not ok else "NONE", detail))


def preflight(inputs: dict, required: list[str]) -> PreflightReport:
    """Evaluate the pre-flight checklist. `inputs` maps check name -> dict with 'ok', optional 'reason'.
    A required check that is missing is a failure (NO_INPUT), never a silent pass."""
    rep = PreflightReport()
    for name in required:
        item = inputs.get(name)
        if item is None:
            rep.add(name, False, "NO_INPUT", "not provided")
        else:
            rep.add(name, bool(item.get("ok")), item.get("reason", "BIT_FAIL"), str(item.get("detail", "")))
    return rep


PREFLIGHT_CHECKS = [
    "camera_stream",
    "camera_frozen", "camera_timing", "camera_rate", "camera_usable", "imu_rate", "imu_timestamps",
    "calibration_valid", "map_present", "map_signed", "map_covers_route", "dem_present", "route_matchable",
    "disk_space", "temperature", "power_mode", "fc_time_sync", "mavlink_link",
    "fc_params_readback", "gps_driver_active", "signing_key", "companion_channel", "map_takeoff", "single_fc_client", "services_healthy",
]


@dataclass
class LoadState:
    cpu_pct: float
    temp_c: float
    fast_p99_ms: float
    disk_free_gb: float


def shed_plan(load: LoadState, *, cpu_max: float = 90.0, temp_max: float = 80.0, p99_max_ms: float = 150.0,
              disk_min_gb: float = 10.0) -> list[str]:
    """Ordered actions to take, most gentle first. The fast path is never in the list."""
    actions = []
    if load.cpu_pct > cpu_max or load.temp_c > temp_max or load.fast_p99_ms > p99_max_ms:
        actions.append("reduce_vps_rate")
    if load.cpu_pct > cpu_max + 5 or load.temp_c > temp_max + 5 or load.fast_p99_ms > 2 * p99_max_ms:
        actions.append("pause_recording_detail")
    if load.disk_free_gb < disk_min_gb:
        actions.append("stop_recording")
    return actions


class Watchdog:
    """Tracks the last heartbeat per service. A service silent for timeout_s is reported for restart."""

    def __init__(self, timeout_s: float = 5.0):
        self.timeout_s = timeout_s
        self.last: dict[str, float] = {}

    def beat(self, service: str, now: float) -> None:
        self.last[service] = now

    def silent(self, now: float) -> list[str]:
        return sorted(s for s, t in self.last.items() if now - t > self.timeout_s)


def rta_check(*, step_m: float, step_limit_m: float, hpl_m: float, alert_limit_m: float,
              fused_age_s: float, max_age_s: float) -> tuple[bool, str]:
    """Simple safety monitor: the complex pipeline's output is accepted only if it is fresh, its step is
    within the limit, and its protection level is within the alert limit. Otherwise the recovery function
    (ArduPilot dead reckoning / land) is used. ArduPilot's own failsafes are never touched here."""
    if fused_age_s > max_age_s:
        return False, "NO_INPUT"
    if step_m > step_limit_m:
        return False, "DIVERGED"
    if hpl_m > alert_limit_m:
        return False, "WRONG_FIX_RISK"
    return True, "NONE"

"""Ground-station status core (v2, P9, OR-08). Builds the messages sent to the GCS: STATUSTEXT (max 50
characters, MAVLink limit) with the health and reason, and NAMED_VALUE_FLOAT values for metrics. Pure.
"""
from __future__ import annotations

from services.common.health import REASONS

STATUSTEXT_MAX = 50


def statustext(service: str, health: str, reason: str) -> str:
    text = f"VNAV {service} {health}"
    if reason and reason != "NONE":
        text += f" {reason}"
    return text[:STATUSTEXT_MAX]


def reason_text(reason: str) -> str:
    return REASONS.get(reason, "unknown reason")


def named_values(metrics: dict) -> list[tuple[str, float]]:
    """Name (<= 10 characters, MAVLink limit) and value pairs from a metrics snapshot."""
    out = []
    for k, v in sorted(metrics.get("values", {}).items()):
        out.append((k[:10], float(v)))
    return out


class RateLimiter:
    """At most one message per name per min_interval_s. Keeps the telemetry link from saturating."""

    def __init__(self, min_interval_s: float = 1.0):
        self.min_interval = min_interval_s
        self.last: dict[str, float] = {}

    def allow(self, key: str, now: float) -> bool:
        t = self.last.get(key)
        if t is not None and now - t < self.min_interval:
            return False
        self.last[key] = now
        return True

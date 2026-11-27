"""Per-service metrics (production P9): counters, last value, latency samples and rates.
Kept in memory; the service publishes a snapshot on its heartbeat. Stdlib only."""
from __future__ import annotations

import collections
import math
import time


class Metrics:
    def __init__(self, window: int = 512):
        self.counters: dict[str, int] = collections.Counter()
        self.values: dict[str, float] = {}
        self._lat: dict[str, collections.deque] = {}
        self._window = window
        self._t0 = time.monotonic()

    def inc(self, name: str, n: int = 1) -> None:
        self.counters[name] += n

    def set(self, name: str, value: float) -> None:
        self.values[name] = float(value)

    def observe_latency_ms(self, name: str, ms: float) -> None:
        d = self._lat.setdefault(name, collections.deque(maxlen=self._window))
        d.append(float(ms))

    def latency_summary(self, name: str) -> dict:
        d = sorted(self._lat.get(name, []))
        if not d:
            return {"n": 0}
        def pct(p: float) -> float:
            return d[min(len(d) - 1, int(math.ceil(p / 100 * len(d))) - 1)] if p > 0 else d[0]
        return {"n": len(d), "median_ms": pct(50), "p99_ms": pct(99), "max_ms": d[-1]}

    def snapshot(self) -> dict:
        return {"uptime_s": round(time.monotonic() - self._t0, 3), "counters": dict(self.counters),
                "values": dict(self.values)}

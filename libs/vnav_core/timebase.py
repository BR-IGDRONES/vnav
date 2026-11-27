"""Time base (v2). One monotonic clock on the Jetson; a simulated clock for lockstep SITL and replay.

Rules (master guide 3.4, system design 5):
- Every measurement carries the time it was TAKEN (capture time), never the time it arrived.
- Only monotonic time orders events. Wall-clock time is logged, never used for ordering.
- The simulated clock advances only when the simulator says so, so runs are deterministic.
"""
from __future__ import annotations

import time
from typing import Protocol


class Clock(Protocol):
    def now_ns(self) -> int: ...


class MonotonicClock:
    """Real time on CLOCK_MONOTONIC (time.monotonic_ns). Used on the Jetson and in live VPS runs."""

    def now_ns(self) -> int:
        return time.monotonic_ns()


class SimClock:
    """Simulated monotonic clock. Starts at 0 and advances only through advance_to / advance_by.

    Going backwards is an error: time must never move back (it would hide a clock-jump bug)."""

    def __init__(self, start_ns: int = 0):
        self._t = int(start_ns)

    def now_ns(self) -> int:
        return self._t

    def advance_to(self, t_ns: int) -> None:
        t_ns = int(t_ns)
        if t_ns < self._t:
            raise ValueError(f"simulated time cannot go backwards: {t_ns} < {self._t}")
        self._t = t_ns

    def advance_by(self, dt_ns: int) -> None:
        if dt_ns < 0:
            raise ValueError("negative step")
        self._t += int(dt_ns)


def ns_from_seconds(s: float) -> int:
    return int(round(s * 1e9))


def seconds_from_ns(ns: int) -> float:
    return ns / 1e9

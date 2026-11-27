"""Flight memory core (v2, A7 groundwork). Keyframes every spacing_m metres plus the take-off point.
GPS-tagged keyframes are absolute fixes; non-GPS keyframes are loop-closure constraints only, and a closure
is accepted only through the same verification rule as a VPS fix (wrong-fix guard). Teach-and-repeat return
walks the keyframes back to the take-off point. Pure logic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Keyframe:
    idx: int
    e: float
    n: float
    gps: bool
    t_s: float


@dataclass
class FlightMemory:
    spacing_m: float = 35.0          # 20-50 m (target, v2 brief)
    frames: list = field(default_factory=list)
    closures_accepted: int = 0
    closures_rejected: int = 0

    def __post_init__(self):
        self.last = None

    def maybe_add(self, t_s: float, e: float, n: float, gps: bool = False) -> Keyframe | None:
        if not (math.isfinite(e) and math.isfinite(n)):
            return None
        if not self.frames:
            kf = Keyframe(0, e, n, gps, t_s)               # take-off point is always the first keyframe
            self.frames.append(kf)
            self.last = kf
            return kf
        if math.hypot(e - self.last.e, n - self.last.n) >= self.spacing_m:
            kf = Keyframe(len(self.frames), e, n, gps, t_s)
            self.frames.append(kf)
            self.last = kf
            return kf
        return None

    def close_loop(self, verified: bool, a: Keyframe, b: Keyframe) -> bool:
        """A loop closure between keyframes a and b is used only if verified (same rule as the VPS)."""
        if verified and a.idx != b.idx:
            self.closures_accepted += 1
            return True
        self.closures_rejected += 1
        return False

    def return_path(self) -> list[tuple[float, float]]:
        """Teach-and-repeat: keyframes in reverse order, ending at the take-off point."""
        return [(k.e, k.n) for k in reversed(self.frames)]

    def takeoff(self) -> tuple[float, float] | None:
        return (self.frames[0].e, self.frames[0].n) if self.frames else None

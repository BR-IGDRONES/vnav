"""Coast limits for the health state (Module G safety gap, 25 Nov 2026). Independent of the filter's sigma.

Coast = no accepted VPS fix AND no VIO motion (VIO counted only while it reports GOOD).
- Coast time: DEGRADED after COAST_DEG_S, LOST after COAST_LOST_S.
- Coast distance bound: the vehicle cannot move faster than MAX_SPEED_MPS, so the distance it could have covered
  since the last fix is bounded by MAX_SPEED_MPS * coast time. DEGRADED after COAST_DEG_M, LOST after COAST_LOST_M.
Limits used (stated): COAST_DEG_S 5 s, COAST_LOST_S 20 s, COAST_DEG_M 50 m, COAST_LOST_M 150 m, MAX_SPEED_MPS 10 m/s.
The worst state of the two rules is applied. They can only make the health state worse, never better.
"""
from dataclasses import dataclass

MAX_SPEED_MPS = 10.0
COAST_DEG_S = 5.0
COAST_LOST_S = 20.0
COAST_DEG_M = 50.0
COAST_LOST_M = 150.0
RANK = {"GOOD": 0, "DEGRADED": 1, "LOST": 2, "UNRECOVERED": 3, "COMPANION_DOWN": 4}


@dataclass
class CoastTracker:
    coast_s: float = 0.0

    def update(self, dt_s, fix_accepted, vio_good):
        """Call every tick with the tick length. Resets when a fix is accepted or VIO is good."""
        if fix_accepted or vio_good:
            self.coast_s = 0.0
        else:
            self.coast_s += float(dt_s)
        return self.coast_s

    def limit_state(self, state):
        """Worst of the incoming health state and the coast-limit state."""
        s = self.coast_s
        bound_m = MAX_SPEED_MPS * s
        if s >= COAST_LOST_S or bound_m >= COAST_LOST_M:
            limit = "LOST"; reason = "coast_time_or_distance_lost"
        elif s >= COAST_DEG_S or bound_m >= COAST_DEG_M:
            limit = "DEGRADED"; reason = "coast_time_or_distance_degraded"
        else:
            return state, None
        if RANK[limit] > RANK.get(state, 0):
            return limit, reason
        return state, None

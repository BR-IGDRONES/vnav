"""Truth position for the simulator (S-3 fix, 26 Nov 2026).

Problem: SIM_STATE samples arrive with timing jitter. The old runner reset the truth to each new sample at its
ARRIVAL time, so a late sample put the vehicle about v x jitter off (1.4 m at 14 m/s in 6 % of ticks).
Rendered camera frames and the truth-based metrics used that position.
Fix: propagate the truth with the SIM velocity to the current time, and move it only a fraction (alpha) of the
way toward each new sample. Jitter then moves the truth by alpha x error instead of the full error.
"""


class TruthBlend:
    def __init__(self, alpha=0.3):
        self.alpha = float(alpha)
        self.pos = None
        self.t = None
        self.vel = (0.0, 0.0, 0.0)

    def at(self, now):
        """Truth position (E, N, U) at time `now`, propagated from the last estimate with the SIM velocity."""
        if self.pos is None:
            return None
        dt = now - self.t
        return tuple(p + v * dt for p, v in zip(self.pos, self.vel))

    def sample(self, pos_enu, vel_enu, now):
        """A new SIM_STATE sample (position from the sample, velocity from the same message)."""
        if self.pos is None:
            self.pos, self.t, self.vel = tuple(pos_enu), now, tuple(vel_enu)
            return
        prior = self.at(now)
        self.pos = tuple(p + self.alpha * (s - p) for p, s in zip(prior, pos_enu))
        self.t = now
        self.vel = tuple(vel_enu)

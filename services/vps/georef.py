"""Map georeference defences (SR-11, found 28 Nov 2026: a whole-map shift of 30 m was accepted by the verification gate,
which compares a fix with the prior, and the prior moves with the map).

(a) Take-off check (implemented): the first accepted VPS fix, taken in the band while the vehicle is still at the take-off
    point (the climb is vertical), must agree with the known take-off position within TAKEOFF_LIMIT_M. Otherwise the map is
    refused for the flight: MAP_OFFSET, and every later fix is refused. The estimate then coasts, the protection level grows,
    and the integrity rule (SR-07) stops the GPS stream so the autopilot's own failsafe lands the vehicle.
    Limit: 10 m, a TARGET (2 sigma of the fix, plus the boresight residual at 150 m: 0.2 deg is 0.5 m).
    Pre-arm limit: the check needs a fix in the band, which the ground cannot give. The BIT reports it as PENDING before the
    climb (not a failure) and MAP_OFFSET after a failed check (no-go).

(b) Continuous GPS comparison (logic implemented, not yet wired to a GNSS source in SITL): while a GNSS position is available,
    the VPS fixes are compared with it; a systematic disagreement over the last OFFSET_WINDOW fixes raises MAP_OFFSET.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

TAKEOFF_LIMIT_M = 10.0      # TARGET (see the docstring)
OFFSET_WINDOW = 20          # (b) fixes in the comparison window
OFFSET_LIMIT_M = 10.0       # (b) systematic offset that raises MAP_OFFSET (TARGET)
OFFSET_SCATTER_M = 3.0      # (b) a consistent offset: the scatter of the differences must be small

PENDING, OK, MAP_OFFSET_STATE = "PENDING", "OK", "MAP_OFFSET"
TAKEOFF_N_FIXES = 5         # the decision uses the median of this many accepted fixes (28 Nov 2026, Session 3)
TAKEOFF_K_SIGMA = 3.0       # the limit is 3 sigma of the expected fix accuracy, never below TAKEOFF_LIMIT_M


def takeoff_limit_m(agl_m: float, sigma_m: float, gsd_m: float, bore_resid_deg: float) -> float:
    """The take-off limit scales with the fix's expected accuracy: map pixel size (gsd), boresight residual times AGL, and the
    fix's own sigma (prior and match). At 160 m with a 0.5 m map it is the 10 m floor (the reference is unchanged). At 3 km on a
    10 m map it is about 45 m: a 10 m limit could never be met there (Session 3: 218 of 238 fixes accepted, none used)."""
    if not (math.isfinite(agl_m) and agl_m > 0):
        return TAKEOFF_LIMIT_M
    bore = agl_m * math.tan(math.radians(max(bore_resid_deg, 0.0)))
    sd = math.sqrt(max(gsd_m, 0.0) ** 2 + bore ** 2 + max(sigma_m, 0.0) ** 2)
    return max(TAKEOFF_LIMIT_M, TAKEOFF_K_SIGMA * sd)


@dataclass
class GeorefCheck:
    limit_m: float = TAKEOFF_LIMIT_M
    n_fixes: int = TAKEOFF_N_FIXES
    state: str = PENDING
    last_error_m: float | None = None
    diffs: list = field(default_factory=list)
    takeoff_samples: list = field(default_factory=list)

    def takeoff(self, e: float, n: float, agl_m: float | None = None, sigma_m: float = 0.0, gsd_m: float = 0.5,
                bore_resid_deg: float = 0.2) -> str:
        """Take-off check (SR-37). Each accepted in-band fix is a sample; the decision uses the MEDIAN of the first n_fixes
        samples against the take-off point (0, 0) about HOME, so one bad fix cannot decide it. Until the decision the state is
        PENDING and the caller must not use the fix. Once decided, it stays decided."""
        if self.state != PENDING:
            return self.state
        if not (math.isfinite(e) and math.isfinite(n)):
            return self.state
        lim = self.limit_m if agl_m is None else max(self.limit_m, takeoff_limit_m(agl_m, sigma_m, gsd_m, bore_resid_deg))
        self.takeoff_samples.append((e, n, lim))
        if len(self.takeoff_samples) < self.n_fixes:
            return self.state
        me = sorted(s[0] for s in self.takeoff_samples)
        mn = sorted(s[1] for s in self.takeoff_samples)
        k = len(self.takeoff_samples) // 2
        med_e = me[k] if len(me) % 2 else 0.5 * (me[k - 1] + me[k])
        med_n = mn[k] if len(mn) % 2 else 0.5 * (mn[k - 1] + mn[k])
        self.last_error_m = math.hypot(med_e, med_n)
        limit = max(s[2] for s in self.takeoff_samples)
        self.state = OK if self.last_error_m <= limit else MAP_OFFSET_STATE
        return self.state

    def compare_gnss(self, vps_e: float, vps_n: float, gnss_e: float, gnss_n: float) -> str:
        """(b) Continuous comparison with a GNSS position. Raises MAP_OFFSET on a systematic, consistent offset."""
        if self.state == MAP_OFFSET_STATE:
            return self.state
        self.diffs.append((vps_e - gnss_e, vps_n - gnss_n))
        self.diffs = self.diffs[-OFFSET_WINDOW:]
        if len(self.diffs) < OFFSET_WINDOW:
            return self.state
        me = sum(d[0] for d in self.diffs) / len(self.diffs)
        mn = sum(d[1] for d in self.diffs) / len(self.diffs)
        scatter = math.sqrt(sum((d[0] - me) ** 2 + (d[1] - mn) ** 2 for d in self.diffs) / len(self.diffs))
        if math.hypot(me, mn) > OFFSET_LIMIT_M and scatter < OFFSET_SCATTER_M:
            self.state = MAP_OFFSET_STATE
        return self.state

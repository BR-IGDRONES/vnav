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


@dataclass
class GeorefCheck:
    limit_m: float = TAKEOFF_LIMIT_M
    state: str = PENDING
    last_error_m: float | None = None
    diffs: list = field(default_factory=list)

    def takeoff(self, e: float, n: float) -> str:
        """Check the first accepted fix against the take-off point (0, 0) about HOME. Once decided, it stays decided."""
        if self.state != PENDING:
            return self.state
        if not (math.isfinite(e) and math.isfinite(n)):
            return self.state
        self.last_error_m = math.hypot(e, n)
        self.state = OK if self.last_error_m <= self.limit_m else MAP_OFFSET_STATE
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

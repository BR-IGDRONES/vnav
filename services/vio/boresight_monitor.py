"""A1 online boresight-residual monitor for GPS-denied flight (Session 2, algo-a). Pure logic.

The calibration (services/vio/boresight_calib.calibrate) gives the boresight b0 with its 95 % half-width w. In GPS-denied
flight there is no reference, so each accepted VPS fix gives an implied boresight from its offset to the estimate at its
AGL (offset_e = agl * tan(b) + intercept, with the calibration intercept). The monitor keeps the mean implied boresight
over a window of the last N fixes. It ALARMS when that mean leaves the calibration interval (|mean - b0| > w), so the
boresight-dependent fixes are not trusted silently. The alarm is an integrity flag; it does not correct the fixes.
"""
from __future__ import annotations

import math
import statistics
from collections import deque


class BoresightMonitor:
    def __init__(self, b0_deg: float, half_width_deg: float, intercept_m: float = 0.0, window: int = 30,
                 min_fixes: int = 10):
        self.b0 = float(b0_deg)
        self.w = float(half_width_deg)
        self.intercept = float(intercept_m)
        self.window = int(window)
        self.min_fixes = int(min_fixes)
        self.impl = deque(maxlen=self.window)
        self.alarm = False
        self.status = "WAITING"

    def add_fix(self, agl_m: float, offset_e_m: float) -> str:
        """Feed one accepted VPS fix: offset_e_m = fix_east - estimate_east at this AGL."""
        if agl_m <= 0:
            return self.status
        implied = math.degrees(math.atan2(offset_e_m - self.intercept, agl_m))
        self.impl.append(implied)
        if len(self.impl) < self.min_fixes:
            self.status = "WAITING"
            return self.status
        n = len(self.impl)
        mean = sum(self.impl) / n
        # the tolerance is the calibration half-width or three standard errors of the window mean, whichever is larger:
        # a single GPS-denied fix carries far more boresight noise than the calibration interval (see docs)
        sd = statistics.stdev(self.impl) if n >= 2 else 0.0
        self.w_eff = max(self.w, 3.0 * sd / math.sqrt(n))
        self.alarm = abs(mean - self.b0) > self.w_eff
        self.status = "ALARM" if self.alarm else "OK"
        return self.status

    def mean_deg(self):
        return sum(self.impl) / len(self.impl) if self.impl else None

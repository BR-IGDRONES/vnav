"""v2 pipeline composition (pure). Consumes the fusion inputs (VIO displacements, VPS fixes, sensor verdicts)
and produces the outputs (Estimate, GPS_INPUT field dict or None, health). Used by the live harness AND by
the replay, so the same code path produces the logged outputs. No sockets, no SITL, no wall clock.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from services.fc_bridge.core import FixInputs, gps_input_fields
from services.fusion.core import Fusion, FusionParams


@dataclass
class Input:
    """One tick of recorded inputs. t_s is simulated time (SimClock). Optional fields are None when absent."""
    t_s: float
    vio: tuple | None          # (dE, dN, ok) from the VIO service
    fix: tuple | None          # (E, N, sigma_m) from an ACCEPTED VPS fix at capture time, or None
    agl_m: float | None = None


@dataclass
class Output:
    t_s: float
    east_m: float
    north_m: float
    sigma_h_m: float
    protection_level_m: float
    ladder: str
    reason: str
    gps_input: dict | None


class Pipeline:
    def __init__(self, params: FusionParams, init_en=(0.0, 0.0), t0: float = 0.0,
                 unix_t0: float = 1.7e9, lat0: float = -35.363261, lon0: float = 149.165230,
                 boresight_unc_deg: float = 2.0):
        self.f = Fusion(params, init_en=init_en)
        self.f.t0 = t0
        self.unix_t0 = unix_t0
        self.boresight_unc_deg = boresight_unc_deg
        self.lat0 = lat0
        self.lon0 = lon0
        from vnav_core.frames import LocalENU
        self.enu = LocalENU(lat0, lon0, 584.0)

    def _velocity(self, t: float, e: float, n: float) -> tuple[float, float]:
        """Velocity from the change in the fused position between ticks (D-014). Clamped to a plausible range.
        Zero before the second tick and when the step is too short to be meaningful."""
        prev = getattr(self, "_prev", None)
        self._prev = (t, e, n)
        if prev is None:
            return 0.0, 0.0
        dt = t - prev[0]
        if dt < 0.01 or not (math.isfinite(e) and math.isfinite(n)):
            return 0.0, 0.0
        ve = max(-20.0, min(20.0, (e - prev[1]) / dt))
        vn = max(-20.0, min(20.0, (n - prev[2]) / dt))
        return ve, vn

    def tick(self, x: Input) -> Output:
        if x.vio is not None and x.vio[2]:
            self.f.predict(x.vio[0], x.vio[1], vio_ok=True)
        else:
            self.f.vio_ok = False
            self.f.pf.predict(0.0, 0.0)
        if x.fix is not None:
            self.f.fix(x.t_s, x.fix[0], x.fix[1], x.fix[2])
        e = self.f.step(x.t_s)
        vel_e, vel_n = self._velocity(x.t_s, e.east_m, e.north_m)
        lat, lon, _h = self.enu.to_geodetic(e.east_m, e.north_m, 0.0)
        fields = gps_input_fields(
            FixInputs(lat_deg=lat, lon_deg=lon, alt_m=584.0, sigma_h_m=e.sigma_major_m, sigma_v_m=2.0,
                      ve_mps=vel_e, vn_mps=vel_n, ladder=e.ladder, protection_level_m=e.protection_level_m),
            t_usec=int(x.t_s * 1e6), unix_s=self.unix_t0 + x.t_s, hz=5.0)
        sigma_out = e.sigma_major_m
        if x.agl_m is not None and x.agl_m > 0:
            # the boresight is not estimated yet (A1): its 2 deg uncertainty at this height is part of the honest
            # horizontal accuracy reported to the autopilot, always (D-013)
            import math as _m
            sigma_out = _m.hypot(e.sigma_major_m, x.agl_m * _m.tan(_m.radians(self.boresight_unc_deg)))
        if fields is not None:
            fields["horiz_accuracy"] = max(fields["horiz_accuracy"], sigma_out)
        return Output(x.t_s, e.east_m, e.north_m, sigma_out, e.protection_level_m, e.ladder, e.reason, fields)

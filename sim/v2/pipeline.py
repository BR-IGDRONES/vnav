"""v2 pipeline composition (pure). Consumes the fusion inputs (VIO displacements, VPS fixes, sensor verdicts)
and produces the outputs (Estimate, GPS_INPUT field dict or None, health). Used by the live harness AND by
the replay, so the same code path produces the logged outputs. No sockets, no SITL, no wall clock.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from services.fc_bridge.core import FixInputs, gps_input_fields
from services.fusion.core import Fusion, FusionParams


VEL_WINDOW_S = 2.0       # (retired for GPS velocity, D-024; kept for the fused-position helper)
VEL_VIO_WINDOW_S = 0.5   # GPS_INPUT velocity from the VIO step over this window (D-024)
VEL_SPEED_ACC_MPS = 0.5  # honest speed accuracy: the slope over the window has about 0.4 m/s noise (D-016)
# Near the ground the vehicle is at rest or touching down: the position is held and the velocity is zero, whatever the VIO
# says (found 28 Nov 2026: the map-shift run kept streaming positions after touchdown, as in D-022). Set in the pipeline so the
# reference harness and the split services use the same rule. Above the threshold nothing changes.
NEAR_GROUND_AGL_M = 3.0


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


OUTAGE_MIN_S = 0.5    # an outage must last longer than this before GPS_INPUT is paused
HOLD_S = 2.0          # VIO outage: hold the last valid displacement and velocity for this long, then zero


class Pipeline:
    def __init__(self, params: FusionParams, init_en=(0.0, 0.0), t0: float = 0.0,
                 unix_t0: float = 1.7e9, lat0: float = -35.363261, lon0: float = 149.165230,
                 boresight_unc_deg: float = 2.0, outage_pause_s: float = 0.0, velocity_mode: str = "legacy",
                 outage_hold: bool = False):
        # outage_hold (algo-a A3/A5, 28 Nov 2026): during a VIO outage hold the last valid displacement and velocity for
        # HOLD_S. OFF by default: the default pipeline is the reference behaviour (test_v2_pipeline_default checks it).
        self.outage_hold = bool(outage_hold)
        # restarted in the air (fusion restart, 28 Nov 2026): the estimate starts at the take-off point, not at the vehicle.
        # Until an accepted fix, GPS_INPUT is not sent. Set by the fusion runner; False in every reference run.
        self.require_fix = False
        # velocity_mode "none" (A5 option B): GPS_INPUT carries position only. The velocity fields are zero and the
        # ignore flags for horizontal and vertical velocity and speed accuracy are set (ArduPilot AP_GPS_MAV.cpp:
        # GPS_INPUT_IGNORE_FLAG_VEL_HORIZ=8, VEL_VERT=16, SPEED_ACCURACY=32), so the FC never receives our velocity.
        self.velocity_mode = velocity_mode
        # outage_pause_s: during a VIO outage no GPS_INPUT is sent for up to this long (the FC dead-reckons on its own
        # IMU); 0 keeps the legacy behaviour (fixes keep being sent). Longer outages follow the ladder as designed.
        self.outage_pause_s = float(outage_pause_s)
        self._lost_since = None
        self.f = Fusion(params, init_en=init_en)
        self.f.t0 = t0
        self.unix_t0 = unix_t0
        self.boresight_unc_deg = boresight_unc_deg
        self.lat0 = lat0
        self.lon0 = lon0
        from vnav_core.frames import LocalENU
        self.enu = LocalENU(lat0, lon0, 584.0)

    def _velocity_from_vio(self, x: Input) -> tuple[float, float]:
        """Horizontal velocity from the VIO displacement over the last VEL_VIO_WINDOW_S seconds (D-024). Short window:
        about 0.25 s lag, so the velocity does not point the wrong way at route corners. Zero when VIO is not usable."""
        hist = getattr(self, "_vio_hist", None)
        if hist is None:
            hist = self._vio_hist = []
        if x.vio is not None and x.vio[2] and math.isfinite(x.vio[0]) and math.isfinite(x.vio[1]):
            hist.append((x.t_s, x.vio[0], x.vio[1]))
        hist[:] = [h for h in hist if x.t_s - h[0] <= VEL_VIO_WINDOW_S]
        if len(hist) >= 2 and hist[-1][0] - hist[0][0] >= 0.2:
            span = hist[-1][0] - hist[0][0]
            de = sum(h[1] for h in hist[1:])
            dn = sum(h[2] for h in hist[1:])
            v = (max(-20.0, min(20.0, de / span)), max(-20.0, min(20.0, dn / span)))
            self._vel_held = (x.t_s, v[0], v[1])
            return v
        # VIO outage: keep the last valid velocity for up to HOLD_S (the vehicle is still moving)
        vh = getattr(self, "_vel_held", None)
        if self.outage_hold and vh is not None and x.t_s - vh[0] <= HOLD_S:
            return vh[1], vh[2]
        return 0.0, 0.0

    def _velocity(self, t: float, e: float, n: float) -> tuple[float, float]:
        """Velocity as the least-squares slope of the fused position over the last VEL_WINDOW_S seconds (D-016).
        A two-point difference of a noisy position is far too noisy for the autopilot. Zero until the window has
        enough samples. Clamped to a plausible range."""
        hist = getattr(self, "_hist", None)
        if hist is None:
            hist = self._hist = []
        if math.isfinite(e) and math.isfinite(n):
            hist.append((t, e, n))
        hist[:] = [h for h in hist if t - h[0] <= VEL_WINDOW_S]
        if len(hist) < 4 or hist[-1][0] - hist[0][0] < 0.5 * VEL_WINDOW_S:
            return 0.0, 0.0
        ts = np.array([h[0] for h in hist])
        es = np.array([h[1] for h in hist])
        ns = np.array([h[2] for h in hist])
        tc = ts - ts.mean()
        den = float(np.sum(tc * tc))
        if den <= 0:
            return 0.0, 0.0
        ve = float(np.sum(tc * (es - es.mean())) / den)
        vn = float(np.sum(tc * (ns - ns.mean())) / den)
        return max(-20.0, min(20.0, ve)), max(-20.0, min(20.0, vn))

    def tick(self, x: Input) -> Output:
        vio_good = x.vio is not None and x.vio[2]
        if vio_good:
            self._lost_since = None
        elif self._lost_since is None:
            self._lost_since = x.t_s
        near = x.agl_m is not None and x.agl_m < NEAR_GROUND_AGL_M
        if near:
            # held: no motion is added, whatever the VIO reports (the VIO history still advances for the airborne case)
            if x.vio is not None and x.vio[2]:
                self.f.predict(0.0, 0.0, vio_ok=True, stationary=True)
            else:
                self.f.vio_ok = False
                self.f.pf.predict(0.0, 0.0, stationary=True)
        elif vio_good:
            still = x.vio[0] == 0.0 and x.vio[1] == 0.0
            self.f.predict(x.vio[0], x.vio[1], vio_ok=True, stationary=still)
            if not still:
                self._held = (x.t_s, x.vio[0], x.vio[1])
        else:
            # VIO outage: hold the last valid per-tick displacement for up to HOLD_S, so the estimate keeps moving with
            # the vehicle (and the sent velocity does not drop to zero while it moves). Zero after HOLD_S.
            held = getattr(self, "_held", None)
            if self.outage_hold and held is not None and x.t_s - held[0] <= HOLD_S:
                self.f.predict(held[1], held[2], vio_ok=False)
            else:
                self.f.vio_ok = False                         # legacy outage branch (reference behaviour)
                self.f.pf.predict(0.0, 0.0)
        if x.fix is not None:
            if self.f.fix(x.t_s, x.fix[0], x.fix[1], x.fix[2], bias_m=(x.fix[3] if len(x.fix) > 3 else 0.0)) == "accepted":
                self.require_fix = False           # the estimate now rests on a measured fix
        e = self.f.step(x.t_s)
        vel_e, vel_n = self._velocity_from_vio(x)
        if near:
            vel_e, vel_n = 0.0, 0.0                 # near the ground the sent velocity is zero
        lat, lon, _h = self.enu.to_geodetic(e.east_m, e.north_m, 0.0)
        if self.require_fix:
            fields = None                           # restarted in the air: nothing is sent until a fix confirms the position
        else:
            fields = gps_input_fields(
            # altitude is NOT measured here: the value is a zero sentinel and GPS_INPUT ignores it (D-025)
            FixInputs(lat_deg=lat, lon_deg=lon, alt_m=0.0, sigma_h_m=e.sigma_major_m, sigma_v_m=2.0,
                      ve_mps=vel_e, vn_mps=vel_n, ladder=e.ladder, protection_level_m=e.protection_level_m),
            t_usec=int(x.t_s * 1e6), unix_s=self.unix_t0 + x.t_s, hz=5.0)
        sigma_out = e.sigma_major_m
        if x.agl_m is not None and x.agl_m > 0:
            # the boresight is not estimated yet (A1): its 2 deg uncertainty at this height is part of the honest
            # horizontal accuracy reported to the autopilot, always (D-013)
            import math as _m
            sigma_out = _m.hypot(e.sigma_major_m, x.agl_m * _m.tan(_m.radians(self.boresight_unc_deg)))
        dur = (x.t_s - self._lost_since) if self._lost_since is not None else 0.0
        # only outages longer than OUTAGE_MIN_S pause GPS_INPUT: single-tick dropouts must not gap the 5 Hz stream
        paused = self.outage_pause_s > 0 and OUTAGE_MIN_S < dur <= self.outage_pause_s
        if paused:
            fields = None                  # outage policy: send nothing rather than a frozen or extrapolated position
        if fields is not None and self.velocity_mode == "none":
            fields["ve"] = 0.0
            fields["vn"] = 0.0
            fields["ignore_flags"] = int(fields.get("ignore_flags", 0)) | 8 | 16 | 32
        if fields is not None:
            fields["horiz_accuracy"] = max(fields["horiz_accuracy"], sigma_out)
            fields["speed_accuracy"] = VEL_SPEED_ACC_MPS
        return Output(x.t_s, e.east_m, e.north_m, sigma_out, e.protection_level_m, e.ladder, e.reason, fields)

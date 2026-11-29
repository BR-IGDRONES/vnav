"""fusion as a service process (v2, D-026). Its estimate is the validated pipeline (sim/v2/pipeline.py Pipeline, the same
code path as the reference run), ticked once per VIO sample with the SOURCE time t_s (SITL time), not the local clock.
Inputs: VioSample (tick), VpsFix (accepted fixes; applied at the next tick), FcState (AGL as the FC reports it).
Output: FusedState {t_s, east_m, north_m, sigma_h_m, pl_m, ladder, reason, gps} where gps is the GPS_INPUT field dict or
None (no fix at L4/L5). fc_bridge sends it.
Layering note: the Pipeline class lives in sim/v2/pipeline.py for now; moving it into services/fusion is a listed cleanup.
"""
from __future__ import annotations

import os

from services.common.health import Health
from services.common.service import Service
from sim.v2.pipeline import Input, Pipeline
from services.fusion.core import FusionParams

BORESIGHT_UNC_DEG = 0.2       # calibrated residual (D-015); the reference uses the same value for calibrated runs


class FusionBody(Service):
    name = "fusion"
    # the A7 memory fixes come from flight_memory only when VNAV_MEMORY_FIX=1 (OFF by default)
    subscribes: list = ["vio_model", "vps", "fc_bridge"] + (["flight_memory"] if os.environ.get("VNAV_MEMORY_FIX", "0") == "1" else [])

    def __init__(self, seed: int = 11, n_particles: int = 500, boresight_unc_deg: float = BORESIGHT_UNC_DEG):
        super().__init__()
        import os as _os
        _raw = _os.environ.get("VNAV_HOME")                    # the run's home (launcher); synthetic default if unset
        _lat0, _lon0 = (float(_raw.split(",")[0]), float(_raw.split(",")[1])) if _raw else (-35.363261, 149.165230)
        self.pipe = Pipeline(FusionParams(seed=seed, n_particles=n_particles), init_en=(0.0, 0.0), t0=0.0,
                             boresight_unc_deg=boresight_unc_deg, lat0=_lat0, lon0=_lon0)
        self.pending_fix = None
        self.pending_memory = None
        self._agl_checked = False
        self.agl_m = None
        self.last_t = None
        self.ticks = 0
        self.gps_none = 0

    def step(self, now_ns: int) -> None:
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "FcState" and m.get("agl_m") is not None:
                self.agl_m = float(m["agl_m"])
                if not self._agl_checked:
                    # started in the air (a restart): the estimate would start at the take-off point; send nothing until a fix
                    self._agl_checked = True
                    if self.agl_m > 10.0:
                        self.pipe.require_fix = True
            elif t == "VpsFix" and m.get("accepted"):
                self.pending_fix = (float(m["east_m"]), float(m["north_m"]), float(m["sigma_m"]), float(m.get("bias_m", 0.0)))
            elif t == "MemoryFix" and m.get("accepted"):
                self.pending_memory = (float(m["east"]), float(m["north"]), float(m["kf_sigma"]), float(m["match_sigma"]))
            elif t == "VioSample":
                if not self._agl_checked:
                    continue                       # no tick before the first FC state: a restart in the air must be known first
                ts = float(m["t_s"])
                if self.last_t is not None and ts <= self.last_t:
                    continue                       # out of order or repeated: never tick backwards
                self.last_t = ts
                vio = (float(m["de_m"]), float(m["dn_m"]), bool(m["ok"]))
                fix, self.pending_fix = self.pending_fix, None
                if self.pending_memory is not None:          # A7 memory fix: intake before this tick (optional, flag)
                    me, mn, ks, ms = self.pending_memory
                    self.pending_memory = None
                    self.pipe.f.accept_memory_fix(ts, me, mn, ks, ms)
                out = self.pipe.tick(Input(t_s=ts, vio=vio, fix=fix, agl_m=self.agl_m))
                self.ticks += 1
                if out.gps_input is None:
                    self.gps_none += 1
                self.publish("FusedState", {
                    "t_s": ts, "east_m": out.east_m, "north_m": out.north_m, "sigma_h_m": out.sigma_h_m,
                    "pl_m": out.protection_level_m, "ladder": out.ladder, "reason": out.reason,
                    "gps": out.gps_input})

    def assess(self):
        if self.ticks == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"

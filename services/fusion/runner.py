"""fusion as a service process (Stage B). Consumes VioSample and VpsFix from the bus, runs the tested fusion core, and
publishes FusedState. It applies the same rules as the validated pipeline (sim/v2/pipeline.py):
  - velocity from the VIO step over 0.5 s (D-024), zero when VIO is unusable,
  - reported sigma includes the calibrated boresight term at the reported height (D-013, D-015),
  - protection level and ladder come from the core (coast drift, D-018, D-021).
A missing input never stops the service: the core coasts, and the state reports the degradation."""
from __future__ import annotations

import math

from services.common.health import Health
from services.common.service import Service
from services.fusion.core import Fusion, FusionParams

VEL_VIO_WINDOW_S = 0.5
BORESIGHT_UNC_DEG = 0.2          # calibrated residual (D-015)


class FusionBody(Service):
    name = "fusion"
    subscribes = ["vio", "vps"]

    def __init__(self, params: FusionParams | None = None, init_en=(0.0, 0.0),
                 boresight_unc_deg: float = BORESIGHT_UNC_DEG):
        super().__init__()
        self.fusion = Fusion(params or FusionParams(), init_en=init_en)
        self.boresight_unc_deg = boresight_unc_deg
        self.last_vio_t: float | None = None
        self.last_vps_t: float | None = None
        self.published = 0
        self._vio_hist: list = []
        self._agl = None

    def setup(self):
        pass

    def _velocity(self, now: float) -> tuple[float, float]:
        self._vio_hist[:] = [h for h in self._vio_hist if now - h[0] <= VEL_VIO_WINDOW_S]
        if len(self._vio_hist) < 2:
            return 0.0, 0.0
        span = self._vio_hist[-1][0] - self._vio_hist[0][0]
        if span < 0.2:
            return 0.0, 0.0
        de = sum(h[1] for h in self._vio_hist[1:])
        dn = sum(h[2] for h in self._vio_hist[1:])
        return max(-20.0, min(20.0, de / span)), max(-20.0, min(20.0, dn / span))

    def step(self, now_ns: int) -> None:
        now = now_ns / 1e9
        for _ in range(64 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "VioSample":
                if m.get("agl_m") is not None:
                    self._agl = float(m["agl_m"])
                if m.get("ok") and math.isfinite(m["de_m"]) and math.isfinite(m["dn_m"]):
                    self.fusion.predict(m["de_m"], m["dn_m"], vio_ok=True)
                    self.last_vio_t = now
                    self._vio_hist.append((now, m["de_m"], m["dn_m"]))
                else:
                    self.fusion.vio_ok = False
            elif t == "VpsFix" and m.get("accepted"):
                self.fusion.fix(now, m["east_m"], m["north_m"], m["sigma_m"])
                self.last_vps_t = now
        est = self.fusion.step(now)
        sigma = est.sigma_major_m
        if self._agl is not None and self._agl > 0:
            sigma = math.hypot(sigma, self._agl * math.tan(math.radians(self.boresight_unc_deg)))
        ve, vn = self._velocity(now)
        if self._transport is not None:
            self.publish("FusedState", {
                "east_m": est.east_m, "north_m": est.north_m, "sigma_h_m": sigma,
                "pl_m": est.protection_level_m, "ladder": est.ladder, "reason": est.reason,
                "ve_mps": ve, "vn_mps": vn})
        self.published += 1

    def assess(self):
        if self.last_vio_t is None:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"

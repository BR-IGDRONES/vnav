"""vio as a service process. Input: CaptureVerdict (usable frames only) and the pixel pair from the frame reader.
Pixels do not travel as JSON: the frame reader is injected. On the VPS the harness supplies it from the simulator; on the
Jetson it will read the shared-memory ring written by capture (NOT YET WRITTEN, see docs/status.md). Output: VioSample
(de_m, dn_m, ok) for fusion. A reader returning None or failing flow gives ok=False (never a guessed displacement)."""
from __future__ import annotations

import math

from services.common.health import Health
from services.common.service import Service


class VioBody(Service):
    name = "vio"
    subscribes = ["capture"]

    def __init__(self, read_pair, flow_fn, agl_fn, yaw_fn, f_px: float):
        super().__init__()
        self.read_pair = read_pair             # callable() -> (prev, cur) or None
        self.flow_fn = flow_fn                 # services.vio.core.flow_displacement wrapper: (prev,cur,agl,f,yaw)->out
        self.agl_fn = agl_fn                   # callable() -> agl_m or None
        self.yaw_fn = yaw_fn                   # callable() -> yaw radians
        self.f_px = f_px
        self.ok_count = 0
        self.fail_count = 0
        self.last_reason = "NO_INPUT"

    def setup(self):
        pass

    def step(self, now_ns: int) -> None:
        pair = self.read_pair()
        agl = self.agl_fn()
        if pair is None or agl is None or not math.isfinite(agl) or agl <= 0:
            self.fail_count += 1
            self.last_reason = "NO_INPUT"
            out = {"ok": False, "de_m": 0.0, "dn_m": 0.0}
        else:
            r = self.flow_fn(pair[0], pair[1], agl, self.f_px, self.yaw_fn())
            ok = bool(getattr(r, "ok", False)) and math.isfinite(r.de_m) and math.isfinite(r.dn_m)
            out = {"ok": ok, "de_m": float(r.de_m) if ok else 0.0, "dn_m": float(r.dn_m) if ok else 0.0,
                   "agl_m": agl}
            if ok:
                self.ok_count += 1
                self.last_reason = "NONE"
            else:
                self.fail_count += 1
                self.last_reason = "FEATURES_LOW"
        if self._transport is not None:
            self.publish("VioSample", out, health="OK" if out["ok"] else "DEGRADED", reason=self.last_reason)

    def assess(self):
        if self.ok_count == 0 and self.fail_count > 0:
            return Health.DEGRADED, self.last_reason
        return Health.OK, "NONE"

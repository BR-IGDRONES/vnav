"""vio as a service process (Stage B). Reads consecutive usable frames from the processed frame ring (doorbells from
capture), computes the median flow with the core flow_displacement, and publishes VioSample {ok, de_m, dn_m, agl_m} for
fusion. Height above ground (AGL) and yaw come from the sensor messages on the bus (SimState from the simulator on the
VPS; barometer or rangefinder and IMU on the Jetson). A frame pair is never bridged across a gap: after a missing or
rejected frame the previous frame is dropped, and no displacement is guessed."""
from __future__ import annotations

import math

from services.common.frame_ring import FrameRing, OK, reason_for
from services.common.health import Health
from services.common.service import SIM, Service
from services.vio.core import VioParams, flow_displacement

F_PX_DEFAULT = None   # set from the camera profile (focal length in pixels) by the process entry


class VioBody(Service):
    name = "vio"
    subscribes: list = ["capture", "fc_bridge", SIM]

    def __init__(self, frames_ring: str, shape: tuple, f_px: float, slots: int = 8,
                 params: VioParams | None = None, flow_fn=None):
        super().__init__()
        self.frames_name, self.shape, self.slots, self.f_px = frames_ring, shape, slots, f_px
        self.params = params or VioParams()
        self.flow_fn = flow_fn or (lambda prev, cur, agl, f, yaw: flow_displacement(prev, cur, agl, f, yaw, self.params))
        self.ring: FrameRing | None = None
        self.prev = None
        self.agl_m: float | None = None
        self.yaw_rad: float = 0.0
        self.ok_count = 0
        self.fail_count = 0
        self.last_reason = "NO_INPUT"
        self.last_rx: float | None = None

    def setup(self):
        self.ring = FrameRing(self.frames_name, self.slots, self.shape[0], self.shape[1], self.shape[2])
        self.ring.open_reader()

    def step(self, now_ns: int) -> None:
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "FcState" and m.get("agl_m") is not None:
                self.agl_m = float(m["agl_m"])          # AGL as the FC reports it (EKF relative altitude)
                continue
            if t == "SimState":
                self.agl_m = float(m["agl_m"]) if m.get("agl_m") is not None else None
                self.yaw_rad = float(m.get("yaw_rad", 0.0))
                continue
            if t != "FrameReady":
                continue
            self.last_rx = now_ns / 1e9
            if not m.get("usable"):
                self.prev = None
                self._fail("NO_INPUT" if m.get("reason") in (None, "NONE") else m.get("reason"))
                continue
            r = self.ring.read(int(m["seq"]), int(m["epoch"]), now_ns=now_ns)
            if r.status != OK:
                self.prev = None
                self._fail(reason_for(r.status))
                continue
            cur = r.image[:, :, 0]
            if self.prev is None or self.agl_m is None or not math.isfinite(self.agl_m) or self.agl_m <= 0:
                self.prev = cur
                self._fail("NO_INPUT")
                continue
            out = self.flow_fn(self.prev, cur, self.agl_m, self.f_px, self.yaw_rad)
            self.prev = cur
            ok = bool(getattr(out, "ok", False)) and math.isfinite(out.de_m) and math.isfinite(out.dn_m)
            self.publish("VioSample", {"ok": ok, "de_m": float(out.de_m) if ok else 0.0,
                                       "dn_m": float(out.dn_m) if ok else 0.0, "agl_m": self.agl_m},
                         health="OK" if ok else "DEGRADED", reason="NONE" if ok else "FEATURES_LOW")
            if ok:
                self.ok_count += 1
                self.last_reason = "NONE"
            else:
                self._fail("FEATURES_LOW", publish=False)

    def _fail(self, reason: str, publish: bool = True) -> None:
        self.fail_count += 1
        self.last_reason = reason
        if publish:
            self.publish("VioSample", {"ok": False, "de_m": 0.0, "dn_m": 0.0, "agl_m": self.agl_m},
                         health="DEGRADED", reason=reason)

    def teardown(self):
        if self.ring is not None:
            self.ring.close()

    def assess(self):
        if self.last_rx is None:
            return Health.DEGRADED, "NO_INPUT"
        if self.last_reason != "NONE":
            return Health.DEGRADED, self.last_reason
        return Health.OK, "NONE"

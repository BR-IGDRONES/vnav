"""vps as a service process (Stage B). Reads usable frames from the processed frame ring (doorbells from capture), takes
the prior position and its sigma from FusedState, altitude and grazing angle from SimState (simulator on the VPS; the
rangefinder/barometer and geometry on the Jetson). The matcher is injected: matcher(image, prior_e, prior_n, prior_sigma)
-> (MatchResult, fix_e, fix_n) or None. Every candidate goes through the core verify() gate; only a verified fix is
published as accepted=True. A stale or unreadable frame is never matched."""
from __future__ import annotations

from services.common.frame_ring import FrameRing, OK
from services.common.health import Health
from services.common.service import SIM, Service
from services.vps.core import VpsParams, envelope, verify


class VpsBody(Service):
    name = "vps"
    subscribes: list = ["capture", "fusion", "map", SIM]

    def __init__(self, frames_ring: str, shape: tuple, matcher, params: VpsParams | None = None, slots: int = 8):
        super().__init__()
        self.frames_name, self.shape, self.slots = frames_ring, shape, slots
        self.matcher = matcher
        self.p = params or VpsParams()
        self.ring: FrameRing | None = None
        self.prior = None                      # (e, n, sigma)
        self.map_id = None                     # package identity from the map service (MapState); None until verified
        self.agl_m: float | None = None
        self.grazing_deg: float | None = None
        self.pending = None                    # image of the newest usable frame, matched once then cleared
        self.accepted = 0
        self.rejected = 0
        self.last_reason = "NO_INPUT"
        self.off = False

    def setup(self):
        self.ring = FrameRing(self.frames_name, self.slots, self.shape[0], self.shape[1], self.shape[2])
        self.ring.open_reader()

    def step(self, now_ns: int) -> None:
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "FusedState":
                self.prior = (float(m["east_m"]), float(m["north_m"]), float(m["sigma_h_m"]))
            elif t == "MapState" and m.get("ok"):
                self.map_id = m.get("package_id")
            elif t == "SimState":
                self.agl_m = float(m["agl_m"]) if m.get("agl_m") is not None else None
                self.grazing_deg = float(m["grazing_deg"]) if m.get("grazing_deg") is not None else None
            elif t == "FrameReady" and m.get("usable"):
                r = self.ring.read(int(m["seq"]), int(m["epoch"]), now_ns=now_ns)
                if r.status == OK:
                    self.pending = r.image[:, :, 0]
                else:
                    self.pending = None
                    self.last_reason = r.status
        if self.pending is None or self.prior is None or self.agl_m is None or self.map_id is None:
            return
        image, self.pending = self.pending, None
        agl = self.agl_m
        env = envelope(agl, self.p)
        if env is not None:
            self.off = True
            self.last_reason = env.reason
            return
        self.off = False
        pe, pn, ps = self.prior
        res = self.matcher(image, pe, pn, ps, agl)
        if res is None:
            self.rejected += 1
            self.last_reason = "NO_MATCH"
            self.publish("VpsFix", {"accepted": False, "reason": "NO_MATCH"}, health="DEGRADED", reason="NO_MATCH")
            return
        m, fe, fn = res
        v = verify(m, agl, self.grazing_deg or 0.0, pe, pn, ps, fe, fn, self.p)
        if v.accepted:
            self.accepted += 1
            self.last_reason = "NONE"
        else:
            self.rejected += 1
            self.last_reason = v.reason
        self.publish("VpsFix", {"accepted": v.accepted, "east_m": fe, "north_m": fn, "sigma_m": m.sigma_m,
                                "reason": v.reason}, health=v.health, reason=v.reason)

    def teardown(self):
        if self.ring is not None:
            self.ring.close()

    def assess(self):
        if self.off:
            return Health.OFF, self.last_reason
        if self.map_id is None or self.prior is None or self.last_reason == "NO_INPUT":
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE" if self.last_reason == "NONE" else self.last_reason

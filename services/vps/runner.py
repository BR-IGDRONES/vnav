"""vps as a service process. Input: FusedState (the prior and its sigma), the frame reader for the image, and a matcher
returning a MatchResult for the frame (SIFT backend on the VPS; ONNX/TensorRT on the Jetson, untested). Every candidate
goes through the core verify() gate (envelope, inliers, scale, rotation, skew, grazing, prior distance). Output:
VpsFix with accepted=True only when verify() passes. The matcher is injected; no pixel data crosses the bus."""
from __future__ import annotations

from services.common.health import Health
from services.common.service import Service
from services.vps.core import VpsParams, envelope, verify


class VpsBody(Service):
    name = "vps"
    subscribes = ["capture", "fusion"]

    def __init__(self, matcher, agl_fn, grazing_fn, params: VpsParams | None = None):
        super().__init__()
        self.matcher = matcher                 # callable(prior_e, prior_n, radius) -> (MatchResult, fix_e, fix_n) or None
        self.agl_fn = agl_fn                   # callable() -> agl_m or None
        self.grazing_fn = grazing_fn           # callable() -> grazing deg at image centre or None
        self.p = params or VpsParams()
        self.prior = None                      # (e, n, sigma)
        self.accepted = 0
        self.rejected = 0
        self.last_reason = "NONE"
        self.off = False

    def setup(self):
        pass

    def step(self, now_ns: int) -> None:
        for _ in range(64 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "FusedState":
                self.prior = (float(m["east_m"]), float(m["north_m"]), float(m["sigma_h_m"]))
        agl = self.agl_fn()
        if agl is None or self.prior is None:
            self.last_reason = "NO_INPUT"
            return
        env = envelope(agl, self.p)
        if env is not None:
            self.off = True
            self.last_reason = env.reason
            return
        self.off = False
        pe, pn, ps = self.prior
        res = self.matcher(pe, pn, ps)
        if res is None:
            self.rejected += 1
            self.last_reason = "NO_MATCH"
            return
        m, fe, fn = res
        v = verify(m, agl, self.grazing_fn() or 0.0, pe, pn, ps, fe, fn, self.p)
        if v.accepted:
            self.accepted += 1
            self.last_reason = "NONE"
        else:
            self.rejected += 1
            self.last_reason = v.reason
        if self._transport is not None:
            self.publish("VpsFix", {"accepted": v.accepted, "east_m": fe, "north_m": fn,
                                        "sigma_m": m.sigma_m, "reason": v.reason},
                             health=v.health, reason=v.reason)

    def assess(self):
        if self.off:
            return Health.OFF, self.last_reason
        if self.prior is None or self.last_reason == "NO_INPUT":
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE" if self.last_reason == "NONE" else self.last_reason

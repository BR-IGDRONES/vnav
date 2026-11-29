"""flight_memory as a service process (A7 groundwork). Input: FusedState on the bus. Adds a keyframe every spacing_m
metres (take-off point first). Output: KeyframeAdded messages. Its return path is available through return_path(), used
by the teach-and-repeat return; loop closures are only accepted with verification (wrong-fix guard)."""
from __future__ import annotations

from services.common.health import Health
from services.common.service import Service
from services.flight_memory.core import FlightMemory


import os

MEMORY_FIX = os.environ.get("VNAV_MEMORY_FIX", "0") == "1"    # A7 product path: OFF by default


class FlightMemoryBody(Service):
    name = "flight_memory"
    # the A7 memory needs the processed frames, the FC attitude and altitude, and the VPS fixes (priority) when it is on
    subscribes = ["fusion", "capture", "fc_bridge", "vps"] if MEMORY_FIX else ["fusion"]

    def __init__(self, memory: FlightMemory | None = None):
        super().__init__()
        self.memory = memory or FlightMemory()
        self.fused_seen = 0
        self.wiring = None
        self.ring = None

    def setup(self):
        if MEMORY_FIX:
            from services.common.frame_ring import FrameRing, default_name
            from services.flight_memory.wiring import MemoryWiring
            shape = tuple(int(x) for x in os.environ.get("VNAV_FRAME_SHAPE", "400,640,1").split(","))
            self.ring = FrameRing(os.environ.get("VNAV_FRAME_RING", default_name("frames")), 8, shape[0], shape[1], shape[2])
            self.ring.open_reader()
            self.wiring = MemoryWiring(float(os.environ.get("VNAV_F_PX", "933.3")))

    def _memory_step(self, m: dict, now_ns: int) -> None:
        """A7 memory messages: frames, FC attitude and altitude, VPS fixes, and the fused estimate (keyframes and fixes)."""
        t = m.get("type")
        if t == "FrameReady" and m.get("usable"):
            from services.common.frame_ring import OK
            r = self.ring.read(int(m["seq"]), int(m["epoch"]), now_ns=now_ns)
            if r.status == OK:
                self.wiring.on_frame(r.image[:, :, 0].copy(), now_ns / 1e9)
        elif t == "FcState":
            self.wiring.on_agl(m.get("agl_m"))
            if m.get("roll_rad") is not None:
                self.wiring.on_attitude(float(m["roll_rad"]), float(m["pitch_rad"]), float(m["yaw_rad"]))
        elif t == "VpsFix" and m.get("accepted"):
            self.wiring.on_vps_accepted(now_ns / 1e9)
        elif t == "FusedState":
            e, n, sig = float(m["east_m"]), float(m["north_m"]), float(m["sigma_h_m"])
            self.wiring.on_estimate(now_ns / 1e9, e, n, sig)
            res = self.wiring.try_fix(now_ns / 1e9, e, n, sig)
            tnow = now_ns / 1e9
            if tnow - getattr(self, "_dbg_t", -1e9) >= 10.0:      # diagnostic: per-decision counters, every 10 s of estimates
                self._dbg_t = tnow
                w = self.wiring
                print(f"MEMDBG t={tnow:.1f} agl={w.agl} frame={w.frame is not None} R={w.R is not None} "
                      f"kfs={len(w.kfs)} last_vps={w.last_vps_t:.1f} counts={w.counts} res={None if res is None else res.get('accepted')}",
                      flush=True)
            if res is not None and self._transport is not None:
                self.publish("MemoryFix", dict(res, t_s=now_ns / 1e9))

    def step(self, now_ns: int) -> None:
        for _ in range(64 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            if MEMORY_FIX:
                self._memory_step(m, now_ns)
            if m.get("type") != "FusedState":
                continue
            self.fused_seen += 1
            kf = self.memory.maybe_add(now_ns / 1e9, float(m["east_m"]), float(m["north_m"]),
                                       gps=bool(m.get("gps", False)))
            if kf is not None and self._transport is not None:
                self.publish("KeyframeAdded", {"idx": kf.idx, "e": kf.e, "n": kf.n})

    def assess(self):
        if self.fused_seen == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"

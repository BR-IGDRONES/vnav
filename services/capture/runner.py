"""capture as a service process (Stage B). Reads raw camera frames from the camera ring (written by the camera driver:
the simulator on the VPS, the GStreamer driver on the Jetson), validates them with the core (sequence gaps, rate, clock,
brightness), and writes every frame to the processed ring that vio and vps read. Each frame's verdict travels with its
doorbell FrameReady {seq, epoch, t_ns, usable, cam_seq, gap}. A camera frame that cannot be read (overwritten, stale,
torn, writer restarted) is reported with its reason and not forwarded as usable."""
from __future__ import annotations

import time

from services.capture.core import CaptureChecker, CaptureParams, FrozenDetector
from services.common.frame_ring import FrameRing, OK, reason_for
from services.common.health import Health
from services.common.service import Service


class CaptureBody(Service):
    name = "capture"
    subscribes: list = ["camera", "fc_bridge"]

    def __init__(self, cam_ring: str, out_ring: str, shape: tuple, slots: int = 8,
                 params: CaptureParams | None = None, stale_s: float = 0.5):
        super().__init__()
        self.cam_name, self.out_name, self.shape, self.slots = cam_ring, out_ring, shape, slots
        self.checker = CaptureChecker(params or CaptureParams())
        self.frozen = FrozenDetector()
        self.speed_mps: float | None = None
        self.stale_s = stale_s
        self.cam_wait_s = 60.0
        self.cam: FrameRing | None = None
        self.out: FrameRing | None = None
        self.last_rx: float | None = None
        self.last_verdict: tuple | None = None      # (usable, health, reason)

    def _ring(self, name: str) -> FrameRing:
        return FrameRing(name, self.slots, self.shape[0], self.shape[1], self.shape[2])

    def setup(self):
        self.cam = self._ring(self.cam_name)
        self.cam.open_reader_wait(timeout_s=self.cam_wait_s)    # the camera driver may start after capture (any start order)
        self.out = self._ring(self.out_name)
        self.out.open_writer()

    def step(self, now_ns: int) -> None:
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "FcState" and m.get("horiz_speed_mps") is not None:
                self.speed_mps = float(m["horiz_speed_mps"])     # the FC's horizontal speed (GLOBAL_POSITION_INT), m/s
                continue
            if m.get("type") != "CameraFrame":
                continue
            self.last_rx = time.monotonic()
            r = self.cam.read(int(m["seq"]), int(m["epoch"]), now_ns=now_ns)
            if r.status != OK:
                self.last_verdict = (False, "DEGRADED", reason_for(r.status))
                self.publish("FrameReady", {"usable": False, "cam_seq": int(m["seq"]), "gap": 0},
                             health="DEGRADED", reason=r.status)   # the ring status on the frame message (the contract); health is mapped
                continue
            if self.frozen.feed(r.image, self.speed_mps):
                # SR-41: a frozen camera is never forwarded as usable (VIO would read the repeated frames as zero motion)
                self.last_verdict = (False, "DEGRADED", "CAMERA_FROZEN")
                self.publish("FrameReady", {"usable": False, "cam_seq": r.seq, "gap": 0},
                             health="DEGRADED", reason="CAMERA_FROZEN")
                continue
            v = self.checker.check(r.seq, r.t_ns, mean_grey=float(r.image.mean()))
            oseq, oep, ot = self.out.write(r.image, t_ns=r.t_ns)
            self.last_verdict = (v.usable, v.health, v.reason)
            self.publish("FrameReady", {"seq": oseq, "epoch": oep, "t_ns": ot, "usable": v.usable,
                                        "cam_seq": r.seq, "gap": v.gap}, health=v.health, reason=v.reason)

    def teardown(self):
        if self.cam is not None:
            self.cam.close()
        if self.out is not None:
            self.out.close(unlink=True)

    def assess(self):
        if self.last_verdict is None or self.last_rx is None or time.monotonic() - self.last_rx > self.stale_s:
            return Health.LOST, "NO_INPUT"
        _usable, health, reason = self.last_verdict
        return Health(health), reason

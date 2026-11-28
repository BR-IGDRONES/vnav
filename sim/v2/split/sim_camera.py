"""sim_camera (simulator only, D-026): the simulated camera driver. Renders the view from SimTruth into the camera ring,
stamped with the SITL time of the pose, and publishes a CameraFrame doorbell on the flight bus (the same interface the
Jetson GStreamer driver will use). Honest-simulation errors as in the reference run: boresight 1.5 deg, lighting change.
SITL only."""
from __future__ import annotations

import os
import sys

import numpy as np


from services.common.frame_ring import FrameRing, default_name
from services.common.health import Health
from services.common.service import Service
from sim.v2.world import World, add_sensor_noise, render_view

F_PX = 933.3          # OV9281 2.8 mm nominal (calculated profile, not calibrated)
CAM = (400, 640)      # reduced camera size (labelled, as the reference)
BORESIGHT_DEG = 1.5   # honest simulation (the reference's default)


class SimCameraBody(Service):
    name = "camera"
    subscribes: list = ["sim"]
    # CAMERA_FROZEN fault (SR-41): between freeze_from_s and freeze_until_s (simulated time) the camera keeps sequencing
    # and time-stamping frames but repeats the last view. Only used by the freeze fault; None = never (the default).
    freeze_from_s: float | None = None
    freeze_until_s: float | None = None
    _last_view = None

    def __init__(self, ring_name: str, world: World | None = None, slots: int = 8):
        super().__init__()
        self.ring_name = ring_name
        self._world = world                         # built in setup, after the ring exists (building takes seconds)
        self.slots = slots
        self.ring: FrameRing | None = None
        self.frames = 0
        self.last_truth_rx = None

    def setup(self):
        self.ring = FrameRing(self.ring_name, self.slots, CAM[0], CAM[1], 1)
        self.ring.open_writer()                     # the ring first: readers may already be waiting for it
        self.world = self._world or World(seed=7)
        self._noise_rng = np.random.default_rng(7 + 1000)   # seeded: reproducible frames

    def step(self, now_ns: int) -> None:
        for _ in range(16):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") != "SimTruth":
                continue
            agl = max(float(m["agl"]), 1.0)
            t_s = float(m["t_s"])
            frozen = (self.freeze_from_s is not None and t_s >= self.freeze_from_s
                      and (self.freeze_until_s is None or t_s < self.freeze_until_s))
            if frozen and self._last_view is not None:
                view = self._last_view                  # frozen: same content, new sequence and timestamp
            else:
                view = render_view(self.world, float(m["e"]), float(m["n"]), agl, F_PX, size=CAM,
                                   lighting_gain=0.9, lighting_offset=5.0, boresight_deg=BORESIGHT_DEG)
                view = add_sensor_noise(view, self._noise_rng)     # SIMULATION sensor model (see sim/v2/world.py)
                self._last_view = view
            seq, ep, t = self.ring.write(view.reshape(CAM[0], CAM[1], 1), t_ns=int(float(m["t_s"]) * 1e9))
            self.frames += 1
            self.publish("CameraFrame", {"seq": seq, "epoch": ep, "t_s": float(m["t_s"])})

    def teardown(self):
        if self.ring is not None:
            self.ring.close(unlink=True)

    def assess(self):
        if self.frames == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


def main() -> int:
    from sim.v2.split.transport import SplitTransport
    body = SimCameraBody(os.environ.get("VNAV_CAM_RING", default_name("cam")))
    if os.environ.get("VNAV_CAM_FREEZE_FROM_S"):
        body.freeze_from_s = float(os.environ["VNAV_CAM_FREEZE_FROM_S"])
        body.freeze_until_s = float(os.environ.get("VNAV_CAM_FREEZE_UNTIL_S", "1e12"))
    body.attach(SplitTransport(os.environ["VNAV_BUS_DIR"], "camera", [(os.environ["VNAV_SIM_BUS_DIR"], ["sim"])]))
    return body.run()


if __name__ == "__main__":
    sys.exit(main())

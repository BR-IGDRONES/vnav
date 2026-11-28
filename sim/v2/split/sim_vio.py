"""sim_vio (simulator only, D-026): ERROR-MODEL VIO substitute. Publishes the VioSample message (the same message the real
vio service publishes) from truth deltas with the demo-v4 error model (scale 1.5 %, heading 1.0 deg, noise 0.02 m, none
when landed). Labelled VIO ERROR MODEL in every result. Image mode uses the real vio service instead. SITL only."""
from __future__ import annotations

import os
import sys

from services.common.health import Health
from services.common.service import Service
from sim.v2.vio_model import VioErrorModel

LANDED_ON_GROUND = 1  # MAV_LANDED_STATE_ON_GROUND


class SimVioBody(Service):
    name = "vio_model"          # the gated VIO source (error model); the real vio service runs in shadow as 'vio' (S3)
    subscribes: list = ["sim", "fc_bridge"]

    def __init__(self, seed: int = 7):
        super().__init__()
        self.model = VioErrorModel(scale_frac=0.015, heading_bias_deg=1.0, noise_m=0.02, seed=seed + 7)
        self.landed = None
        self.agl_m = None
        self.samples = 0

    def step(self, now_ns: int) -> None:
        for _ in range(16):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "FcState":
                self.landed = m.get("landed")
                if m.get("agl_m") is not None:
                    self.agl_m = float(m["agl_m"])
            elif t == "SimTruth":
                stationary = self.landed == LANDED_ON_GROUND
                de, dn, ok = self.model.process(float(m["e"]), float(m["n"]), stationary=stationary)
                self.samples += 1
                self.publish("VioSample", {"t_s": float(m["t_s"]), "ok": bool(ok), "de_m": float(de),
                                           "dn_m": float(dn), "agl_m": float(m["agl"]), "model": "VIO ERROR MODEL"})

    def assess(self):
        if self.samples == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


def main() -> int:
    from sim.v2.split.transport import SplitTransport
    body = SimVioBody(seed=int(os.environ.get("VNAV_SEED", "7")))
    body.attach(SplitTransport(os.environ["VNAV_BUS_DIR"], "vio_model",
                               [(os.environ["VNAV_SIM_BUS_DIR"], ["sim"]), (os.environ["VNAV_BUS_DIR"], ["fc_bridge"])]))
    return body.run()


if __name__ == "__main__":
    sys.exit(main())

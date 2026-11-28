"""sim_imu (simulator only, D-026 S3): the simulated IMU DRIVER. Publishes SimImu {t_ns, accel[3], gyro[3]} at 200 Hz on the
flight bus under the name imu_driver (the interface the Jetson IMU driver will use). Source: the simulator truth (SimTruth,
10 Hz) by finite differences of the position, plus gravity and noise. SYNTHETIC: a specific-force model, not a sensor model.
Timestamps are clean and even (5 ms), in SITL time. SITL only; never a flight controller."""
from __future__ import annotations

import os
import sys

import numpy as np

from services.common.health import Health
from services.common.service import Service

RATE_HZ = 200
ACCEL_NOISE = 0.05       # m/s^2, 1 sigma (SYNTHETIC)
GYRO_NOISE = 0.001       # rad/s, 1 sigma (SYNTHETIC)
G = 9.80665


class SimImuBody(Service):
    name = "imu_driver"
    subscribes: list = ["sim"]

    def __init__(self, seed: int = 7):
        super().__init__()
        self.rng = np.random.default_rng(seed + 11)
        self.prev = None          # (t_s, e, n, agl)
        self.prev_v = None        # previous velocity (for the acceleration)
        self.count = 0

    def step(self, now_ns: int) -> None:
        for _ in range(16):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") != "SimTruth":
                continue
            t, e, n, agl = float(m["t_s"]), float(m["e"]), float(m["n"]), float(m["agl"])
            if self.prev is None:
                self.prev = (t, e, n, agl)
                continue
            dt = t - self.prev[0]
            if dt <= 0:
                continue
            v = ((e - self.prev[1]) / dt, (n - self.prev[2]) / dt, (agl - self.prev[3]) / dt)   # velocity (ENU, up)
            if self.prev_v is None:
                self.prev_v = v
            ax, ay, az = ((v[i] - self.prev_v[i]) / dt for i in range(3))                       # acceleration
            self.prev_v = v
            self.prev = (t, e, n, agl)
            # 200 Hz samples between truth steps, clean timestamps (5 ms), SITL time
            for k in range(int(round(dt * RATE_HZ))):
                t_ns = int((t - dt + (k + 1) / RATE_HZ) * 1e9)
                accel = [ax + self.rng.normal(0, ACCEL_NOISE), ay + self.rng.normal(0, ACCEL_NOISE),
                         G + az + self.rng.normal(0, ACCEL_NOISE)]
                gyro = [self.rng.normal(0, GYRO_NOISE) for _ in range(3)]
                self.publish("SimImu", {"t_ns": t_ns, "accel": accel, "gyro": gyro})
                self.count += 1

    def assess(self):
        if self.count == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


def main() -> int:
    from sim.v2.split.transport import SplitTransport
    body = SimImuBody(seed=int(os.environ.get("VNAV_SEED", "7")))
    body.attach(SplitTransport(os.environ["VNAV_BUS_DIR"], "imu_driver", [(os.environ["VNAV_SIM_BUS_DIR"], ["sim"])]))
    return body.run()


if __name__ == "__main__":
    sys.exit(main())

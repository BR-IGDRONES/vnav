"""OpenVINS driver for the Session 2 flight (SYNTHETIC simulation only; OpenVINS is GPLv3, internal development only).

Talks to ov_bridge (sim/v2/algo_a/ov_bridge/bridge.cpp) over pipes:
  - forwards the simulated 200 Hz IMU samples (specific force and body rates, SIM_STATE truth),
  - sends each rendered 20 Hz camera frame with its time, and reads back the IMU pose in the OpenVINS global frame.

Heading alignment (set ONCE, never per frame): the OpenVINS global frame is gravity-aligned with an arbitrary yaw.
At the first initialised state, the rotation a about z that maps the OpenVINS global frame to ENU is fixed from the
flight controller's yaw at that instant:  a = (pi/2 - yaw_FC) - yaw_OV, where yaw_OV is the heading of the IMU in the
OpenVINS global frame. The displacement is then ENU = Rz(a) * dp_OV. It is not re-rotated per frame with the FC yaw.

Quaternion: OpenVINS stores q_GtoI in JPL order (x, y, z, w). R_ItoG = R_GtoI^T.
"""
from __future__ import annotations

import math
import subprocess
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "ov_bridge", "ov_bridge")
CONFIG = os.path.join(HERE, "ov_config", "estimator_config.yaml")


def r_gtoi_from_jpl(q):
    """OpenVINS (JPL) quaternion [x, y, z, w] to R_GtoI (global to IMU), as OpenVINS quat_2_Rot."""
    qx, qy, qz, qw = q
    qv = np.array([qx, qy, qz])
    skew = np.array([[0.0, -qz, qy], [qz, 0.0, -qx], [-qy, qx, 0.0]])
    return (2.0 * qw * qw - 1.0) * np.eye(3) - 2.0 * qw * skew + 2.0 * np.outer(qv, qv)


def yaw_of_body(r_gtoi):
    """Heading of the body x axis in the OpenVINS global frame (rotation about z, same convention as the VIO)."""
    r_itog = r_gtoi.T
    return math.atan2(r_itog[1, 0], r_itog[0, 0])


class OvDriver:
    def __init__(self, config: str = CONFIG, width: int = 640, height: int = 400, log_path: str = None):
        log = open(log_path or os.devnull, "w")
        self.p = subprocess.Popen([BRIDGE, config, str(width), str(height)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=log)
        self.initialized = False
        self.align = None                # rotation a (rad), set once
        self.last_t = None
        self.pos = None                  # latest IMU position in the OpenVINS global frame
        self.log = []                    # per frame: (t, initialized, p, q)

    def feed_imu(self, samples):
        for s in samples:
            g = s.gyro
            a = s.accel
            self.p.stdin.write(f"I {s.t:.6f} {g[0]:.9f} {g[1]:.9f} {g[2]:.9f} {a[0]:.9f} {a[1]:.9f} {a[2]:.9f}\n".encode())

    def frame(self, t: float, img: np.ndarray):
        """Send one frame (uint8 H x W) and read back the pose. Returns (initialized, p, q) or None on a duplicate time."""
        if self.last_t is not None and t <= self.last_t + 1e-9:
            return None
        self.last_t = t
        data = np.ascontiguousarray(img, dtype=np.uint8).tobytes()
        self.p.stdin.write(f"C {t:.6f} {len(data)}\n".encode())
        self.p.stdin.write(data)
        self.p.stdin.flush()
        line = self.p.stdout.readline().decode().split()
        if not line or line[0] != "P":
            raise RuntimeError(f"bridge reply missing: {line}")
        vals = [float(v) for v in line[1:9]]
        init = bool(int(line[9]))
        p = np.array(vals[1:4])
        q = np.array(vals[4:8])           # (w, x, y, z) as printed; convert to JPL (x, y, z, w)
        q_jpl = np.array([q[1], q[2], q[3], q[0]])
        self.pos = p
        self.log.append((t, init, p.copy(), q_jpl.copy()))
        return init, p, q_jpl

    def set_align_once(self, q_jpl, yaw_fc_enu_math: float):
        """Fix the one-time alignment from the first initialised state (FC yaw, ENU math convention)."""
        if self.align is None:
            yaw_ov = yaw_of_body(r_gtoi_from_jpl(q_jpl))
            self.align = yaw_fc_enu_math - yaw_ov
        return self.align

    def displacement_enu(self, p_prev, p_cur):
        """ENU displacement (dE, dN) from two OpenVINS positions, with the fixed alignment."""
        a = self.align
        d = np.array(p_cur[:2]) - np.array(p_prev[:2])
        c, s = math.cos(a), math.sin(a)
        return c * d[0] - s * d[1], s * d[0] + c * d[1]

    def close(self):
        try:
            self.p.stdin.write(b"Q\n")
            self.p.stdin.flush()
        except Exception:  # noqa: BLE001
            pass
        self.p.wait(timeout=30)

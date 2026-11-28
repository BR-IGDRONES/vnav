"""Independent heading for the VIO (Session 2, A5 option A). The FC yaw is NOT used as the reference while a VPS heading
is held. It is used only as the initial value and as the fallback after a long period without a VPS heading.

Sign convention (measured offline with a world render at a known yaw error): a VPS match between the rectified query and
the north-up map returns a rotation rotation_deg with  heading_true = heading_fc + rotation_deg.

Between VPS headings the held heading is propagated with the gyro increment of each frame interval (the body yaw
increment, atan2(dR[1,0], dR[0,0])). Roll and pitch always come from the FC attitude (tilt is not affected by the
yaw reset that corrupted the VIO direction in the flight log).
"""
from __future__ import annotations

import math

import numpy as np


def rz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def ry(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def rx(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def euler_zyx(R: np.ndarray):
    """(roll, pitch, yaw) of R = Rz(yaw) Ry(pitch) Rx(roll), radians."""
    pitch = math.asin(max(-1.0, min(1.0, -R[2, 0])))
    roll = math.atan2(R[2, 1], R[2, 2])
    yaw = math.atan2(R[1, 0], R[0, 0])
    return roll, pitch, yaw


def yaw_increment(dR: np.ndarray) -> float:
    """Body yaw increment of a body rotation increment (small tilt)."""
    return math.atan2(dR[1, 0], dR[0, 0])


class HeadingHold:
    """Held VIO heading. psi is None until initialised from the FC yaw."""

    FALLBACK_S = 10.0          # no VPS heading for this long: fall back to the FC yaw (never silently forever)

    def __init__(self):
        self.psi = None
        self.t_vps = None      # time of the last VPS heading
        self.t = None

    def init_from_fc(self, R_fc: np.ndarray, t: float) -> None:
        self.psi = euler_zyx(R_fc)[2]
        self.t = t

    def propagate(self, dR: np.ndarray, t: float) -> None:
        if self.psi is not None:
            self.psi += yaw_increment(dR)
        self.t = t

    def update_vps(self, heading_vps: float, t: float) -> None:
        """A VPS heading (absolute). It replaces the held heading: the VPS heading is the reference."""
        self.psi = heading_vps
        self.t_vps = t

    def fallback_check(self, R_fc: np.ndarray, t: float) -> None:
        """No VPS heading for FALLBACK_S: take the FC yaw again (the documented fallback)."""
        if self.t_vps is None or (t - self.t_vps) > self.FALLBACK_S:
            self.psi = euler_zyx(R_fc)[2]

    def reference(self, R_fc: np.ndarray) -> np.ndarray:
        """Reference attitude: FC roll and pitch, held heading. Used in place of the FC attitude for rectification."""
        roll, pitch, _ = euler_zyx(R_fc)
        return rz(self.psi) @ ry(pitch) @ rx(roll)

"""Geodesy and frames (v2). ONE conversion module, used everywhere (master guide 3.3).

Frames:
  WGS84   lat, lon in degrees, h in metres above the ellipsoid
  ECEF    x, y, z in metres (Earth-centred, Earth-fixed)
  ENU     east, north, up in metres about a fixed origin (take-off point)
  Rotation helpers (rot_x, rot_y, rot_z, matmul) are provided; a body-to-ENU rotation is NOT provided
  here until it is verified against the attitude convention (open item, Phase 2 frames).

Pure Python and math only. Unit-tested in tests/test_v2_frames.py. Parity with the v1 module
src/vnav_geo.py is checked in the same test file.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# WGS84 ellipsoid constants (exact values from the WGS84 definition)
A = 6378137.0
F = 1.0 / 298.257223563
E2 = F * (2.0 - F)


def geodetic_to_ecef(lat_deg: float, lon_deg: float, h: float = 0.0) -> tuple[float, float, float]:
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    n = A / math.sqrt(1.0 - E2 * math.sin(lat) ** 2)
    x = (n + h) * math.cos(lat) * math.cos(lon)
    y = (n + h) * math.cos(lat) * math.sin(lon)
    z = (n * (1.0 - E2) + h) * math.sin(lat)
    return x, y, z


def ecef_to_geodetic(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Iterative (Bowring-style) inverse. Converges to sub-millimetre in a few iterations."""
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1.0 - E2))
    h = 0.0
    for _ in range(10):
        n = A / math.sqrt(1.0 - E2 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - n
        lat_new = math.atan2(z, p * (1.0 - E2 * n / (n + h)))
        if abs(lat_new - lat) < 1e-13:
            lat = lat_new
            break
        lat = lat_new
    return math.degrees(lat), math.degrees(lon), h


@dataclass(frozen=True)
class LocalENU:
    """Local east-north-up frame about a fixed WGS84 origin."""
    lat0: float
    lon0: float
    h0: float = 0.0

    def __post_init__(self):
        x0, y0, z0 = geodetic_to_ecef(self.lat0, self.lon0, self.h0)
        lat = math.radians(self.lat0)
        lon = math.radians(self.lon0)
        # rows of the ECEF -> ENU rotation matrix
        r = [
            (-math.sin(lon), math.cos(lon), 0.0),
            (-math.sin(lat) * math.cos(lon), -math.sin(lat) * math.sin(lon), math.cos(lat)),
            (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)),
        ]
        object.__setattr__(self, "_o", (x0, y0, z0))
        object.__setattr__(self, "_r", r)

    def to_enu(self, lat: float, lon: float, h: float = 0.0) -> tuple[float, float, float]:
        x, y, z = geodetic_to_ecef(lat, lon, h)
        dx = x - self._o[0]
        dy = y - self._o[1]
        dz = z - self._o[2]
        r = self._r
        return (r[0][0] * dx + r[0][1] * dy + r[0][2] * dz,
                r[1][0] * dx + r[1][1] * dy + r[1][2] * dz,
                r[2][0] * dx + r[2][1] * dy + r[2][2] * dz)

    def to_geodetic(self, e: float, n: float, u: float = 0.0) -> tuple[float, float, float]:
        r = self._r
        # ENU -> ECEF is the transpose of the rotation
        dx = r[0][0] * e + r[1][0] * n + r[2][0] * u
        dy = r[0][1] * e + r[1][1] * n + r[2][1] * u
        dz = r[0][2] * e + r[1][2] * n + r[2][2] * u
        return ecef_to_geodetic(self._o[0] + dx, self._o[1] + dy, self._o[2] + dz)


def rot_z(yaw_rad: float) -> list[list[float]]:
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def rot_y(pitch_rad: float) -> list[list[float]]:
    c, s = math.cos(pitch_rad), math.sin(pitch_rad)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]


def rot_x(roll_rad: float) -> list[list[float]]:
    c, s = math.cos(roll_rad), math.sin(roll_rad)
    return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]


def matmul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def wrap_deg(deg: float) -> float:
    """Wrap an angle to [-180, 180)."""
    return (deg + 180.0) % 360.0 - 180.0

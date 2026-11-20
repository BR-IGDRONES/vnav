"""
WGS84 <-> ECEF <-> local ENU conversions. The ONE conversion library (Master Guide 3.3).
Every module that needs lat/lon <-> metres uses this file. Pure Python + math (no dependencies).

Conventions:
  lat, lon in degrees (WGS84), h in metres above the ellipsoid.
  ECEF: X towards lat 0 / lon 0, Y towards lon 90E, Z towards the north pole.
  ENU: east, north, up in metres about a fixed origin (for us: the takeoff point).
"""
import math

A = 6378137.0                 # WGS84 semi-major axis, m
F = 1.0 / 298.257223563       # flattening
B = A * (1.0 - F)             # semi-minor axis, m
E2 = F * (2.0 - F)            # first eccentricity squared


def geodetic_to_ecef(lat_deg, lon_deg, h=0.0):
    lat = math.radians(lat_deg); lon = math.radians(lon_deg)
    sl, cl = math.sin(lat), math.cos(lat)
    n = A / math.sqrt(1.0 - E2 * sl * sl)          # prime vertical radius
    x = (n + h) * cl * math.cos(lon)
    y = (n + h) * cl * math.sin(lon)
    z = (n * (1.0 - E2) + h) * sl
    return x, y, z


def ecef_to_geodetic(x, y, z):
    """Bowring's method refined by iteration (sub-millimetre for points near the surface)."""
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1.0 - E2))
    for _ in range(10):
        sl = math.sin(lat)
        n = A / math.sqrt(1.0 - E2 * sl * sl)
        h = p / math.cos(lat) - n
        new_lat = math.atan2(z, p * (1.0 - E2 * n / (n + h)))
        if abs(new_lat - lat) < 1e-14:
            lat = new_lat
            break
        lat = new_lat
    sl = math.sin(lat)
    n = A / math.sqrt(1.0 - E2 * sl * sl)
    h = p / math.cos(lat) - n if abs(math.cos(lat)) > 1e-9 else abs(z) / abs(sl) - n * (1.0 - E2)
    return math.degrees(lat), math.degrees(lon), h


class LocalENU:
    """Local east-north-up frame about a fixed origin (lat0, lon0, h0)."""

    def __init__(self, lat0_deg, lon0_deg, h0=0.0):
        self.lat0, self.lon0, self.h0 = float(lat0_deg), float(lon0_deg), float(h0)
        self._o = geodetic_to_ecef(self.lat0, self.lon0, self.h0)
        lat = math.radians(self.lat0); lon = math.radians(self.lon0)
        sl, cl, so, co = math.sin(lat), math.cos(lat), math.sin(lon), math.cos(lon)
        # rows: east, north, up (ECEF -> ENU)
        self._R = (
            (-so, co, 0.0),
            (-sl * co, -sl * so, cl),
            (cl * co, cl * so, sl),
        )

    def from_geodetic(self, lat_deg, lon_deg, h=0.0):
        x, y, z = geodetic_to_ecef(lat_deg, lon_deg, h)
        dx, dy, dz = x - self._o[0], y - self._o[1], z - self._o[2]
        R = self._R
        return (R[0][0] * dx + R[0][1] * dy + R[0][2] * dz,
                R[1][0] * dx + R[1][1] * dy + R[1][2] * dz,
                R[2][0] * dx + R[2][1] * dy + R[2][2] * dz)

    def to_geodetic(self, e, n, u=0.0):
        R = self._R
        # ENU -> ECEF is the transpose of R
        dx = R[0][0] * e + R[1][0] * n + R[2][0] * u
        dy = R[0][1] * e + R[1][1] * n + R[2][1] * u
        dz = R[0][2] * e + R[1][2] * n + R[2][2] * u
        return ecef_to_geodetic(self._o[0] + dx, self._o[1] + dy, self._o[2] + dz)

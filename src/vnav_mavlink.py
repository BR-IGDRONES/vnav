"""
Module F: MAVLink GPS_INPUT (Master Guide Module F). Messages are built with pymavlink (venv).

Mapping from Module G health (Master Guide Module F rules):
  GOOD      -> fix_type 3 (3D) with the filter's real accuracy (sigma)
  DEGRADED  -> fix_type 3 with the larger real accuracy (sigma). Never a fixed "perfect" value
  LOST / UNRECOVERED / COMPANION_DOWN -> fix_type 0 (no fix), so the EKF stops trusting the stream
Accuracy fields come from the filter covariance. Velocity comes from the VIO/filter, with its own accuracy.
Frames: lat/lon WGS84 (vnav_geo). The message states its frame in the log, not in the packet.
"""
import os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/.venv/lib/python3.12/site-packages"))
from pymavlink import mavutil

GPS_INPUT_HZ = 5.0          # Master Guide: 5-10 Hz
NO_FIX = 0
# GPS_INPUT_IGNORE_FLAG_ALT 1, _HORIZONTAL 2, _VEL_HORIZ 8, _VEL_VERT 16, _SPEED_ACCURACY 32, _HORIZONTAL_ACCURACY 64, _VERTICAL_ACCURACY 128
IGNORE_ALL_NO_FIX = 1 | 2 | 8 | 16 | 32 | 64 | 128


IGNORE_VERTICAL = 16   # VEL_VERT only. Altitude is always sent: AHRS home needs it (SITL: "waiting for home" otherwise)


def build_gps_input(mav, t_usec, lat_deg, lon_deg, alt_m, sigma_h_m, sigma_v_m, ve, vn, vd_, health, satellites, gps_week=0, gps_ms=0, ignore_vertical=False, speed_acc_mps=None):
    """Returns a pymavlink GPS_INPUT message object (MAVLink 2).
    ignore_vertical=True marks vertical velocity as ignored (EKF height from baro). Altitude is still sent.
    speed_acc_mps is the VELOCITY accuracy (speed_accuracy field). Defaults to the horizontal position accuracy only if not given."""
    if health in ("LOST", "UNRECOVERED", "COMPANION_DOWN") or lat_deg is None:
        fix = NO_FIX; lat = 0; lon = 0; alt = 0.0; sh = 99.0; sv = 99.0; vel = (0.0, 0.0, 0.0)
        hdop = 99.0; vdop = 99.0
    else:
        fix = 3
        lat = int(round(lat_deg * 1e7)); lon = int(round(lon_deg * 1e7)); alt = float(alt_m)
        sh = float(max(sigma_h_m, 0.01)); sv = float(max(sigma_v_m, 0.01)); vel = (vn, ve, vd_)
        hdop = min(99.0, sh / 1.0); vdop = min(99.0, sv / 1.0)
    return mav.gps_input_encode(
        time_usec=int(t_usec), gps_id=0,
        ignore_flags=(IGNORE_ALL_NO_FIX if fix != 3 else (IGNORE_VERTICAL if ignore_vertical else 0)),   # MAVLink GPS_INPUT_IGNORE_FLAG_* bits
        time_week_ms=int(gps_ms), time_week=int(gps_week),
        fix_type=fix, lat=lat, lon=lon, alt=alt, hdop=hdop, vdop=vdop,
        vn=float(vel[0]), ve=float(vel[1]), vd=float(vel[2]),
        speed_accuracy=float((speed_acc_mps if speed_acc_mps is not None else sh) if fix == 3 else 99.0), horiz_accuracy=float(sh), vert_accuracy=float(sv),
        satellites_visible=int(satellites) if fix == 3 else 0,
    )


def make_mav():
    """A pymavlink MAVLink 2 encoder with no connection (encode only)."""
    m = mavutil.mavlink.MAVLink(None, srcSystem=255, srcComponent=190)
    m.robust_parsing = False
    m.protocol_marker = 2
    return m

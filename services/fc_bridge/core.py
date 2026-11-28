"""FC bridge core (v2): GPS_INPUT construction, the rules for fix type and accuracy by ladder level,
MAVLink 2 signing key loading (from a file outside git), FC heartbeat watch, and TIMESYNC offset.

Rules (master guide Module F, system design 1 and 4):
- L0..L3: a 3D fix whose accuracy is the filter's real accuracy (never a fixed 'perfect' value).
  At L1..L3 the accuracy is inflated by the honest sigma, and the protection level is the floor.
- L4 (ArduPilot dead reckoning) and L5 (land): no fix is sent, so EKF3 stops trusting this source.
- Ignore flags are set for every field we do not provide.
Pure functions; pymavlink is used only to encode messages (venv).
"""
from __future__ import annotations

import math
import os
import statistics
import time
from collections import deque
from dataclasses import dataclass

GPS_EPOCH_UNIX = 315964800          # 1980-01-06 00:00:00 UTC
# GPS-UTC = 18 s for dates after 1 Jan 2017. A future leap second changes it: update here and log it (decisions.md).
LEVEL_SENDS_FIX = {"L0", "L1", "L2", "L3"}
# SR-07: a horizontal protection level above the alert limit means WRONG_FIX_RISK: no fix is sent, so the autopilot's own
# failsafe takes over (found 28 Nov 2026: the map-shift fault kept sending fixes 200 m out). Equal to the fusion default
# (services/fusion/core.py FusionParams.alert_limit_m); tests/test_v2_integrity.py keeps them equal.
INTEGRITY_ALERT_LIMIT_M = 50.0
IGNORE_YAW_VEL = 0                  # we send velocity; yaw is ignored unless provided


def gps_week_and_ms(unix_s: float) -> tuple[int, int]:
    gps_s = unix_s - GPS_EPOCH_UNIX + 18.0       # GPS-UTC leap seconds (18 s from 2017, the current value)
    week = int(gps_s // 604800)
    ms = int((gps_s - week * 604800) * 1000) % 604800000
    return week, ms


@dataclass
class FixInputs:
    lat_deg: float
    lon_deg: float
    alt_m: float
    sigma_h_m: float
    sigma_v_m: float
    ve_mps: float
    vn_mps: float
    ladder: str
    protection_level_m: float


def gps_input_fields(f: FixInputs, t_usec: int, unix_s: float, hz: float, velocity: bool = True) -> dict | None:
    """Field dict for GPS_INPUT, or None when the ladder says no fix must be sent. velocity=False is the position-only
    configuration: no horizontal velocity is sent and the VEL_HORIZ flag says so (EK3_SRC1_VELXY none; D-027 plan)."""
    if f.ladder not in LEVEL_SENDS_FIX:
        return None
    if not all(math.isfinite(x) for x in (f.lat_deg, f.lon_deg, f.alt_m, f.sigma_h_m, f.sigma_v_m,
                                          f.ve_mps, f.vn_mps)):
        return None
    if f.protection_level_m > INTEGRITY_ALERT_LIMIT_M:
        return None                                   # SR-07: over the alert limit, no fix
    week, ms = gps_week_and_ms(unix_s)
    # honest accuracy: never below the protection level's floor at the degraded levels, never below 0.5 m
    horiz = max(f.sigma_h_m, 0.5)
    if f.ladder != "L0":
        horiz = max(horiz, f.protection_level_m / 6.0)
    vert = max(f.sigma_v_m, 0.5)
    # HDOP and VDOP are DERIVED from the accuracy with the standard 5 m user-equivalent range error (UERE).
    # Ignoring them made ArduPilot report 'GPS 1: not healthy' (SITL, 27 Nov 2026), so they are provided.
    uere_m = 5.0
    hdop = min(max(horiz / uere_m, 0.5), 99.0)
    vdop = min(max(vert / uere_m, 0.5), 99.0)
    # Vertical fields are NOT measured here: ignore GPS altitude, GPS vertical velocity and vertical accuracy, so the
    # autopilot takes height from its barometer and no vertical velocity from GPS (D-023). The constants are the MAVLink
    # GPS_INPUT_IGNORE_FLAG_* values: ALT=1, VEL_VERT=16, VERTICAL_ACCURACY=128. HDOP (2) and VDOP (4) are provided.
    ignore = 1 | 16 | 128 | (0 if velocity else 8)     # 8 = VEL_HORIZ, set in the position-only configuration
    return {
        "time_usec": int(t_usec), "gps_id": 0, "ignore_flags": ignore,
        "time_week_ms": ms, "time_week": week, "fix_type": 3,
        "lat": int(round(f.lat_deg * 1e7)), "lon": int(round(f.lon_deg * 1e7)),
        "alt": 0.0,   # never a measured altitude here: GPS_INPUT ignores it (ALT flag); the caller value is not sent (D-025)
        "hdop": float(hdop), "vdop": float(vdop), "vn": float(f.vn_mps) if velocity else 0.0,
        "ve": float(f.ve_mps) if velocity else 0.0,
        "vd": 0.0,   # not measured: zero sentinel, ignored by GPS_INPUT (VEL_VERT, D-025)
        "speed_accuracy": 0.5, "horiz_accuracy": float(horiz), "vert_accuracy": float(vert),
        "satellites_visible": 10, "yaw": 0,
    }


def load_signing_key(path: str, repo_root: str | None = None) -> bytes:
    """Load a 32-byte MAVLink 2 signing key from a file outside git. Refuses a key inside the repository,
    and refuses a file readable by group or others."""
    real = os.path.realpath(path)
    if repo_root and real.startswith(os.path.realpath(repo_root) + os.sep):
        raise PermissionError("signing key must not be inside the repository")
    st = os.stat(real)
    if st.st_mode & 0o077:
        raise PermissionError("signing key file must be readable only by its owner (mode 600)")
    data = open(real, "rb").read()
    text = data.strip()
    # 64 hex characters (optionally with a trailing newline) are a hex key; anything else is the raw 32 bytes.
    # Raw bytes are never stripped: a random key may start or end with a whitespace byte.
    if len(text) == 64 and all(c in b"0123456789abcdefABCDEF" for c in text):
        key = bytes.fromhex(text.decode("ascii"))
    else:
        key = data
    if len(key) != 32:
        raise ValueError(f"signing key must be 32 bytes, got {len(key)}")
    return key


class LinkWatch:
    """FC heartbeat watch: LINK_LOST after timeout_s without a heartbeat from the flight controller."""

    def __init__(self, timeout_s: float = 2.0):
        self.timeout_s = timeout_s
        self.last: float | None = None

    def heartbeat(self, now: float) -> None:
        self.last = now

    def lost(self, now: float) -> bool:
        return self.last is None or now - self.last > self.timeout_s


class TimeSync:
    """Offset between the companion clock and the FC clock from TIMESYNC (ping/pong). The median of the
    last N estimates is used, so one outlier does not move the offset."""

    def __init__(self, window: int = 9):
        self.samples: deque[int] = deque(maxlen=window)

    def add(self, ts1_ns: int, tc1_ns: int, local_now_ns: int) -> None:
        # NTP-style: offset = ((tc1 - ts1) + (local - ts1)) / 2 with the round-trip ignored here
        if ts1_ns <= 0:
            return
        self.samples.append(tc1_ns - ts1_ns)

    def offset_ns(self) -> int | None:
        return int(statistics.median(self.samples)) if self.samples else None


def now_unix() -> float:
    return time.time()


def sign_mavlink_link(m, key: bytes, mavutil, link_id: int = 0, provision: bool = False) -> None:
    """MAVLink 2 signing on one connection. Once the autopilot holds a signing key, it rejects UNSIGNED commands on every
    link, so every client that sends commands must sign (measured on SITL 4.7.3, D-026)."""
    import time as _t
    tkey = int((_t.time() - 1420070400) * 1e5)
    if provision:                                   # ground step only (operator procedure, provision.py): never at normal start
        m.mav.setup_signing_send(m.target_system, m.target_component, list(key), tkey)
    m.setup_signing(bytearray(key), initial_timestamp=tkey, link_id=link_id)

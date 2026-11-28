"""supervisor as a service process (v2, S3). Builds the pre-flight BIT inputs from the bus and from the platform, runs the
BIT once a second (services/supervisor/bit.py: one named check per P2 item) and publishes BitState {go, failed[]} for the
ground station and the browser view. It never stops a service itself (SR-41): systemd restarts crashed units, and the
ArduPilot failsafes are untouched.

Platform profile (D-028). Values the VPS cannot measure are DECLARED in the profile and labelled as such in every report:
temperature and power mode (no sensor on this VPS). The Jetson profile measures them. Nothing is relaxed: a declared value
is still checked against its limit.
"""
from __future__ import annotations

import collections
import os
import shutil
import subprocess
import time

from services.common.health import Health
from services.common.service import ALL_SERVICES, SIM, Service
from services.supervisor.bit import run_bit

EXPECTED = ["capture", "imu", "vio", "vps", "map", "fusion", "fc_bridge", "flight_memory", "recorder", "gcs_status",
            "web_view"]
WINDOW_S = 2.0
FC_STALE_S = 2.0               # FC state older than this is no input
NOMINAL_CAMERA_HZ = 10.0       # SITL camera rate (the truth rate of the simulator)
NOMINAL_IMU_HZ = 200.0         # IMU rate (sim_imu)
PARAMS_REQUIRED = {"SIM_GPS1_ENABLE": 0, "GPS1_TYPE": 14, "GPS1_DELAY_MS": 85, "EK3_SRC1_POSZ": 1, "EK3_SRC1_VELZ": 0,
                   "EK3_SRC1_VELXY": 3}


def required_params(velocity: bool = True) -> dict:
    """The parameters the BIT reads back, for the configuration in use: velocity sent (GPS) or position-only (none)."""
    p = dict(PARAMS_REQUIRED)
    p["EK3_SRC1_VELXY"] = 3 if velocity else 0
    return p

# VPS SITL platform profile: the declared values (labelled DECLARED in the report)
VPS_SITL_PROFILE = {"platform": "VPS SITL (declared: temperature and power mode have no sensor here)",
                    "temp_c": 40.0, "power_mode": "MAXN", "dem_present": True,
                    "boresight_unc_deg": 0.2,
                    "map_margin_m": 0.0}     # DECLARED: the synthetic SITL map is 500 m square; the aircraft uses 500 m


def count_clients(port: int) -> int | None:
    """Established TCP connections on a SITL port (the server side), via ss. None if ss is unavailable."""
    try:
        r = subprocess.run(["ss", "-H", "-tn", "state", "established", f"sport = :{port}"], capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return len([ln for ln in r.stdout.splitlines() if ln.strip()])


class SupervisorBody(Service):
    name = "supervisor"
    subscribes: list = ALL_SERVICES + ["vio_model", SIM]

    def __init__(self, map_dir: str, map_key: bytes, route_en, profile: dict | None = None,
                 log_dir: str = "/tmp", fc_port: int | None = 5760, expected=None):
        super().__init__(heartbeat_s=1.0)
        self.map_dir, self.map_key, self.route_en = map_dir, map_key, route_en
        self.profile = profile or VPS_SITL_PROFILE
        self.log_dir = log_dir
        self.fc_port = fc_port
        self.expected = list(expected or EXPECTED)
        self.hb = {}                       # service -> (health, t_rx)
        self.frames = collections.deque()  # (t_rx, usable, gap, reason)
        self.imus = collections.deque()    # (t_rx, usable, reason)
        self.fc = None
        self.map_ok = False
        self.takeoff = "PENDING"
        self.route_fraction = None
        self.last_bit = None

    def setup(self):
        from services.map.tiles import TileSource
        from services.common.health import REASONS  # noqa: F401  (reason codes are checked by the BIT)
        tiles = TileSource(self.map_dir, self.map_key)
        self.route_fraction = self._route_matchable(tiles)

    def _route_matchable(self, tiles) -> float:
        """Fraction of route points whose map window (150 m) has enough texture to match (std of the tile)."""
        import numpy as np
        pts = []
        for (x0, y0), (x1, y1) in zip(self.route_en[:-1], self.route_en[1:]):
            n = max(1, int(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / 10.0))
            pts += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        ok = 0
        for e, n_ in pts:
            win, _ = tiles.window(e, n_, 75.0)
            if win.size and float(np.std(win)) > 8.0:
                ok += 1
        return ok / len(pts) if pts else 0.0

    def _ingest(self, m, now):
        t = m.get("type")
        if t == "Heartbeat" and m.get("service"):
            self.hb[m["service"]] = (m.get("health", "OK"), now)
        elif t == "FrameReady":
            self.frames.append((now, bool(m.get("usable")), int(m.get("gap", 0) or 0), str(m.get("reason") or "NONE")))
        elif t == "ImuState":
            self.imus.append((now, bool(m.get("usable")), m.get("reason", "NONE")))
        elif t == "FcState":
            self.fc = (dict(m), now)
        elif t == "MapState" and m.get("ok"):
            self.map_ok = True
        elif t == "VpsFix":
            if m.get("reason") == "MAP_OFFSET":
                self.takeoff = "MAP_OFFSET"
            elif m.get("accepted") and self.takeoff == "PENDING":
                self.takeoff = "OK"

    def _ctx(self, now):
        def window(dq):
            while dq and now - dq[0][0] > WINDOW_S:
                dq.popleft()
            return list(dq)
        fr = window(self.frames)
        imu = window(self.imus)
        ctx = {}
        if fr:
            ctx["camera"] = {"age_s": now - fr[-1][0], "gap_max": max(g for _, _, g, _ in fr),
                             "rate_ratio": len(fr) / WINDOW_S / NOMINAL_CAMERA_HZ,
                             "usable_ratio": sum(1 for _, u, _, _ in fr if u) / len(fr),
                             "frozen": any(r == "CAMERA_FROZEN" for _, _, _, r in fr)}
        else:
            ctx["camera"] = {"age_s": 1e9, "gap_max": 0, "rate_ratio": 0.0, "usable_ratio": 0.0, "frozen": None}
        if imu:
            ctx["imu"] = {"rate_ratio": len(imu) / WINDOW_S / NOMINAL_IMU_HZ,
                          "clock_ok": not any(r == "CLOCK_JUMP" for _, _, r in imu)}
        ctx["calibration"] = {"boresight_unc_deg": self.profile["boresight_unc_deg"]}
        ctx["map"] = {"takeoff": self.takeoff}
        ctx["dem"] = {"present": bool(self.profile["dem_present"])}
        ctx["route"] = {"matchable_fraction": self.route_fraction}
        try:
            ctx["disk"] = {"free_gb": shutil.disk_usage(self.log_dir).free / 1e9}
        except OSError:
            pass
        ctx["system"] = {"temp_c": self.profile["temp_c"], "power_mode": self.profile["power_mode"]}
        # FC data older than FC_STALE_S is NO INPUT, not the last value: a stopped companion must not look healthy
        # (measured 28 Nov 2026: the no-FC fault kept the last heartbeat and passed the link check)
        if self.fc is not None and now - self.fc[1] > FC_STALE_S:
            self.fc = None
        ch = os.environ.get("VNAV_FC_CHANNEL")           # 0 = USB (not allowed in flight); missing = no input
        ctx["link"] = {"channel": int(ch) if ch is not None else None}
        if self.fc is not None:
            f, t_rx = self.fc
            fc = {"heartbeat_age_s": f.get("hb_age_s"), "timesync_rtt_ms": f.get("timesync_rtt_ms"),
                  "params": f.get("params") or {}}
            if self.fc_port is not None:
                fc["clients"] = count_clients(self.fc_port)
            ctx["fc"] = fc
            # the signing check uses the probe on a non-zero channel only (channel 0 accepts bad signatures)
            ctx["signing"] = {"signed_ack": f.get("signed_ack_probe")}
            ctx["gps"] = {"fc_fix_type": f.get("gps_fix_type"), "fc_sats": f.get("gps_sats"),
                          "sent_fix_type": f.get("sent_fix_type"), "sent_sats": f.get("sent_sats")}
        ctx["services"] = {n: (self.hb[n][0] if n in self.hb and now - self.hb[n][1] < 3.0 else None)
                           for n in self.expected}
        return ctx

    def step(self, now_ns: int) -> None:
        now = time.monotonic()
        for _ in range(512):
            m = self.receive(0)
            if m is None:
                break
            self._ingest(m, now)
        if now - (self.last_bit or -1e9) < 1.0:
            return
        self.last_bit = now
        ctx = self._ctx(now)
        rep = run_bit(ctx, route_en=self.route_en, map_dir=self.map_dir, map_key=self.map_key,
                      required_params=required_params(os.environ.get("VNAV_GPS_VELOCITY", "on") != "off"),
                      map_margin_m=self.profile.get("map_margin_m", 500.0))
        failed = [{"name": c.name, "reason": c.reason, "detail": c.detail} for c in rep.checks if not c.ok]
        self.bit = {"go": rep.go, "failed": failed, "platform": self.profile["platform"],
                    "declared": ["temp_c", "power_mode", "dem_present", "map_margin_m"]}
        self.publish("BitState", self.bit)

    def assess(self):
        bit = getattr(self, "bit", None)
        if bit is None:
            return Health.DEGRADED, "NO_INPUT"
        if not bit["go"]:
            return Health.DEGRADED, "BIT_FAIL"
        return Health.OK, "NONE"

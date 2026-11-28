"""fc_bridge as a service process (v2, D-026). It is the ONLY process that owns the flight-controller MAVLink link
(SITL port 1 on the VPS; the serial link on the Jetson). Two jobs:
  1. GPS_INPUT: sends the fusion output (FusedState.gps, built by the validated pipeline) at the GPS rate, signed. A stale
     FusedState (no update for stale_s) stops GPS_INPUT, so the autopilot never sees an old position as current. A
     FusedState with gps None (ladder L4/L5: no fix) sends nothing.
  2. FC-side data: publishes FcState on the flight bus (armed, mode, landed state, AGL as the FC reports it, time since
     boot). Nothing from the simulator's truth is read here.
The link is injected: a MavLink wrapper in production (see make_mavlink_link), a fake in tests.
"""
from __future__ import annotations

import os
import time

from services.common.health import Health
from services.common.service import Service
from services.fc_bridge.core import gps_week_and_ms

FC_STATE_PERIOD_S = 0.1


class FcBridgeBody(Service):
    name = "fc_bridge"
    subscribes: list = ["fusion"]

    def __init__(self, link, rate_hz: float = 5.0, stale_s: float = 1.0):
        super().__init__()
        self.link = link
        self.period = 1.0 / rate_hz
        self.stale_s = stale_s
        self.latest = None                 # FusedState message
        self.latest_rx: float | None = None
        self.last_send = -1e9
        self.last_fc_pub = -1e9
        self.sent = 0
        self.suppressed = 0
        self.fc = {"armed": False, "mode": None, "landed": None, "agl_m": None, "t_boot_s": None}

    def _pump_fc(self, now: float) -> None:
        for kind, msg in self.link.pump():
            if kind == "HEARTBEAT":
                self.fc["armed"], self.fc["mode"] = msg["armed"], msg["mode"]
            elif kind == "EXTENDED_SYS_STATE":
                self.fc["landed"] = msg["landed"]
            elif kind == "GPS_RAW_INT":
                self.fc["gps_fix_type"] = msg["fix_type"]
                self.fc["gps_sats"] = msg["sats"]
                self.fc["gps_eph_cm"] = msg["eph_cm"]
            elif kind == "GLOBAL_POSITION_INT":
                self.fc["t_boot_s"] = msg["t_boot_s"]
                self.fc["agl_m"] = msg["agl_m"]
        if self.fc["t_boot_s"] is not None and now - self.last_fc_pub >= FC_STATE_PERIOD_S:
            self.last_fc_pub = now
            self.publish("FcState", dict(self.fc, t_s=self.fc["t_boot_s"], gps_sent=self.sent,
                                         gps_suppressed=self.suppressed))

    def step(self, now_ns: int) -> None:
        now = time.monotonic()
        self._pump_fc(now)
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "FusedState":
                self.latest = m
                self.latest_rx = now
        if self.latest is None or now - self.latest_rx > self.stale_s:
            return                                   # no fresh estimate: send nothing
        if now - self.last_send < self.period:
            return
        self.last_send = now
        gps = self.latest.get("gps")
        if gps is None:
            self.suppressed += 1
            return
        d = dict(gps)
        week, ms = gps_week_and_ms(time.time())
        d["time_week"], d["time_week_ms"] = week, ms
        d["time_usec"] = int(time.time() * 1e6)     # GPS_INPUT time is UNIX epoch (MAVLink spec); week/ms from the same clock
        self.link.gps_input_send(**d)
        self.sent += 1

    def assess(self):
        if self.fc["t_boot_s"] is None:
            return Health.DEGRADED, "LINK_LOST"
        if self.latest is None or time.monotonic() - (self.latest_rx or 0) > self.stale_s:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


class MavLinkFc:
    """The real link: pymavlink on one serial/TCP endpoint, MAVLink 2 signed. pump() returns the messages this bridge
    needs as (type, fields) pairs; gps_input_send() sends one signed GPS_INPUT."""

    def __init__(self, url: str, key: bytes, identity=None):
        from services.common.identity import FC_BRIDGE, resolve
        ident = identity or resolve(FC_BRIDGE)
        os.environ.setdefault("MAVLINK20", "1")
        os.environ.setdefault("MAVLINK_DIALECT", "ardupilotmega")
        from pymavlink import mavutil
        mavutil.set_dialect("ardupilotmega")
        self.mavutil = mavutil
        self.identity = ident
        if os.environ.get("VNAV_LANE_GUARD") == "1":          # SITL only: this session's lane (sim/v2/split/lanes.py)
            from sim.v2.split.lanes import assert_lane
            assert_lane(int(url.rsplit(":", 1)[1]))
        self.m = mavutil.mavlink_connection(url, source_system=ident.sysid, source_component=ident.compid)
        self.m.wait_heartbeat(timeout=30)
        from services.fc_bridge.core import sign_mavlink_link
        sign_mavlink_link(self.m, key, mavutil, link_id=ident.link_id)
        # the FC must stream what the bridge needs: GLOBAL_POSITION_INT (height and time base) 10 Hz, EXTENDED_SYS_STATE
        # (landed state) 2 Hz. HEARTBEAT streams by default. Message 511 = SET_MESSAGE_INTERVAL (microseconds).
        self._wanted = {33: 100000, 245: 500000, 24: 200000}   # 24 = GPS_RAW_INT: the autopilot view of GPS 1 (diagnostics)
        self._seen = set()
        self._last_req = -1e9
        time.sleep(2.0)                # SITL needs the new link to settle before it accepts requests
        self._request()

    def _request(self):
        """SITL drops the first stream request sent right after the heartbeat. Re-send until each message arrives."""
        for mid, period_us in self._wanted.items():
            if mid not in self._seen:
                self.m.mav.command_long_send(self.m.target_system, self.m.target_component, 511, 0, mid,
                                             period_us, 0, 0, 0, 0, 0)
        self._last_req = time.time()

    def pump(self, timeout: float = 0.0):
        out = []
        if time.time() - self._last_req >= 1.0 and len(self._seen) < len(self._wanted):
            self._request()
        end = time.time() + timeout
        while True:
            msg = self.m.recv_match(blocking=False)
            if msg is None:
                if time.time() >= end:
                    break
                time.sleep(0.001)
                continue
            t = msg.get_type()
            if t == "HEARTBEAT":
                out.append(("HEARTBEAT", {"armed": bool(msg.base_mode & 128), "mode": msg.custom_mode}))
            elif t == "EXTENDED_SYS_STATE":
                self._seen.add(245)
                out.append(("EXTENDED_SYS_STATE", {"landed": msg.landed_state}))
            elif t == "GPS_RAW_INT":
                self._seen.add(24)
                out.append(("GPS_RAW_INT", {"fix_type": msg.fix_type, "sats": msg.satellites_visible,
                                            "eph_cm": msg.eph, "vel_cms": msg.vel}))
            elif t == "GLOBAL_POSITION_INT":
                self._seen.add(33)
                out.append(("GLOBAL_POSITION_INT", {"t_boot_s": msg.time_boot_ms / 1000.0,
                                                    "agl_m": msg.relative_alt / 1000.0}))
        return out

    def gps_input_send(self, **fields):
        self.m.mav.gps_input_send(**fields)

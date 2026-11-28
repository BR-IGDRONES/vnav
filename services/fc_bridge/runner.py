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

import math
import os
import time

from services.common.health import Health
from services.common.service import Service
from services.fc_bridge.core import gps_week_and_ms

FC_STATE_PERIOD_S = 0.1
# the parameters the pre-flight BIT reads back from the autopilot (D-025, D-027)
PARAMS_REQUIRED = ("SIM_GPS1_ENABLE", "GPS1_TYPE", "GPS1_DELAY_MS", "EK3_SRC1_POSZ", "EK3_SRC1_VELZ", "EK3_SRC1_VELXY")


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
        self.fc = {"armed": False, "mode": None, "landed": None, "agl_m": None, "t_boot_s": None,
                   "hb_age_s": None, "signed_ack": None, "params": {}, "sent_fix_type": None, "sent_sats": None}
        self.hb_last = None
        self.last_timesync = -1e9
        self.timesync_pending: dict = {}
        self.last_ping = -1e9
        self.last_param_req = -1e9
        self.velocity = os.environ.get("VNAV_GPS_VELOCITY", "on") != "off"   # position-only configuration (D-027 plan)
        self.stop_flag = os.environ.get("VNAV_GPS_STOP_FLAG")   # SITL failsafe runs only: the GPS stream stops when it exists
        self.gps_enabled = True
        self.params_wanted = list(PARAMS_REQUIRED)

    def _pump_fc(self, now: float) -> None:
        for kind, msg in self.link.pump():
            if kind == "HEARTBEAT":
                self.fc["armed"], self.fc["mode"] = msg["armed"], msg["mode"]
                self.hb_last = now
            elif kind == "COMMAND_ACK" and msg["command"] == 520:
                self.fc["signed_ack"] = bool(msg["result"] == 0)      # the autopilot accepted our signed command
            elif kind == "PARAM_VALUE":
                self.fc["params"][msg["name"]] = msg["value"]
            elif kind == "TIMESYNC" and msg["ts1"] in self.timesync_pending:
                # round trip of our TIMESYNC request (the BIT check fc_time_sync; the clock offset is not measured, D-028)
                sent_ns = self.timesync_pending.pop(msg["ts1"])
                self.fc["timesync_rtt_ms"] = round((time.time_ns() - sent_ns) / 1e6, 3)
            elif kind == "EXTENDED_SYS_STATE":
                self.fc["landed"] = msg["landed"]
            elif kind == "GPS_RAW_INT":
                self.fc["gps_fix_type"] = msg["fix_type"]
                self.fc["gps_sats"] = msg["sats"]
                self.fc["gps_eph_cm"] = msg["eph_cm"]
            elif kind == "ATTITUDE":
                self.fc["roll_rad"], self.fc["pitch_rad"], self.fc["yaw_rad"] = msg["roll"], msg["pitch"], msg["yaw"]
            elif kind == "GLOBAL_POSITION_INT":
                self.fc["t_boot_s"] = msg["t_boot_s"]
                self.fc["agl_m"] = msg["agl_m"]
                self.fc["horiz_speed_mps"] = msg.get("horiz_speed_mps")  # the FC's horizontal velocity (SR-41); None if absent
        # signed command probe (REQUEST_AUTOPILOT_CAPABILITIES, 520) and parameter read-back, repeated until answered
        if now - self.last_timesync >= 2.0:
            ts1 = time.time_ns()
            self.timesync_pending = {ts1: ts1}
            self.link.timesync_request(ts1)
            self.last_timesync = now
        if now - self.last_ping >= 5.0 and self.fc["signed_ack"] is not True:
            self.link.signed_ping()
            self.last_ping = now
        if now - self.last_param_req >= 5.0 and any(n not in self.fc["params"] for n in PARAMS_REQUIRED):
            for n in PARAMS_REQUIRED:
                if n not in self.fc["params"]:
                    self.link.request_param(n)
            self.last_param_req = now
        if self.hb_last is not None:
            self.fc["hb_age_s"] = round(now - self.hb_last, 3)
        if self.stop_flag and os.path.exists(self.stop_flag) and self.gps_enabled:
            self.gps_enabled = False                               # SITL failsafe run: the GPS stream stops here
        # published every period, even with no FC data yet: the BIT must see a negative probe result (KEY_MISMATCH), not
        # silence (NO_INPUT). Fields the FC has not provided stay None.
        if now - self.last_fc_pub >= FC_STATE_PERIOD_S:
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
        if self.latest is None or now - self.latest_rx > self.stale_s or not self.gps_enabled:
            return                                   # no fresh estimate (or stream stopped): send nothing
        if now - self.last_send < self.period:
            return
        self.last_send = now
        gps = self.latest.get("gps")
        if gps is None:
            self.suppressed += 1
            return
        d = dict(gps)
        if not self.velocity:                         # position-only configuration (VNAV_GPS_VELOCITY=off)
            d["ve"] = d["vn"] = 0.0
            d["ignore_flags"] = int(d.get("ignore_flags", 0)) | 8     # VEL_HORIZ: the autopilot ignores horizontal velocity
        week, ms = gps_week_and_ms(time.time())
        d["time_week"], d["time_week_ms"] = week, ms
        d["time_usec"] = int(time.time() * 1e6)     # GPS_INPUT time is UNIX epoch (MAVLink spec); week/ms from the same clock
        self.link.gps_input_send(**d)
        self.sent += 1
        src_ns = self.latest.get("header", {}).get("t_publish_ns")
        if src_ns is not None:
            self.publish("GpsSent", {"seq": self.sent, "src_ns": int(src_ns), "send_ns": time.monotonic_ns()})
        self.fc["sent_fix_type"], self.fc["sent_sats"] = d.get("fix_type"), d.get("satellites_visible")

    def assess(self):
        if self.fc["t_boot_s"] is None:
            return Health.DEGRADED, "LINK_LOST"
        if self.latest is None or time.monotonic() - (self.latest_rx or 0) > self.stale_s:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


def signing_probe(url: str, key: bytes, timeout_s: float = 20.0) -> bool:
    """True if the autopilot acknowledges a command signed with our key on this link. Use a NON-ZERO channel: channel 0
    accepts bad signatures in 4.7.3, so an ack there proves nothing about the key."""
    from services.common.identity import PROBE
    link = MavLinkFc(url, key, identity=PROBE)
    end = time.time() + timeout_s
    last = -1e9
    try:
        while time.time() < end:
            if time.time() - last >= 2.0:
                link.signed_ping()
                last = time.time()
            for kind, msg in link.pump(0.05):
                if kind == "COMMAND_ACK" and msg["command"] == 520:
                    return msg["result"] == 0
        return False
    finally:
        link.m.close()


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
        if os.environ.get("VNAV_MEMORY_FIX", "0") == "1":
            self._wanted[30] = 100000                          # 30 = ATTITUDE at 10 Hz: the A7 memory rectification (optional)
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
            # short blocking reads: a non-blocking read missed the rare replies (COMMAND_ACK, PARAM_VALUE, TIMESYNC) on the
            # flight link (measured on SITL 4.7.3, 28 Nov 2026)
            msg = self.m.recv_match(blocking=True, timeout=0.002)
            if msg is None:
                if time.time() >= end:
                    break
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
            elif t == "ATTITUDE":
                self._seen.add(30)
                out.append(("ATTITUDE", {"roll": msg.roll, "pitch": msg.pitch, "yaw": msg.yaw}))
            elif t == "GLOBAL_POSITION_INT":
                self._seen.add(33)
                out.append(("GLOBAL_POSITION_INT", {"t_boot_s": msg.time_boot_ms / 1000.0,
                                                    "agl_m": msg.relative_alt / 1000.0,
                                                    "horiz_speed_mps": math.hypot(msg.vx, msg.vy) / 100.0}))
            elif t == "COMMAND_ACK":
                out.append(("COMMAND_ACK", {"command": msg.command, "result": msg.result}))
            elif t == "PARAM_VALUE":
                out.append(("PARAM_VALUE", {"name": msg.param_id.rstrip("\x00"), "value": msg.param_value}))
            elif t == "TIMESYNC" and msg.tc1 != 0:
                # the autopilot's answer to our request carries its own time in tc1 and echoes our ts1
                out.append(("TIMESYNC", {"ts1": msg.ts1, "tc1": msg.tc1}))
        return out

    def gps_input_send(self, **fields):
        self.m.mav.gps_input_send(**fields)

    def signed_ping(self):
        """A signed command the autopilot must acknowledge if it holds the expected key (BIT: signing_key). On channel 0 the
        autopilot also accepts bad signatures (4.7.3 accept_unsigned_callback): on the aircraft the check runs on a
        non-zero channel. Recorded in docs/system_design_v2.md (security)."""
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, 520, 0, 1, 0, 0, 0, 0, 0, 0)

    def timesync_request(self, ts1_ns: int):
        """TIMESYNC request: tc1 = 0 asks the autopilot to answer with its own time, echoing ts1."""
        self.m.mav.timesync_send(0, ts1_ns)

    def request_param(self, name: str):
        self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)

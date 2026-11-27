#!/usr/bin/env python3
"""Closed-loop v2 run against ArduCopter 4.7.3 SITL (SITL ONLY; never a real flight controller).

Loop (per tick, sim time = SITL SYSTEM_TIME, see docs/decisions.md D-002):
  truth (SITL GLOBAL_POSITION_INT) -> render camera view (synthetic world, honest differences)
  -> VIO (interim flow) and VPS (SIFT, verified fixes only) -> Pipeline (fusion, ladder, integrity)
  -> GPS_INPUT (MAVLink 2 signed, fix or no fix by ladder level) -> SITL EKF.
Every input and output is recorded to JSONL for deterministic replay (sim/v2/replay.py).

Modes:  nominal  : takeoff, route, land.   failsafe : nominal, then GPS_INPUT stops after --stop-after s;
        the expected behaviour is an EKF failsafe LAND (demo-v4: LAND ~8 s after the stream stop).
Labels in every output: SITL, SYNTHETIC world, HONEST SIMULATION (camera view differs from the map).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from pymavlink import mavutil  # noqa: E402

from sim.v2.world import World, render_view, route_points  # noqa: E402
from sim.v2.pipeline import Pipeline, Input  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402
from services.vio.core import flow_displacement, VioParams  # noqa: E402
from services.vps.core import MatchResult, VpsParams, verify  # noqa: E402
from services.vps.backends import SiftBackend, geometry_from_homography  # noqa: E402
from services.fc_bridge.core import load_signing_key  # noqa: E402
from vnav_core.frames import LocalENU  # noqa: E402

BIN = "/srv/victim/src/ardupilot-4.7.3/build/sitl/bin/arducopter"
DEFAULTS = "/srv/victim/src/ardupilot-4.7.3/Tools/autotest/default_params/copter.parm"
HOME = (-35.363261, 149.165230, 584.0)
KEY_FILE = "/srv/victim/keys/sitl_test.key"
F_PX = 933.3          # OV9281 2.8 mm nominal (calculated profile, not calibrated)
MAP_R = 0.5           # map resolution, m/px
CAM = (400, 640)      # reduced camera size (labelled): footprint is half the full 1280 px sensor width


def start_sitl(work):
    os.makedirs(work, exist_ok=True)
    cmd = [BIN, "-S", "--model", "+", "--speedup", "1", "--home", f"{HOME[0]},{HOME[1]},{HOME[2]},353",
           "--defaults", DEFAULTS, "-w", "-I0"]
    return subprocess.Popen(cmd, cwd=work, stdout=open(os.path.join(work, "sitl.log"), "w"), stderr=subprocess.STDOUT)


def connect(url="tcp:127.0.0.1:5760", tries=90):
    for _ in range(tries):
        try:
            m = mavutil.mavlink_connection(url, source_system=255, source_component=191)
            m.wait_heartbeat(timeout=3)
            return m
        except Exception:
            time.sleep(1)
    raise RuntimeError("no SITL heartbeat")


def set_param(m, name, value):
    m.mav.param_set_send(m.target_system, m.target_component, name.encode(), float(value),
                         mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
    t0 = time.time()
    while time.time() - t0 < 5:
        r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
        if r and r.param_id.rstrip("\x00") == name:
            return True
    return False


class GpsSender:
    """Sends the latest fused GPS_INPUT at a steady rate, decoupled from the tick loop. ArduPilot requires the
    average GPS update rate near 5 Hz (AP_GPS::is_healthy, 215 ms max mean interval), so the send period is a
    timer, not the arrival of a pipeline tick. GPS time fields are recomputed from the wall clock at send time.
    A None latest value (ladder L4/L5: no fix) sends nothing, so EKF3 stops trusting this source."""

    def __init__(self, m, hz: float = 5.0):
        self.m = m
        self.period = 1.0 / hz
        self.last = -1e9
        self.latest = None
        self.sent = 0

    def update(self, gps):
        self.latest = gps

    def pump(self, now: float, enabled: bool) -> None:
        if not enabled or self.latest is None or now - self.last < self.period:
            return
        from services.fc_bridge.core import gps_week_and_ms
        d = dict(self.latest)
        week, ms = gps_week_and_ms(time.time())
        d["time_week"], d["time_week_ms"] = week, ms
        d["time_usec"] = int(now * 1e6)
        self.m.mav.gps_input_send(**d)
        self.last = now
        self.sent += 1


def truth(m, enu):
    """Latest SITL truth: ENU position and relative altitude (AGL on flat ground)."""
    msg = m.recv_match(type="GLOBAL_POSITION_INT", blocking=True, timeout=2)
    if msg is None:
        return None
    lat, lon = msg.lat / 1e7, msg.lon / 1e7
    e, n, _ = enu.to_enu(lat, lon, 0.0)
    return e, n, msg.relative_alt / 1000.0, msg.time_boot_ms / 1000.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["nominal", "failsafe"], default="nominal")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cruise-agl", type=float, default=160.0)
    ap.add_argument("--speed", type=float, default=5.0)
    ap.add_argument("--stop-after", type=float, default=60.0, help="failsafe mode: GPS_INPUT stops after this sim s")
    ap.add_argument("--max-time", type=float, default=900.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rec_path = os.path.join(a.out, "inputs_outputs.jsonl")
    enu = LocalENU(HOME[0], HOME[1], HOME[2])
    world = World(size_px=2400, r_m_per_px=MAP_R, seed=7, E0=-600.0, N_top=600.0)
    sift = SiftBackend()
    vps_p = VpsParams(band_min_agl_m=145.8, band_max_agl_m=466.7)
    pipe = Pipeline(FusionParams(seed=11, n_particles=500), init_en=(0.0, 0.0), t0=0.0)
    key = load_signing_key(KEY_FILE, repo_root=ROOT)
    proc = start_sitl(os.path.join(a.out, "sitl"))
    result = {"mode": a.mode, "labels": ["SITL", "SYNTHETIC world", "HONEST SIMULATION",
                                         "VIO interim (flow, flat ground, no IMU)", "not a flight result"]}
    try:
        m = connect()
        # demo-v4 configuration: no simulated GPS, MAVLink GPS input, measured delay
        for name, val in (("SIM_GPS1_ENABLE", 0), ("GPS1_TYPE", 14), ("GPS1_DELAY_MS", 85)):
            result.setdefault("params_set", {})[name] = set_param(m, name, val)
        # MAVLink 2 signing on this link (key from a file outside git; set while disarmed)
        m.mav.setup_signing_send(m.target_system, m.target_component, list(key), int((time.time() - 1420070400) * 1e5))
        m.setup_signing(bytearray(key), initial_timestamp=int((time.time() - 1420070400) * 1e5))
        m.mav.request_data_stream_send(m.target_system, m.target_component, 0, 10, 1)
        sender = GpsSender(m, hz=5.0)
        # truth at 10 Hz (the default stream is ~1 Hz, too slow for 5 Hz GPS_INPUT)
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                                0, 33, 100000, 0, 0, 0, 0, 0)

        rec = open(rec_path, "w", encoding="utf-8")
        prearm_rec = rec
        last_fix_t = -1e9
        t_sim = 0.0
        stream_on = True
        armed = False
        route_started = False
        tr = None
        sent = 0
        fixes_ok = 0
        fixes_try = 0
        t_stop = None
        t_land_cmd = None
        t_disarm = None
        # wait for truth
        while tr is None:
            tr = truth(m, enu)
        t0_sim = tr[3]
        # arm GUIDED, take off
        m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 4)
        time.sleep(1)
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                                0, 1, 0, 0, 0, 0, 0, 0)
        t_wall = time.time()
        prearm_msgs = []
        last_arm_cmd = time.time()
        while time.time() - t_wall < 240 and not armed:
            # ArduPilot rejects an arm request while the accelerometers are still settling (10 s consistency
            # window, AP_Arming::ins_accels_consistent). The request is therefore repeated every 2 s; the checks
            # themselves are not changed.
            if time.time() - last_arm_cmd >= 2.0:
                m.mav.command_long_send(m.target_system, m.target_component,
                                        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
                last_arm_cmd = time.time()
            hb = m.recv_match(type=["HEARTBEAT", "STATUSTEXT"], blocking=True, timeout=1)
            if hb is not None and hb.get_type() == "STATUSTEXT":
                prearm_msgs.append(hb.text.rstrip("\x00"))
                hb = None
            armed = bool(hb and hb.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            # keep sending a position estimate while waiting for EKF/arming (ladder L0 from start)
            tr = truth(m, enu) or tr
            if tr:
                t_sim = tr[3] - t0_sim
                out = pipe.tick(Input(t_s=t_sim, vio=(0.0, 0.0, True), fix=None, agl_m=tr[2]))
                prearm_rec.write(json.dumps({"phase": "prearm", "t_s": round(t_sim, 3), "vio": [0.0, 0.0, True],
                                             "fix": None, "agl": tr[2], "ladder": out.ladder,
                                             "east_m": out.east_m, "north_m": out.north_m,
                                             "sigma_h_m": out.sigma_h_m, "gps_input": out.gps_input is not None},
                                            sort_keys=True) + "\n")
                sender.update(out.gps_input)
                sender.pump(time.monotonic(), stream_on)
        result["armed"] = armed
        result["prearm_statustext"] = prearm_msgs[-40:]
        if not armed:
            raise RuntimeError("arming failed (arming checks left on)")
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                                0, 0, 0, 0, 0, 0, 0, a.cruise_agl)
        # route in local ENU about the home point: square 300 m out and back
        wps = [(0.0, 0.0), (300.0, 0.0), (300.0, 200.0), (0.0, 200.0), (0.0, 0.0)]
        route = list(route_points(wps, speed_mps=a.speed, dt_s=0.2))
        route_i = 0
        flight_msgs = []
        max_agl_seen = 0.0
        view_prev = None
        t_loop = time.time()
        while time.time() - t_loop < a.max_time:
            tr = truth(m, enu)
            if tr is None:
                continue
            e_t, n_t, agl, tb = tr
            max_agl_seen = max(max_agl_seen, agl)
            t_sim = tb - t0_sim
            # camera view from truth; honest differences from the map
            view = render_view(world, e_t, n_t, max(agl, 1.0), F_PX, size=CAM,
                               lighting_gain=0.9, lighting_offset=5.0)
            vio = None
            if view_prev is not None:
                vo = flow_displacement(view_prev, view, max(agl, 1.0), F_PX, 0.0, VioParams(min_features=20))
                vio = (vo.de_m, vo.dn_m, vo.ok)
            view_prev = view
            # VPS once per second, only inside the band, against the map window around the prior
            fix = None
            if agl >= vps_p.band_min_agl_m and (t_sim - last_fix_t) >= 1.0:
                last_fix_t = t_sim
                fixes_try += 1
                est = pipe.f.step(t_sim)
                half = int(min(400.0, max(60.0, vps_p.gate_sigma * max(est.sigma_major_m, 1.0) + 109.0)))
                win, c_map = world.map_window(est.east_m, est.north_m, half)
                cx, cy = world.px_of(est.east_m, est.north_m)
                origin = (cx - c_map[0], cy - c_map[1])           # crop origin in world pixels
                scale = (agl / F_PX) / MAP_R                      # camera px -> map px
                q = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
                hom = sift.match(q, win)
                if hom is not None:
                    g = geometry_from_homography(hom.H, q.shape[1], MAP_R)
                    pm = hom.H @ np.array([q.shape[1] / 2.0, q.shape[0] / 2.0, 1.0])
                    pm = pm[:2] / pm[2]
                    px, py = origin[0] + pm[0], origin[1] + pm[1]
                    fe = world.E0 + px * MAP_R
                    fn_pos = world.N_top - py * MAP_R
                    mr = MatchResult(inliers=int(hom.inliers), total=int(hom.total), scale=g["scale"],
                                     rotation_deg=g["rotation_deg"], skew=g["skew"], shift_e_m=0.0,
                                     shift_n_m=0.0, sigma_m=est.sigma_major_m)
                    v = verify(mr, agl, 90.0, est.east_m, est.north_m, max(est.sigma_major_m, 1.0),
                               fe, fn_pos, vps_p)
                    if v.accepted:
                        fix = (fe, fn_pos, max(2.0, est.sigma_major_m * 0.5))
                        fixes_ok += 1
            out = pipe.tick(Input(t_s=t_sim, vio=vio, fix=fix, agl_m=agl))
            # stream control: failsafe mode stops GPS_INPUT after stop_after sim seconds
            if a.mode == "failsafe" and stream_on and (t_sim - 0.0) >= a.stop_after:
                stream_on = False
                t_stop = t_sim
                result["stream_stop_sim_s"] = round(t_stop, 2)
            sender.update(out.gps_input)
            sender.pump(time.monotonic(), stream_on)
            sent = sender.sent
            # route: send guided targets as the route progresses
            if route_i < len(route) and not route_started:
                route_started = True
            if route_started and route_i < len(route) and (route_i % 25 == 0):
                tt, pe, pn = route[route_i]
                lat, lon, _ = enu.to_geodetic(pe, pn, 0.0)
                m.mav.set_position_target_global_int_send(
                    int(tb * 1000) & 0xFFFFFFFF, m.target_system, m.target_component,
                    mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT, 0b0000111111111000,
                    int(lat * 1e7), int(lon * 1e7), a.cruise_agl, 0, 0, 0, 0, 0, 0, 0, 0)
            route_i += 1
            rec.write(json.dumps({"phase": "flight", "t_s": round(t_sim, 3), "truth_e": e_t, "truth_n": n_t, "agl": agl,
                                  "vio": vio, "fix": fix, "ladder": out.ladder, "reason": out.reason,
                                  "east_m": out.east_m, "north_m": out.north_m,
                                  "sigma_h_m": out.sigma_h_m, "pl_m": out.protection_level_m,
                                  "gps_input": out.gps_input is not None,
                                  "mode": pipe.f.ladder.name}, sort_keys=True) + "\n")
            hb = None
            while True:
                msg = m.recv_match(type=["HEARTBEAT", "STATUSTEXT", "COMMAND_ACK"], blocking=False)
                if msg is None:
                    break
                if msg.get_type() == "STATUSTEXT":
                    flight_msgs.append((round(t_sim, 2), msg.text.rstrip("\x00")))
                elif msg.get_type() == "COMMAND_ACK":
                    flight_msgs.append((round(t_sim, 2), f"ACK cmd={msg.command} result={msg.result}"))
                else:
                    hb = msg
            if hb:
                now_armed = bool(hb.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                mode = hb.custom_mode
                if mode == 9 and t_land_cmd is None:
                    t_land_cmd = t_sim
                if not now_armed and armed:
                    t_disarm = t_sim
                    break
                armed = now_armed
            # switch to LAND when the route is complete (nominal path)
            if route_i >= len(route) and t_land_cmd is None:
                m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 9)
                t_land_cmd = t_sim
                result["land_commanded_sim_s"] = round(t_sim, 2)
        rec.close()
        result["flight_messages"] = flight_msgs[-60:]
        result.update({"ticks": route_i, "gps_input_sent": sent, "vps_attempts": fixes_try, "vps_accepted": fixes_ok,
                       "land_mode_sim_s": t_land_cmd, "disarm_sim_s": t_disarm,
                       "stream_stop_sim_s": t_stop})
        # Pass criteria (strict). Nominal: reached cruise altitude, completed the route, LAND commanded, and disarmed
        # AFTER the land command. Failsafe: the stream stop happened, and LAND (EKF failsafe) disarmed after it.
        max_agl = max_agl_seen
        result["max_agl_m"] = round(max_agl, 2)
        if a.mode == "nominal":
            result["passed"] = bool(max_agl >= 0.9 * a.cruise_agl and route_i >= len(route)
                                    and t_land_cmd is not None and t_disarm is not None and t_disarm > t_land_cmd)
        else:
            result["passed"] = bool(t_stop is not None and t_disarm is not None and t_disarm > t_stop
                                    and max_agl >= 0.9 * a.cruise_agl)
    except Exception as ex:  # noqa: BLE001
        result["error"] = repr(ex)
        result["passed"] = False
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:
            proc.kill()
        with open(os.path.join(a.out, "result.json"), "w") as f:
            json.dump(result, f, indent=2)
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()

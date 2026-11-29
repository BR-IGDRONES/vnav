"""director (ground-station role, D-026): owns SITL port 3 (TCP 5763), unsigned. Sets the parameters the reference run sets,
arms in GUIDED, takes off, flies the route by flight time, lands and waits for the disarm. Records times and the EKF
failsafe messages into result.json. It never sends GPS_INPUT (that is fc_bridge only). SITL only; never a flight controller.
Pass criteria (stage S1, same strict rules as the reference nominal mode): landed, disarmed after landing, cruise reached,
route complete, zero EKF failsafe messages."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HOME = (-35.363261, 149.165230, 584.0)

def run_home(default):
    """The run's home (lat, lon, alt): VNAV_HOME='lat,lon,alt' set by the launcher; default keeps the synthetic run."""
    import os as _os
    raw = _os.environ.get("VNAV_HOME")
    if not raw:
        return default
    lat, lon, alt = (float(x) for x in raw.split(","))
    return (lat, lon, alt)
ROUTE_S1 = [(0.0, 0.0), (60.0, 0.0)]          # one leg, metres east (stage S1: short flight, 40 m, no VPS band)
ROUTE_S2 = [(0.0, 0.0), (300.0, 0.0), (300.0, 200.0), (0.0, 200.0), (0.0, 0.0)]   # the reference route (sim/v2/live.py)
SPEED = 5.0
MSG_GLOBAL_POSITION_INT = 33


def climb_timeout_s(cruise_agl: float, explicit: float | None = None, scaled: bool = False) -> float:
    """Wall-clock limit for the climb to 90 % of cruise. Default 90 s (the reference runs, unchanged). An explicit value
    wins. scaled=True: 90 s plus 0.5 s per metre of cruise above 100 m (higher scenarios do not depend on climb speed)."""
    if explicit is not None:
        if explicit <= 0:
            raise ValueError("climb timeout must be positive")
        return float(explicit)
    if scaled:
        return 90.0 + 0.5 * max(0.0, float(cruise_agl) - 100.0)
    return 90.0


def run(url: str, out: str, cruise_agl: float, route, timeout_s: float = 600.0, key: bytes | None = None,
        gps_stop_flag: str | None = None, stop_after_s: float | None = None, climb_timeout: float | None = None,
        climb_scaled: bool = False) -> dict:
    os.environ.setdefault("MAVLINK20", "1")
    os.environ.setdefault("MAVLINK_DIALECT", "ardupilotmega")
    from pymavlink import mavutil
    from vnav_core.frames import LocalENU
    mavutil.set_dialect("ardupilotmega")
    _h = run_home(HOME)
    enu = LocalENU(_h[0], _h[1], _h[2])
    res = {"stage": "S1", "labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION", "VIO ERROR MODEL",
                                     "split processes (D-026)", "not a flight result"], "cruise_agl_m": cruise_agl}
    from services.common.identity import GROUND, resolve
    from sim.v2.split.lanes import assert_lane
    assert_lane(int(url.rsplit(":", 1)[1]))              # never connect outside this session's lane
    ident = resolve(GROUND)
    m = mavutil.mavlink_connection(url, source_system=ident.sysid, source_component=ident.compid)
    m.wait_heartbeat(timeout=120)
    if key is not None:
        from services.fc_bridge.core import sign_mavlink_link
        sign_mavlink_link(m, key, mavutil, link_id=ident.link_id)   # the autopilot rejects unsigned commands once a key is set

    def set_param(name, value):
        m.mav.param_set_send(m.target_system, m.target_component, name.encode(), float(value),
                             mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        t0 = time.time()
        while time.time() - t0 < 5:
            r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
            if r and r.param_id.rstrip("\x00") == name:
                return True
        return False

    res["params_set"] = {}
    for name, val in (("SIM_GPS1_ENABLE", 0), ("GPS1_TYPE", 14), ("GPS1_DELAY_MS", 85),
                      ("EK3_SRC1_POSZ", 1), ("EK3_SRC1_VELZ", 0)):   # D-023 / D-025
        res["params_set"][name] = set_param(name, val)
    # read every parameter back: the value the autopilot HOLDS, not just an acknowledgement
    res["params_readback"] = {}
    for name in ("SIM_GPS1_ENABLE", "GPS1_TYPE", "GPS1_DELAY_MS", "EK3_SRC1_POSZ", "EK3_SRC1_VELZ"):
        m.mav.param_request_read_send(m.target_system, m.target_component, name.encode(), -1)
        r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=3)
        while r is not None and r.param_id.rstrip("\x00") != name:
            r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=3)
        res["params_readback"][name] = None if r is None else r.param_value
    m.mav.command_long_send(m.target_system, m.target_component, 511, 0, MSG_GLOBAL_POSITION_INT, 100000,
                            0, 0, 0, 0, 0)
    state = {"armed": False, "alt": 0.0, "t_boot": 0.0, "landed": None, "mode": None}
    texts = []

    def pump(timeout=0.05):
        end = time.time() + timeout
        while True:
            msg = m.recv_match(blocking=True, timeout=max(0.001, end - time.time()))
            if msg is None:
                break
            t = msg.get_type()
            if t == "HEARTBEAT":
                state["armed"] = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                state["mode"] = msg.custom_mode
            elif t == "GLOBAL_POSITION_INT":
                state["alt"] = msg.relative_alt / 1000.0
                state["t_boot"] = msg.time_boot_ms / 1000.0
            elif t == "EXTENDED_SYS_STATE":
                state["landed"] = msg.landed_state
            elif t == "STATUSTEXT":
                texts.append((round(state["t_boot"], 2), msg.text.rstrip("\x00")))
            if time.time() >= end:
                break

    t0 = time.time()
    last_mode = last_arm = 0.0
    while time.time() - t0 < 240 and not state["armed"]:
        if state["mode"] != 4 and time.time() - last_mode >= 2.0:
            m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 4)
            last_mode = time.time()
        if time.time() - last_arm >= 2.0:
            m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                                    0, 1, 0, 0, 0, 0, 0, 0)
            last_arm = time.time()
        pump()
    res["armed"] = state["armed"]
    res["t_arm_s"] = round(state["t_boot"], 2)
    if not state["armed"]:
        res["passed"] = False
        res["error"] = "arming failed (arming checks left on)"
        res["statustext"] = texts[-60:]              # the pre-arm reasons from the autopilot
        return res
    max_agl = 0.0
    last_to = 0.0
    t0 = time.time()
    climb_s = climb_timeout_s(cruise_agl, climb_timeout, climb_scaled)
    t_climb0 = state["t_boot"]                  # the climb wait counts simulated time (wall time depends on the simulator speed)
    while state["t_boot"] - t_climb0 < climb_s and time.time() - t0 < 4 * climb_s and max_agl < 0.9 * cruise_agl:
        if time.time() - last_to >= 3.0:
            m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                                    0, 0, 0, 0, 0, 0, 0, cruise_agl)
            last_to = time.time()
        pump()
        max_agl = max(max_agl, state["alt"])
    res["takeoff_max_agl_m"] = round(max_agl, 2)
    if max_agl < 0.9 * cruise_agl:
        res["passed"] = False
        res["error"] = f"takeoff did not reach cruise (max AGL {max_agl:.1f} m)"
        return res
    # route by flight time, then LAND at the end
    seg_t = [0.0]
    for (x0, y0), (x1, y1) in zip(route[:-1], route[1:]):
        seg_t.append(seg_t[-1] + ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / SPEED)
    t_route0 = state["t_boot"]
    t_land = None
    t_disarm = None
    last_target = -1e9
    t0 = time.time()
    t_sim0 = state["t_boot"]                  # the landing budget counts SIMULATED time (wall time depends on the simulator speed)
    stream_stopped = False
    t_fc_land = None                              # the autopilot's own switch to LAND (custom mode 9) after the stop
    while state["t_boot"] - t_sim0 < timeout_s and time.time() - t0 < 4 * timeout_s:   # simulated budget; wall-clock safety cap
        elapsed = state["t_boot"] - t_route0
        if gps_stop_flag and stop_after_s is not None and not stream_stopped and elapsed >= stop_after_s:
            open(gps_stop_flag, "w").close()           # the fc_bridge stops the GPS stream when this exists (failsafe gate)
            stream_stopped = True
            res["stream_stop_s"] = round(state["t_boot"], 2)
        if t_land is None:
            if state["t_boot"] - last_target >= 5.0 or last_target < 0:
                idx = 0
                while idx < len(seg_t) - 1 and elapsed > seg_t[idx + 1]:
                    idx += 1
                x, y = route[min(idx + 1, len(route) - 1)]
                lat, lon, _h = enu.to_geodetic(x, y, 0.0)
                m.mav.set_position_target_global_int_send(
                    0, m.target_system, m.target_component, mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                    0b0000111111111000, int(lat * 1e7), int(lon * 1e7), cruise_agl, 0, 0, 0, 0, 0, 0, 0, 0)
                last_target = state["t_boot"]
            if elapsed >= seg_t[-1]:
                m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 9)
                t_land = state["t_boot"]
                res["land_commanded_s"] = round(t_land, 2)
        pump()
        if stream_stopped and t_fc_land is None and state["mode"] == 9:
            t_fc_land = state["t_boot"]
            res["fc_land_mode_s"] = round(t_fc_land, 2)
        if t_disarm is None and not state["armed"] and max_agl > 0.5 * cruise_agl:
            t_disarm = state["t_boot"]
        if t_land is not None and t_disarm is not None:
            break
    res["route_complete"] = t_land is not None
    res["disarm_s"] = None if t_disarm is None else round(t_disarm, 2)
    res["max_agl_m"] = round(max_agl, 2)
    res["ekf_failsafe_messages"] = sum(1 for _t, x in texts if "EKF Failsafe" in x and "Cleared" not in x)
    res["statustext"] = texts[-40:]
    # truth-based criteria (Session 2's finding): estimate vs simulator truth, route deviation, protection-level bound.
    # Failsafe runs: up to the injected stream stop. A missing truth file or recording counts as a FAIL (never a pass).
    stop_s = res.get("stream_stop_s") if (gps_stop_flag and stop_after_s is not None) else None
    try:
        from sim.v2.truth_criteria import evaluate, rows_from_split
        rows = [r for r in rows_from_split(os.path.dirname(os.path.abspath(out))) if stop_s is None or r["t_s"] < stop_s]
        res["truth"] = evaluate(rows)
    except Exception as ex:  # noqa: BLE001
        res["truth"] = {"truth_passed": False, "error": repr(ex)}
    if gps_stop_flag and stop_after_s is not None:
        # failsafe gate (same strict rule as the reference): LAND within ~8 s of the stream stop, disarm after landing on
        # the ground; the EKF failsafe message is expected in this mode, so it is not a failure here
        land_latency = None if (t_fc_land is None or "stream_stop_s" not in res) else round(t_fc_land - res["stream_stop_s"], 2)
        res["land_latency_after_stop_s"] = land_latency
        # disarm after touchdown: after the AUTOPILOT's LAND (the failsafe event), not after the director's route-end command
        res["passed"] = bool(land_latency is not None and 0 < land_latency <= 8.5 and t_disarm is not None
                             and t_fc_land is not None and t_disarm > t_fc_land and max_agl >= 0.9 * cruise_agl
                             and res["truth"].get("truth_passed") is True)
    else:
        res["passed"] = bool(t_land is not None and t_disarm is not None and t_disarm > t_land
                             and max_agl >= 0.9 * cruise_agl and res["ekf_failsafe_messages"] == 0
                             and res["truth"].get("truth_passed") is True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="tcp:127.0.0.1:5763")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cruise-agl", type=float, default=40.0)
    ap.add_argument("--key-file", required=True)
    ap.add_argument("--route", choices=["s1", "s2"], default="s1")
    ap.add_argument("--gps-stop-flag", default=None)
    ap.add_argument("--climb-timeout-s", type=float, default=None)
    ap.add_argument("--climb-timeout-scaled", action="store_true")
    ap.add_argument("--stop-after", type=float, default=None)
    a = ap.parse_args()
    from services.fc_bridge.core import load_signing_key
    key = load_signing_key(a.key_file, repo_root=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    try:
        res = run(a.url, a.out, a.cruise_agl, ROUTE_S2 if a.route == "s2" else ROUTE_S1, key=key,
                  gps_stop_flag=a.gps_stop_flag, stop_after_s=a.stop_after, climb_timeout=a.climb_timeout_s,
                  climb_scaled=a.climb_timeout_scaled)
    except Exception as ex:  # noqa: BLE001
        res = {"passed": False, "error": repr(ex)}
    with open(a.out, "w") as f:
        json.dump(res, f, indent=2, default=str)
    print(json.dumps({k: res.get(k) for k in ("passed", "error", "max_agl_m", "disarm_s")}), flush=True)
    return 0 if res.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())

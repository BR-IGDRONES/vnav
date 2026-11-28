#!/usr/bin/env python3
"""Closed-loop v2 run against ArduCopter 4.7.3 SITL (SITL ONLY; never a real flight controller).

Per tick (simulated time = SITL time, docs/decisions.md D-002):
  truth (SITL SIM_STATE, physical position, 10 Hz) -> camera view rendered from truth (synthetic world, honest differences)
  -> VIO: interim flow in flight; on the ground the autopilot's own landed state gives a zero-motion reading
     (EXTENDED_SYS_STATE.landed_state, so the vehicle is not assumed static from the image)
  -> VPS: SIFT against the map window around the prior, verified (once per second, inside the band only)
  -> Pipeline (fusion, ladder, integrity) -> GPS_INPUT at a steady 5 Hz (signed link) -> SITL EKF3.
Every tick and every autopilot message of interest is recorded (JSONL + result.json) for replay and diagnosis.

Modes:  nominal : arm, takeoff, route, LAND.  failsafe : nominal, GPS_INPUT stops after --stop-after s;
        expected behaviour: EKF failsafe LAND and disarm (demo-v4: LAND about 8 s after the stream stop).
Labels in every output: SITL, SYNTHETIC world, HONEST SIMULATION, interim VIO (no IMU), not a flight result.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
os.environ["MAVLINK20"] = "1"   # MAVLink 2 (signing needs it); set before pymavlink is imported
os.environ["MAVLINK_DIALECT"] = "ardupilotmega"
from pymavlink import mavutil  # noqa: E402
mavutil.set_dialect("ardupilotmega")   # same dialect in every environment (systemd units do not inherit the shell)

from services.fc_bridge.core import gps_week_and_ms, load_signing_key  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402
from services.vio.core import VioParams, flow_displacement  # noqa: E402
from services.vps.backends import SiftBackend, geometry_from_homography  # noqa: E402
from services.vps.core import MatchResult, VpsParams, boresight_corrected, fix_uncertainty, verify  # noqa: E402
from services.vps.matcher import map_window_half_m  # noqa: E402
from sim.v2.pipeline import Input, Pipeline  # noqa: E402
from sim.v2.vio_model import VioErrorModel  # noqa: E402
from sim.v2.truth_criteria import evaluate, rows_from_live  # noqa: E402
from sim.v2.world import World, add_sensor_noise, render_view, route_points  # noqa: E402
from vnav_core.frames import LocalENU  # noqa: E402

BIN = "/srv/victim/src/ardupilot-4.7.3/build/sitl/bin/arducopter"
DEFAULTS = "/srv/victim/src/ardupilot-4.7.3/Tools/autotest/default_params/copter.parm"
HOME = (-35.363261, 149.165230, 584.0)
KEY_FILE = "/srv/victim/keys/sitl_test.key"
F_PX = 933.3          # OV9281 2.8 mm nominal (calculated profile, not calibrated)
MAP_R = 0.5           # map resolution, m/px
CAM = (400, 640)      # reduced camera size (labelled)
# camera profiles (focal length in pixels = f_mm / pixel pitch). The default reproduces every reference run.
# AR0234 pitch 3.0 um (datasheet); the frame is the same reduced size for all (labelled). The VPS band is NOT derived here:
# it must be given for any profile other than the default (the band of the default profile is 145.8 to 466.7 m).
PROFILES = {
    "ov9281-2p8": {"f_px": 933.3, "band": (145.8, 466.7)},
    "ar0234-6": {"f_px": 6.0e-3 / 3.0e-6, "band": None},
    "ar0234-12": {"f_px": 12.0e-3 / 3.0e-6, "band": None},
    "ar0234-25": {"f_px": 25.0e-3 / 3.0e-6, "band": None},
}
LANDED_ON_GROUND = 1  # MAV_LANDED_STATE_ON_GROUND
ROUTE = [(0.0, 0.0), (300.0, 0.0), (300.0, 200.0), (0.0, 200.0), (0.0, 0.0)]
ROUTE_SPEED = 5.0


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


class Link:
    """One MAVLink link. Reads every message type it is given and keeps the ones the run needs."""

    def __init__(self, m):
        self.m = m
        self.msgs: list = []
        self.armed = False
        self.landed = None
        self.mode = None
        self.truth = None      # latest (e, n, agl, t_boot_s) in ENU about HOME: from SIM_STATE
        self.t_boot = None

    def pump(self, timeout: float, enu: LocalENU):
        """Read messages for up to timeout seconds; update truth on each SIM_STATE (GLOBAL_POSITION_INT is the EKF estimate; it is the time base only)."""
        end = time.time() + timeout
        while True:
            msg = self.m.recv_match(blocking=True, timeout=max(0.001, end - time.time()))
            if msg is None:
                return
            t = msg.get_type()
            if t == "GLOBAL_POSITION_INT":
                # time base only. Its position is the autopilot's EKF estimate, NOT the physical position
                self.t_boot = msg.time_boot_ms / 1000.0
            elif t == "SIM_STATE":
                # physical truth from the simulator (v1 closed loop does the same). int32 lat/lon for precision.
                e, n, _ = enu.to_enu(msg.lat_int / 1e7, msg.lon_int / 1e7, 0.0)
                agl = msg.alt - HOME[2]
                if self.t_boot is not None:
                    self.truth = (e, n, agl, self.t_boot)
            elif t == "HEARTBEAT":
                self.armed = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                self.mode = msg.custom_mode
            elif t == "EXTENDED_SYS_STATE":
                self.landed = msg.landed_state
            elif t == "STATUSTEXT":
                self.msgs.append(("text", round(time.time(), 2), msg.text.rstrip("\x00")))
            elif t == "COMMAND_ACK":
                self.msgs.append(("ack", round(time.time(), 2), msg.command, msg.result))
            if end - time.time() <= 0:
                return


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


def set_param(m, link, name, value):
    m.mav.param_set_send(m.target_system, m.target_component, name.encode(), float(value),
                         mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
    t0 = time.time()
    while time.time() - t0 < 5:
        r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
        if r and r.param_id.rstrip("\x00") == name:
            return True
    return False


class LockedMav:
    """Wraps the pymavlink mav sender so every send, from any thread, is serialised by one lock.
    The MAVLink 2 signing sequence is shared state; two threads sending at once would corrupt it."""

    def __init__(self, mav, lock):
        self._mav = mav
        self._lock = lock

    def __getattr__(self, name):
        attr = getattr(self._mav, name)
        if not callable(attr):
            return attr

        def locked(*args, **kwargs):
            with self._lock:
                return attr(*args, **kwargs)
        return locked


class GpsSender(threading.Thread):
    """Sends the latest fused GPS_INPUT on its own timer thread at a steady rate (default 5 Hz). ArduPilot requires
    the mean GPS update interval near 5 Hz (AP_GPS::is_healthy: 215 ms). A timer thread keeps that rate even when the
    main loop is busy (SIFT takes time). A None output (ladder L4/L5: no fix) sends nothing, so EKF3 stops trusting
    this source. GPS time is recomputed at send time. Gaps between sends are measured."""

    def __init__(self, mav, hz: float = 5.0):
        super().__init__(daemon=True)
        self.mav = mav
        self.period = 1.0 / hz
        self.latest = None
        self.enabled = True
        self.sent = 0
        self.gaps: list = []
        self._stop = threading.Event()
        self._last = None

    def update(self, gps):
        self.latest = gps

    def run(self):
        next_t = time.monotonic()
        while not self._stop.is_set():
            now = time.monotonic()
            if self.enabled and self.latest is not None and now >= next_t:
                d = dict(self.latest)
                week, ms = gps_week_and_ms(time.time())
                d["time_week"], d["time_week_ms"] = week, ms
                d["time_usec"] = int(now * 1e6)
                self.mav.gps_input_send(**d)
                if self._last is not None:
                    self.gaps.append(round((now - self._last) * 1000.0, 1))
                self._last = now
                self.sent += 1
                next_t += self.period
                if next_t < now:                 # fell behind: restart the schedule, do not burst
                    next_t = now + self.period
            time.sleep(max(0.0, min(self.period / 4, next_t - time.monotonic())))

    def stop(self):
        self._stop.set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["nominal", "failsafe"], default="nominal")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cruise-agl", type=float, default=160.0)
    ap.add_argument("--stop-after", type=float, default=60.0, help="failsafe: GPS_INPUT stops after this flight s")
    ap.add_argument("--max-time", type=float, default=1800.0, help="wall-clock limit for the flight loop (s)")
    ap.add_argument("--climb-timeout-s", type=float, default=None,
                    help="wall-clock limit for the climb to 90 %% of cruise (default 90 s, the reference)")
    ap.add_argument("--world", choices=["synthetic", "raster"], default="synthetic",
                    help="synthetic (the reference, default) or a raster world (real imagery, Session 3's AOI)")
    ap.add_argument("--world-camera-npy", default=None, help="raster world: the camera-date image (.npy, uint8, north-up)")
    ap.add_argument("--world-camera-grid", default=None, help="raster world: its grid json (pixel_m, x_min, y_max)")
    ap.add_argument("--world-map-npy", default=None, help="raster world: the map-date image (default: the camera image)")
    ap.add_argument("--world-map-grid", default=None, help="raster world: the map-date grid json")
    ap.add_argument("--world-takeoff-utm", default=None, help="raster world: take-off point 'x,y' (default: the AOI centre)")
    ap.add_argument("--camera-profile", choices=sorted(PROFILES), default="ov9281-2p8",
                    help="camera profile (focal length in pixels); the default is the reference")
    ap.add_argument("--short-mission", action="store_true",
                    help="landing bisect: hover over the take-off point for --hover-s, then LAND (about 2 minutes)")
    ap.add_argument("--hover-s", type=float, default=30.0, help="short mission: hover time before LAND (s)")
    ap.add_argument("--gps-stop-at-land", action="store_true", help="landing bisect (b): stop GPS_INPUT when LAND is commanded")
    ap.add_argument("--wp-spd-up", type=float, default=None,
                    help="guided takeoff climb speed in cm/s, set at boot (the high-altitude climb; recorded in the result)")
    ap.add_argument("--camera-noise", choices=["on", "off"], default="on",
                    help="simulated sensor noise (default on, the decided model); off is a diagnostic only")
    ap.add_argument("--map-pixel-m", type=float, default=0.5,
                    help="synthetic world map pixel size (m); the default 0.5 is the reference")
    ap.add_argument("--vps-band-min", type=float, default=None, help="VPS band minimum AGL (m); needed for other profiles")
    ap.add_argument("--vps-band-max", type=float, default=None, help="VPS band maximum AGL (m)")
    ap.add_argument("--climb-timeout-scaled", action="store_true",
                    help="scale the climb limit with the cruise height (90 s + 0.5 s per metre above 100 m)")
    ap.add_argument("--vio-mode", choices=["model", "image"], default="model",
                    help="model: VIO ERROR MODEL with demo-v4 parameters (D-017); image: interim image flow")
    ap.add_argument("--seed", type=int, default=7, help="seed for the error model and the filter")
    ap.add_argument("--boresight-mode", dest="boresight_deg_mode", choices=["calibrated", "uncalibrated"],
                    default="calibrated", help="calibrated: pre-flight calibration with 0.2 deg residual (D-015)")
    ap.add_argument("--boresight-deg", type=float, default=1.5,
                    help="camera boresight error in the render (honest sim: 1.5). 0.0 is a DIAGNOSTIC run only")
    a = ap.parse_args()
    if __name__ == "__main__" and not os.environ.get("VNAV_LANE_HELD"):
        # one run per lane (lane lock) for a standalone run on the integration lane. A bench script that already holds its
        # lane sets VNAV_LANE_HELD=1 (for example tools/bench/run_live_b.py, algo-b's lane) and takes its own lock.
        from sim.v2.split.lanelock import hold_lane
        try:
            hold_lane(5760, tag=f"live-{a.mode}-s{a.seed}")
        except Exception as ex:  # noqa: BLE001
            raise SystemExit(f"refused: {ex}")
    os.makedirs(a.out, exist_ok=True)
    rec_path = os.path.join(a.out, "inputs_outputs.jsonl")
    enu = LocalENU(HOME[0], HOME[1], HOME[2])
    f_px = PROFILES[a.camera_profile]["f_px"]
    if a.world == "raster":
        from sim.v2.world_raster import RasterWorld
        world = RasterWorld(a.world_camera_npy, a.world_camera_grid, a.world_map_npy or None, a.world_map_grid or None,
                            takeoff_utm=tuple(float(x) for x in a.world_takeoff_utm.split(",")) if a.world_takeoff_utm else None)
    else:
        world = World(seed=7, map_r=a.map_pixel_m)
    noise_rng = np.random.default_rng(a.seed + 1000)      # sensor noise: seeded, so runs are reproducible
    # the map's georeferencing uncertainty (1 sigma, m): 0 for the synthetic world; about 3 m for the Sentinel-2 raster pair
    georef_sd_m = 3.0 if a.world == "raster" else 0.0        # fine ground 0.05 m/px; map 0.5 m/px by default (D-007)
    from services.vps.georef import GeorefCheck           # SR-11: the take-off check (as in the split pipeline)
    georef = GeorefCheck()
    sift = SiftBackend()
    vio_model = VioErrorModel(scale_frac=0.015, heading_bias_deg=1.0, noise_m=0.02, seed=a.seed + 7)
    band = (a.vps_band_min, a.vps_band_max) if a.vps_band_min is not None else PROFILES[a.camera_profile]["band"]
    if band is None:
        raise SystemExit(f"camera profile {a.camera_profile} needs --vps-band-min and --vps-band-max (not derived here)")
    vps_p = VpsParams(band_min_agl_m=band[0], band_max_agl_m=band[1])
    # Pre-flight boresight calibration (master guide Module B, step 8). The calibration is a measurement with a
    # residual: estimate = true error + N(0, 0.2 deg) (seeded). Its residual uncertainty (0.2 deg, target) is what
    # the pipeline reports. Online boresight estimation (A1) is NOT done here (open).
    calib_resid = float(np.random.default_rng(3).normal(0.0, 0.2))
    bore_est_deg = a.boresight_deg + calib_resid if a.boresight_deg_mode == 'calibrated' else 0.0
    bore_unc_deg = 0.2 if a.boresight_deg_mode == 'calibrated' else 2.0
    pipe = Pipeline(FusionParams(seed=11, n_particles=500), init_en=(0.0, 0.0), t0=0.0,
                    boresight_unc_deg=bore_unc_deg)
    key = load_signing_key(KEY_FILE, repo_root=ROOT)
    proc = start_sitl(os.path.join(a.out, "sitl"))
    try:
        _commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                 timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        _commit = "unknown"
    result = {"world": a.world, "camera_profile": a.camera_profile, "f_px": f_px, "map_pixel_m": world.r,
              "camera_noise": a.camera_noise, "vps_band_m": list(band), "takeoff_check": "SR-11 (MAP_OFFSET refuses the fix after a failed first fix)",
              "code_commit": _commit, "mode": a.mode, "vio_mode": a.vio_mode, "seed": a.seed, "boresight_deg_in_render": a.boresight_deg, "boresight_mode": a.boresight_deg_mode, "labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION",
                                         "interim VIO (flow, no IMU)", "not a flight result"]}
    rec = open(rec_path, "w", encoding="utf-8")
    try:
        m = connect()
        link = Link(m)
        params = [("SIM_GPS1_ENABLE", 0), ("GPS1_TYPE", 14), ("GPS1_DELAY_MS", 85),
                  ("EK3_SRC1_POSZ", 1), ("EK3_SRC1_VELZ", 0)]   # height from baro; no GPS vertical velocity (D-023)
        if a.wp_spd_up is not None:
            # climb speed of guided takeoff (cm/s), as Session 3's bench sets it at boot: needed to reach 3,300 m in the window
            params.append(("WP_SPD_UP", a.wp_spd_up))
            result["wp_spd_up_cms"] = a.wp_spd_up
        for name, val in params:
            result.setdefault("params_set", {})[name] = set_param(m, link, name, val)
        tkey = int((time.time() - 1420070400) * 1e5)
        m.mav.setup_signing_send(m.target_system, m.target_component, list(key), tkey)
        m.setup_signing(bytearray(key), initial_timestamp=tkey)
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                                0, 33, 100000, 0, 0, 0, 0, 0)     # GLOBAL_POSITION_INT 10 Hz (time base)
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                                0, 108, 100000, 0, 0, 0, 0, 0)    # SIM_STATE (msg id 108) 10 Hz (physical truth)
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                                0, 245, 500000, 0, 0, 0, 0, 0)    # EXTENDED_SYS_STATE 2 Hz (landed state)
        lock = threading.Lock()
        locked_mav = LockedMav(m.mav, lock)
        m.mav = locked_mav
        sender = GpsSender(locked_mav, hz=5.0)
        sender.start()
        prev_truth_t = None
        last_fix_t = -1e9
        fixes_try = fixes_ok = 0
        max_agl = 0.0
        stream_on = True
        t_stop = None

        def step_tick(vio_override=None):
            nonlocal prev_truth_t, last_fix_t, fixes_try, fixes_ok, max_agl, prev_view, t_sim, last_est
            link.pump(0.05, enu)
            tr = link.truth
            if tr is None:
                return None
            e_t, n_t, agl, tb = tr
            t_sim = tb
            max_agl = max(max_agl, agl)
            on_ground = link.landed == LANDED_ON_GROUND
            view = render_view(world, e_t, n_t, max(agl, 1.0), f_px, size=CAM, lighting_gain=0.9,
                               lighting_offset=5.0, boresight_deg=a.boresight_deg)
            if a.camera_noise == "on":
                view = add_sensor_noise(view, noise_rng)      # SIMULATION sensor model (see sim/v2/world.py)
            vio = None
            if a.vio_mode == "model":
                # VIO ERROR MODEL (demo-v4 parameters): true displacement with injected scale, heading and noise
                vio = vio_model.process(e_t, n_t, stationary=on_ground)
            elif on_ground:
                vio = (0.0, 0.0, True)                            # autopilot says landed: zero motion
            elif prev_view is not None and prev_truth_t is not None:
                vo = flow_displacement(prev_view, view, max(agl, 1.0), f_px, 0.0, VioParams(min_features=20))
                vio = (vo.de_m, vo.dn_m, vo.ok)
            prev_view = view
            prev_truth_t = tb
            fix = None
            if (not on_ground) and last_est is not None and agl >= vps_p.band_min_agl_m and (t_sim - last_fix_t) >= 1.0:
                last_fix_t = t_sim
                fixes_try += 1
                # read the estimate from the last output; calling pipe.f.step() here would advance the ladder and
                # smoother a second time and the replay could not reproduce the live run (fixed after run 22)
                est = last_est
                # the footprint-sized window (Session 3, 28 Nov 2026): the same function as the VPS body; 160 m is unchanged
                half = int(map_window_half_m(est.sigma_h_m, agl, CAM[1], f_px, vps_p.gate_sigma))
                win, c_map = world.map_window(est.east_m, est.north_m, half)
                cx, cy = world.px_of(est.east_m, est.north_m)
                origin = (cx - c_map[0], cy - c_map[1])
                scale = (agl / f_px) / world.r
                q = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
                hom = sift.match(q, win)
                if hom is not None:
                    g = geometry_from_homography(hom.H, q.shape[1], world.r)
                    pm = hom.H @ np.array([q.shape[1] / 2.0, q.shape[0] / 2.0, 1.0])
                    pm = pm[:2] / pm[2]
                    fe = world.E0 + (origin[0] + pm[0]) * world.r
                    fn = world.N_top - (origin[1] + pm[1]) * world.r
                    mr = MatchResult(inliers=int(hom.inliers), total=int(hom.total), scale=g["scale"],
                                     rotation_deg=g["rotation_deg"], skew=g["skew"], shift_e_m=0.0,
                                     shift_n_m=0.0, sigma_m=est.sigma_h_m)
                    # correct the fix by the calibrated boresight estimate BEFORE the prior check (Session 3, 28 Nov 2026)
                    fe = boresight_corrected(fe, agl, bore_est_deg)
                    v = verify(mr, agl, 90.0, est.east_m, est.north_m, max(est.sigma_h_m, 1.0), fe, fn, vps_p)
                    if v.accepted:
                        # SR-11 take-off check (the split pipeline has it too): the first accepted fix must agree with the
                        # take-off point; after a MAP_OFFSET every later fix is refused, so the estimate coasts and the
                        # integrity rule stops the GPS stream
                        # SR-37 take-off check (same as the VPS body): PENDING uses the fix; MAP_OFFSET refuses every later fix
                        if georef.takeoff(fe, fn, agl_m=agl, sigma_m=mr.sigma_m, gsd_m=world.r, bore_resid_deg=0.2) != "MAP_OFFSET":
                            # honest sigma: the boresight is not yet estimated (A1), so its uncertainty (2 deg, target)
                            # is added to the match uncertainty at this altitude: sigma_bore = agl * tan(2 deg)
                            # fix uncertainty and bias allowance: the same function as the VPS body (services/vps/core.py)
                            sigma_fix, bias_fix = fix_uncertainty(est.sigma_h_m, agl, bore_unc_deg, world.r,
                                                                  georef_sd_m)
                            fix = (fe, fn, sigma_fix, bias_fix)
                            fixes_ok += 1
            if vio_override is not None:
                vio = vio_override
            out = pipe.tick(Input(t_s=t_sim, vio=vio, fix=fix, agl_m=agl))
            last_est = out
            sender.update(out.gps_input)
            rec.write(json.dumps({"phase": "flight" if link.armed else "prearm", "t_s": t_sim,
                                  "truth_e": e_t, "truth_n": n_t, "agl": agl, "landed": link.landed,
                                  "vio": vio, "fix": fix, "ladder": out.ladder, "reason": out.reason,
                                  "east_m": out.east_m, "north_m": out.north_m, "sigma_h_m": out.sigma_h_m,
                                  "pl_m": out.protection_level_m, "gps_input": out.gps_input is not None,
                                  "armed": link.armed, "mode": link.mode, "wall": time.time()}, sort_keys=True) + "\n")
            return out

        prev_view = None
        t_sim = 0.0
        last_est = None
        # 1. pre-arm: EKF on GPS_INPUT, arm requests repeated every 2 s (checks unchanged)
        armed = False
        last_arm = 0.0
        t_wall = time.time()
        last_mode = 0.0
        while time.time() - t_wall < 240 and not armed:
            # GUIDED mode is required for the takeoff command; request it until the heartbeat confirms it
            if link.mode != 4 and time.time() - last_mode >= 2.0:
                m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 4)
                last_mode = time.time()
            if time.time() - last_arm >= 2.0:
                m.mav.command_long_send(m.target_system, m.target_component,
                                        mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
                last_arm = time.time()
            step_tick()
            armed = link.armed
        result["armed"] = armed
        result["mode_at_arm"] = link.mode
        result["prearm_messages"] = link.msgs[-40:]
        if not armed:
            raise RuntimeError("arming failed (arming checks left on)")
        t_arm = t_sim
        # 2. takeoff: send, check the acknowledgement, resend until the vehicle climbs
        takeoff_acks = []
        t_wall = time.time()
        last_to = 0.0
        climb_limit = climb_timeout_s(a.cruise_agl, a.climb_timeout_s, a.climb_timeout_scaled)
        while time.time() - t_wall < climb_limit and max_agl < 0.9 * a.cruise_agl:
            if time.time() - last_to >= 3.0:
                m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                                        0, 0, 0, 0, 0, 0, 0, a.cruise_agl)
                last_to = time.time()
            step_tick()
            takeoff_acks = [x for x in link.msgs if x[0] == "ack" and x[2] == mavutil.mavlink.MAV_CMD_NAV_TAKEOFF]
        result["takeoff_acks"] = takeoff_acks[-5:]
        result["takeoff_max_agl_m"] = round(max_agl, 2)
        if max_agl < 0.9 * a.cruise_agl:
            raise RuntimeError(f"takeoff did not reach cruise (max AGL {max_agl:.1f} m)")
        # 3. route driven by flight time; LAND at the end of the route
        route_pts = list(route_points(ROUTE, speed_mps=ROUTE_SPEED, dt_s=0.2))
        if a.short_mission:
            # short mission (landing bisect, 28 Nov 2026): hover over the take-off point for --hover-s, then LAND
            route_pts = [(0.0, 0.0, 0.0)]
        t_route0 = t_sim
        t_land = None
        t_disarm = None
        last_target = -1e9
        route_idx = 0
        t_wall = time.time()
        while time.time() - t_wall < a.max_time:
            if a.mode == "failsafe" and stream_on and t_sim - t_route0 >= a.stop_after:
                stream_on = False
                sender.enabled = False
                t_stop = t_sim
                result["stream_stop_sim_s"] = round(t_stop, 2)
            if t_land is None:
                route_idx = min(len(route_pts) - 1, int((t_sim - t_route0) / 0.2))
                if t_sim - last_target >= 5.0 or last_target < 0:
                    tt, pe, pn = route_pts[route_idx]
                    lat, lon, _h = enu.to_geodetic(pe, pn, 0.0)
                    m.mav.set_position_target_global_int_send(
                        0, m.target_system, m.target_component, mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                        0b0000111111111000, int(lat * 1e7), int(lon * 1e7), a.cruise_agl, 0, 0, 0, 0, 0, 0, 0, 0)
                    last_target = t_sim
                done = (t_sim - t_route0 >= a.hover_s) if a.short_mission else (route_idx >= len(route_pts) - 1)
                if done:
                    if a.gps_stop_at_land:
                        sender.enabled = False      # landing bisect (b): the FC lands on its own estimate, no GPS_INPUT
                    m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 9)
                    t_land = t_sim
                    result["land_commanded_sim_s"] = round(t_sim, 2)
            step_tick()
            # the real disarm time: the first disarm after takeoff, in any mode (EKF failsafe or harness LAND)
            if t_disarm is None and not link.armed and max_agl > 0.5 * a.cruise_agl:
                t_disarm = t_sim
            if t_land is not None and t_disarm is not None:
                break
        result["gps_gap_ms_max"] = max(sender.gaps) if sender.gaps else None
        result["gps_gap_ms_mean"] = round(sum(sender.gaps) / len(sender.gaps), 1) if sender.gaps else None
        result["sim_s_end"] = round(t_sim, 2)
        result["wall_s_flight"] = round(time.time() - t_wall, 2)
        result["sim_per_wall"] = round((t_sim - t_route0) / max(1e-9, time.time() - t_wall), 3) if t_land is None else None
        result["ekf_failsafe_messages"] = sum(1 for x in link.msgs if x[0] == "text" and "EKF Failsafe" in x[2] and "Cleared" not in x[2])
        result.update({"route_points": len(route_pts), "route_index_reached": route_idx,
                       "gps_input_sent": sender.sent, "vps_attempts": fixes_try, "vps_accepted": fixes_ok,
                       "max_agl_m": round(max_agl, 2), "land_mode_sim_s": t_land, "disarm_sim_s": t_disarm,
                       "flight_messages": link.msgs[-60:]})
        # truth-based criteria (Session 2's finding): the estimate is compared with the simulator's truth, and the
        # protection level must bound the error. Failsafe runs: the criteria apply up to the injected stream stop
        # (after it the estimate coasts by design); the error after the stop is reported separately.
        rec.flush()
        rows = rows_from_live(rec_path)
        if a.mode == "nominal":
            result["truth"] = evaluate(rows)
            result["passed"] = bool(t_land is not None and t_disarm is not None and route_idx >= len(route_pts) - 1
                                    and max_agl >= 0.9 * a.cruise_agl and t_disarm > t_land
                                    and result.get("ekf_failsafe_messages", 1) == 0
                                    and result["truth"]["truth_passed"])
        else:
            pre = [r for r in rows if t_stop is None or r["t_s"] < t_stop]
            post = [r for r in rows if t_stop is not None and r["t_s"] >= t_stop]
            result["truth"] = evaluate(pre)
            result["truth_after_stop_max_err_m"] = evaluate(post)["max_err_m"] if post else None
            result["passed"] = bool(t_stop is not None and t_disarm is not None and t_disarm > t_stop
                                    and max_agl >= 0.9 * a.cruise_agl and result["truth"]["truth_passed"])
    except Exception as ex:  # noqa: BLE001
        result["error"] = repr(ex)
        result["passed"] = False
        result["flight_messages"] = link.msgs[-60:] if "link" in locals() else []
    finally:
        if "sender" in locals():
            sender.stop()
            result["gps_sent"] = sender.sent
            result["gps_gap_ms_max"] = max(sender.gaps) if sender.gaps else None
            result["gps_gap_ms_mean"] = round(sum(sender.gaps) / len(sender.gaps), 1) if sender.gaps else None
        rec.close()
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:
            proc.kill()
        with open(os.path.join(a.out, "result.json"), "w") as f:
            json.dump(result, f, indent=2, default=str)
        print(json.dumps({k: result.get(k) for k in ("passed", "error", "max_agl_m", "disarm_sim_s")}), flush=True)


if __name__ == "__main__":
    main()

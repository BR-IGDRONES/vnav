#!/usr/bin/env python3
"""A5 flight wrapper (Session 2). SITL ONLY, SYNTHETIC world, HONEST SIMULATION, not a flight result.

Runs the UNMODIFIED harness sim/v2/live.py on SITL instance 4 (port 5800) with three run-time substitutions
(all in this new file; live.py is not edited):
  1. Link.pump also takes the SITL truth attitude and body rates from SIM_STATE and feeds the causal 200 Hz
     simulated IMU (sim/v2/algo_a/imu_sim.py). Gyro bias is estimated from static samples on the ground.
  2. render_view applies the TRUE attitude to the nadir view (sim/v2/algo_a/attitude_render.py), so vehicle
     roll, pitch and yaw reach the camera. Applies to both VIO variants and to the VPS view.
  3. flow_displacement is either the interim flow (services/vio/core.py, no IMU) or the IMU-aided flow
     (services/vio/imu_aided.py), selected by --vio-variant.
Range (AGL) is the simulator truth in both variants (no rangefinder noise model yet; stated).

Usage: systemd-run --user --unit=vnav-a-<name> --collect -- python3 sim/v2/algo_a/vio_run.py \
          --vio-variant imu --mode nominal --vio-mode image --out <dir> --seed 7
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import functools  # noqa: E402
import math  # noqa: E402
from services.flight_memory.image_memory import VPS_BAND_MIN_AGL_M as VPS_BAND_LOW  # noqa: E402

import run_live_a  # noqa: E402,F401  (MUST stay: it moves the SITL launch to instance 4 and the link to port 5800)
from sim.v2 import live  # noqa: E402  (validated harness, not modified)
from services.vio.imu_aided import GyroBias, delta_rotation, flow_displacement_imu  # noqa: E402
from attitude_render import quat_to_R, render_attitude_crop  # noqa: E402
from services.vio.imu_aided import rectify_pair_crop, rectify_pair_chained, flow_points_chained  # noqa: E402
from services.vio.heading import HeadingHold, euler_zyx  # noqa: E402
from imu_sim import RATE_HZ, SimIMU, TruthSample  # noqa: E402

VARIANT = "interim"
_imu = SimIMU(seed=101)
_bias = GyroBias()
_imu_buf: list = []          # IMU samples not yet consumed by a frame interval, time ordered
_frame_t: list = []          # truth time of each rendered frame
_frame_R: list = []          # body attitude of each rendered frame
_stats = {"imu_samples": 0, "static_samples": 0, "imu_frames": 0, "no_imu_frames": 0}
_landed_now = {"on_ground": True}


def _pump(self, timeout, enu):
    end = time.time() + timeout
    if not _att_req["sent"] and not RENDER_ATT:
        _att_req["sent"] = True          # untilted render: nothing uses the FC attitude, so no ATTITUDE stream request
    if not _att_req["sent"]:
        # request the autopilot's own ATTITUDE at 20 Hz (the FC estimate is what the aircraft would have)
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component,
                                     live.mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                                     live.mavutil.mavlink.MAVLINK_MSG_ID_ATTITUDE, 50000, 0, 0, 0, 0, 0)
        _att_req["sent"] = True
    while True:
        msg = self.m.recv_match(blocking=True, timeout=max(0.001, end - time.time()))
        if msg is None:
            return
        t = msg.get_type()
        if t == "ATTITUDE":
            _att_hist.append((msg.time_boot_ms / 1000.0, msg.roll, msg.pitch, msg.yaw))
            if len(_att_hist) > 2000:
                del _att_hist[:500]
        elif t == "GLOBAL_POSITION_INT":
            self.t_boot = msg.time_boot_ms / 1000.0
        elif t == "SIM_STATE":
            e, n, _ = enu.to_enu(msg.lat_int / 1e7, msg.lon_int / 1e7, 0.0)
            agl = msg.alt - live.HOME[2]
            if self.t_boot is not None:
                self.truth = (e, n, agl, self.t_boot)
                q = [msg.q1, msg.q2, msg.q3, msg.q4]
                w = [msg.xgyro, msg.ygyro, msg.zgyro]
                a = [msg.xacc, msg.yacc, msg.zacc]
                _state["R"] = quat_to_R(q)
                new = _imu.add_truth(TruthSample(t=self.t_boot, q=np.array(q), w=np.array(w), a=np.array(a)))
                for s in new:
                    if _landed_now["on_ground"]:
                        _bias.feed_static(s.gyro)
                        _stats["static_samples"] += 1
                _imu_buf.extend(new)
                _stats["imu_samples"] += len(new)
                if OV_DRIVER["ov"] is not None:
                    OV_DRIVER["ov"].feed_imu(new)
        elif t == "HEARTBEAT":
            self.armed = bool(msg.base_mode & live.mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            self.mode = msg.custom_mode
        elif t == "EXTENDED_SYS_STATE":
            self.landed = msg.landed_state
            _landed_now["on_ground"] = (msg.landed_state == live.LANDED_ON_GROUND)
            if not _landed_now["on_ground"]:
                _bias.freeze()
        elif t == "STATUSTEXT":
            self.msgs.append(("text", round(time.time(), 2), msg.text.rstrip("\x00")))
        elif t == "COMMAND_ACK":
            self.msgs.append(("ack", round(time.time(), 2), msg.command, msg.result))
        if end - time.time() <= 0:
            return


_state = {"R": None, "R_vps": None}
_orig_render = live.render_view
_orig_flow = live.flow_displacement
VPS_ATT = "fc"                 # fc: autopilot ATTITUDE (default, honest); truth: diagnostic only
ROT_SRC = "gyro"               # gyro: IMU-integrated rotation (default, honest); truth: ORACLE diagnostic only
_att_hist: list = []           # (time_boot_s, roll, pitch, yaw) from the autopilot ATTITUDE message
_att_req = {"sent": False}
BIG_HW = (800, 1280)           # nadir canvas larger than the camera frame, so tilted frames have valid content
_frame_Rfc: list = []          # FC absolute attitude per frame (used by the fcrect variant)
_frame_Rtruth: list = []       # truth attitude per frame (ORACLE rectification diagnostic only)
RECT_ATT = "fc"                # fc: FC attitude (default); truth: ORACLE diagnostic only
COAST_MODEL = "legacy"         # legacy: as before; image: recalibrated for image VIO (coast_corr_frac 0.15, unknown 0.5 m)
VPS_GATE = "legacy"            # legacy: gate on the estimate sigma; combined: gate on estimate + fix covariance
OUTAGE_PAUSE = 0.0             # GPS_INPUT paused during a VIO outage for up to this long (0 = legacy)
RECT_MODE = "perframe"         # perframe: each frame with its own FC sample (old); chained: k-1 FC, k = k-1 FC x gyro
HEADING_MODE = "fc"            # fc: FC yaw in the rectification (legacy); vps: held VPS heading (A5 option A)
VELOCITY_MODE = "legacy"       # legacy: send VIO velocity; none: position-only GPS_INPUT (A5 option B)
BOOT_POS_ONLY = False          # True: boot with EK3_SRC1_VELXY NONE (A5 option B, boot parameter file)
HOLD = HeadingHold()
OV_DRIVER = {"ov": None, "align_t": None}
HPL_K = None                   # A2 protection-level multiplier (None = fusion default 6)
BORE = {"on": False, "obs": [], "slope": None, "hist": [], "out_dir": None, "ref": "estimate", "gps_noise": False}   # A1 online boresight (offset form)
F_USE = None          # A9: focal length used by the wrapper's VPS rectification and memory (None = simulator F_PX)
FOCAL = None          # A9 online focal calibrator (services/vio/focal_calib), enabled by --focal-calib
FOCAL_SWITCH = {"done": None}
MON = {"on": False, "mon": None, "out": None}     # A1 boresight monitor (services/vio/boresight_monitor), --monitor-cal
DRIFT = {"deg": 0.0, "t": None}                   # injected render boresight drift (diagnostic), --inject-drift-deg / --drift-at
SIM_T = {"t": 0.0}
def _f_use():
    return F_USE if F_USE is not None else live.F_PX
MEM = {"on": False, "kfs": [], "last_view": None, "last_R": None, "last_out": None, "log": [],
       "schedule": False, "reach": 80.0}   # A7 flight memory
RENDER_ATT = True              # False: error-model chain, untilted camera (the baseline render); no attitude in the VPS or memory   # OpenVINS bridge (variant ov), SYNTHETIC simulation only
_pending_heading = {"psi": None, "t": None}
_frame_pose: list = []         # per rendered frame: truth time, position, AGL and attitude matrix (pairing check)
_pair_log: list = []           # per tick: what the flow returned and why, crop size, features, both frames' poses
_att_stats = {"fc_frames": 0, "no_fc_frames": 0, "max_stale_s": 0.0, "truth_frames": 0}


def _euler_R(roll, pitch, yaw):
    """Body to NED rotation from ArduPilot Euler angles (ZYX), same convention as quat_to_R."""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _fc_R(t):
    """Autopilot attitude at truth time t: linear interpolation between the bracketing ATTITUDE samples (same
    SITL time base). Includes the autopilot's estimation error. None if no sample yet."""
    if not _att_hist or t is None:
        return None
    ts = [a[0] for a in _att_hist]
    import bisect
    k = bisect.bisect_right(ts, t)
    if k == 0:
        a0 = a1 = _att_hist[0]
        f = 0.0
    elif k >= len(_att_hist):
        a0 = a1 = _att_hist[-1]
        f = 0.0
        _att_stats["max_stale_s"] = max(_att_stats["max_stale_s"], round(t - a1[0], 3))
    else:
        a0, a1 = _att_hist[k - 1], _att_hist[k]
        f = (t - a0[0]) / max(a1[0] - a0[0], 1e-9)
    r, p, y = (a0[i] + f * (a1[i] - a0[i]) for i in (1, 2, 3))
    return _euler_R(r, p, y)


def _render(world, e, n, agl_m, f_px, size=(240, 320), boresight_deg=1.5, lighting_gain=1.0,
            lighting_offset=0.0):
    if DRIFT["t"] is not None and SIM_T["t"] >= DRIFT["t"]:
        boresight_deg = boresight_deg + DRIFT["deg"]     # injected drift (diagnostic); the monitor must alarm
    big = _orig_render(world, e, n, agl_m, f_px, size=BIG_HW, boresight_deg=boresight_deg,
                       lighting_gain=lighting_gain, lighting_offset=lighting_offset)
    R = _state["R"] if RENDER_ATT else None   # physical camera attitude (truth): the scene. Untilted when RENDER_ATT is off
    t = _tick_time()
    if R is not None:
        view = render_attitude_crop(big, R, f_px, size)     # camera frame cut from the attitude-warped big canvas
    else:
        view = big[(BIG_HW[0] - size[0]) // 2:(BIG_HW[0] + size[0]) // 2,
                   (BIG_HW[1] - size[1]) // 2:(BIG_HW[1] + size[1]) // 2].copy()
    _frame_Rfc.append(_fc_R(t))           # the estimator's absolute attitude for this frame (autopilot ATTITUDE)
    if OV_DRIVER["ov"] is not None and view.ndim == 2:
        ov = OV_DRIVER["ov"]
        res = ov.frame(t, view)
        if res is not None and res[0] and ov.align is None and _frame_Rfc[-1] is not None:
            yaw_fc = euler_zyx(_frame_Rfc[-1])[2]              # FC yaw (NED, clockwise from north) at initialisation
            ov.set_align_once(res[2], math.pi / 2.0 - yaw_fc)  # ENU math angle
            OV_DRIVER["align_t"] = t
    _frame_Rtruth.append(R)               # truth, kept for the oracle diagnostic only
    # attitude available to the estimator for the VPS rectification: the autopilot's (default) or truth (diagnostic)
    if VPS_ATT == "truth":
        R_v = R
        _att_stats["truth_frames"] += 1
    else:
        R_v = _fc_R(t) if RENDER_ATT else None
        _att_stats["fc_frames" if R_v is not None else "no_fc_frames"] += 1
    _state["R_vps"] = R_v
    MEM["last_view"] = view
    MEM["last_R"] = _fc_R(t) if RENDER_ATT else np.eye(3)
    _frame_t.append(t)
    _frame_R.append(R)
    _frame_pose.append({"t": t, "e": e, "n": n, "agl": agl_m,
                        "R": None if R is None else [float(x) for x in np.ravel(R)]})
    return view


def _tick_time():
    return _truth_t["t"]


_truth_t = {"t": None}


def _gyro_increment(t0, t1):
    """Body rotation increment from the gyro samples in (t0, t1], bias removed. None only if time elapsed but no
    samples arrived. A duplicate tick (t1 == t0: the same truth sample) elapsed no time: identity, not missing data."""
    seg = [s for s in _imu_buf if t0 < s.t <= t1 + 1e-9]
    while _imu_buf and _imu_buf[0].t <= t1 + 1e-9:
        _imu_buf.pop(0)
    if t1 <= t0 + 1e-12:
        return np.eye(3)
    if not seg:
        return None
    return delta_rotation(np.array([s.gyro for s in seg]), 1.0 / RATE_HZ, _bias.bias)


def _flow(prev, cur, agl, f_px, yaw, p):
    if VARIANT == "interim":
        return _orig_flow(prev, cur, agl, f_px, yaw, p)
    if VARIANT == "ov":
        from services.vio.core import VioOut
        ov = OV_DRIVER["ov"]
        if ov is None or ov.align is None or len(ov.log) < 2 or not ov.log[-1][1] or not ov.log[-2][1]:
            return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, 0)
        de, dn = ov.displacement_enu(ov.log[-2][2], ov.log[-1][2])
        return VioOut(True, "OK", "NONE", float(de), float(dn), 0)
    if VARIANT == "fcrect":
        from services.vio.core import VioOut
        Rlist = _frame_Rtruth if RECT_ATT == "truth" else _frame_Rfc
        pose_a = _frame_pose[-2] if len(_frame_pose) >= 2 else None
        pose_b = _frame_pose[-1] if len(_frame_pose) >= 2 else None
        entry = {"tick": len(_pair_log), "prev": pose_a, "cur": pose_b,
                 "identical_frames": bool(np.array_equal(prev, cur)), "crop_hw": None, "features": 0}
        if len(Rlist) < 2 or Rlist[-1] is None or Rlist[-2] is None:
            entry.update(status="invalid", reason="NO_FC_ATTITUDE")
            _pair_log.append(entry)
            return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, 0)
        if RECT_MODE == "points":
            # point-based chained rectification: features on the raw frames, mapped through the chained references
            dR = _gyro_increment(_frame_t[-2], _frame_t[-1])
            if dR is None:
                entry.update(status="invalid", reason="NO_IMU")
                _pair_log.append(entry)
                return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, 0)
            ref_prev = _frame_Rfc[-2]
            if HEADING_MODE == "vps":
                # option A: the reference yaw is the held VPS heading; FC yaw only as the initial value and fallback
                if HOLD.psi is None:
                    HOLD.init_from_fc(_frame_Rfc[-2], _frame_t[-2])
                HOLD.fallback_check(_frame_Rfc[-2], _frame_t[-2])
                ref_prev = HOLD.reference(_frame_Rfc[-2])
            r = flow_points_chained(prev, cur, ref_prev, dR, agl, f_px, p)
            if HEADING_MODE == "vps":
                HOLD.propagate(dR, _frame_t[-1])
            entry["crop_hw"] = [int(prev.shape[0]), int(prev.shape[1])]
            entry["features"] = int(r.features)
            if not r.ok:
                entry.update(status="invalid", reason=r.reason)
            elif abs(r.de_m) < 1e-12 and abs(r.dn_m) < 1e-12:
                entry.update(status="zero", reason="NONE", de_m=0.0, dn_m=0.0)
            else:
                entry.update(status="valid", reason="NONE", de_m=float(r.de_m), dn_m=float(r.dn_m))
            _pair_log.append(entry)
            return r
        if RECT_MODE == "chained":
            dR = _gyro_increment(_frame_t[-2], _frame_t[-1])
            if dR is None:
                entry.update(status="invalid", reason="NO_IMU")
                _pair_log.append(entry)
                return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, 0)
            pr, cr = rectify_pair_chained(prev, _frame_Rfc[-2], cur, dR, f_px)
        else:
            pr, cr = rectify_pair_crop(prev, Rlist[-2], cur, Rlist[-1], f_px)
        if pr is None:
            entry.update(status="invalid", reason="NO_VALID_CROP")
            _pair_log.append(entry)
            return VioOut(False, "DEGRADED", "NO_INPUT", 0.0, 0.0, 0)
        entry["crop_hw"] = [int(pr.shape[0]), int(pr.shape[1])]
        _stats["imu_frames"] += 1                       # counts rectified pairs for this variant
        r = _orig_flow(pr, cr, agl, f_px, 0.0, p)       # yaw 0: heading and tilt are removed by rectification
        entry["features"] = int(r.features)
        if not r.ok:
            entry.update(status="invalid", reason=r.reason)
        elif abs(r.de_m) < 1e-12 and abs(r.dn_m) < 1e-12:
            entry.update(status="zero", reason="NONE", de_m=0.0, dn_m=0.0)
        else:
            entry.update(status="valid", reason="NONE", de_m=float(r.de_m), dn_m=float(r.dn_m))
        _pair_log.append(entry)
        return r
    if len(_frame_t) < 2:
        return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, None)
    t0, t1 = _frame_t[-2], _frame_t[-1]
    if t0 is None or t1 is None:
        return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, None)
    # IMU samples in the interval (t0, t1]; keep only what is needed for later frames
    seg = [s for s in _imu_buf if t0 < s.t <= t1 + 1e-9]
    while _imu_buf and _imu_buf[0].t <= t1 + 1e-9:
        _imu_buf.pop(0)
    if not seg:
        if t1 <= t0:
            dR = np.eye(3)                   # no time elapsed: no rotation, same content
            _stats["imu_frames"] += 1
            return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, dR)
        _stats["no_imu_frames"] += 1
        return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, None)
    if ROT_SRC == "truth":
        # ORACLE DIAGNOSTIC ONLY: the between-frame rotation from the true SIM_STATE attitude, not from the IMU
        R0, R1 = _frame_R[-2], _frame_R[-1]
        if R0 is None or R1 is None:
            return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, None)
        dR = R0.T @ R1
        _stats["imu_frames"] += 1
        return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, dR)
    gyro = np.array([s.gyro for s in seg])
    dR = delta_rotation(gyro, 1.0 / RATE_HZ, _bias.bias)
    _stats["imu_frames"] += 1
    return flow_displacement_imu(prev, cur, agl, f_px, yaw, p, dR)


_orig_match = None


def _match_rectified(self, q, win):
    """VPS input rectification: the tilted view is rectified back to nadir before SIFT matching, using the
    estimator's attitude (default: the autopilot's ATTITUDE, time-aligned to the frame; includes its error).
    Truth attitude is used only with --vps-attitude truth (diagnostic, labelled)."""
    R = _state["R_vps"]
    if R is not None:
        from services.vio.imu_aided import rotation_homography
        h_q, w_q = q.shape[:2]
        f_q = _f_use() * w_q / 640.0                       # the view is 640 px wide before the VPS resize
        H = rotation_homography(R, f_q, w_q, h_q)
        q = cv2.warpPerspective(q, np.linalg.inv(H), (w_q, h_q), flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0)   # no mirrored content
    hom = _orig_match(self, q, win)
    if hom is not None and R is not None and HEADING_MODE == "vps" and hom.inliers >= 30:
        # heading measured by the match: the rectified query is rotated by the FC yaw error, so
        # heading_true = heading_fc + rotation_deg (sign measured offline). Applied only if the VPS gate accepts.
        from services.vps.backends import geometry_from_homography as _gfh
        rot = _gfh(hom.H, q.shape[1], live.MAP_R)["rotation_deg"]
        _pending_heading["psi"] = euler_zyx(R)[2] + math.radians(rot)   # R: the attitude used to rectify the query
        _pending_heading["t"] = _tick_time()
    return hom


def _bore_update(x, est):
    """A1 online boresight by regression (calibration climb). For each accepted VPS fix the offset fix - estimate is
    observed at its AGL. Fit offset = slope * AGL + intercept (east and north). The slope is tan(boresight) (the render
    shifts the view east by AGL * tan(boresight)); the intercept is a position bias and is NOT used as a correction.
    The history is written to disk after every update (out/boresight_history.jsonl) so a stopped flight keeps it."""
    import dataclasses
    if not (BORE["on"] and x.fix is not None and est is not None and x.agl_m is not None):
        return x
    raw_fix = x.fix                      # observe the RAW fix; the slope correction is applied after the observation
    if BORE.get("ref") == "gps":
        # GPS-available calibration: the reference position is GPS (SITL truth stands in for it; labelled)
        tl = _link_ref["link"].truth if _link_ref["link"] is not None else None
        if tl is None:
            return x
        ref_e, ref_n = tl[0], tl[1]
        if BORE.get("gps_noise"):
            # realistic GPS model (stated): horizontal white noise sigma 1.5 m per fix, and a wandering bias
            # (Ornstein-Uhlenbeck, stationary sigma 2 m, time constant 60 s) common to all fixes
            g = BORE["gps_state"]
            dt = 0.1 if g["t"] is None else max(0.0, tl[3] - g["t"])
            g["t"] = tl[3]
            tau, sb = 60.0, 2.0
            for k in (0, 1):
                g["bias"][k] = g["bias"][k] * (1.0 - dt / tau) + g["rng"].normal(0.0, sb * math.sqrt(2.0 * dt / tau))
            ref_e += g["bias"][0] + g["rng"].normal(0.0, 1.5)
            ref_n += g["bias"][1] + g["rng"].normal(0.0, 1.5)
    else:
        ref_e, ref_n = est.east_m, est.north_m
    BORE["obs"].append((x.agl_m, raw_fix[0] - ref_e, raw_fix[1] - ref_n))
    n = len(BORE["obs"])
    if n >= 20:
        a = np.array([o[0] for o in BORE["obs"]])
        if a.max() - a.min() >= 100.0:
            ye = np.array([o[1] for o in BORE["obs"]])
            A = np.column_stack([a, np.ones_like(a)])
            (slope, icpt), *_ = np.linalg.lstsq(A, ye, rcond=None)
            BORE["slope"] = float(slope)
            rec = {"t_s": x.t_s, "n_fixes": n, "agl_span_m": float(a.max() - a.min()),
                   "boresight_deg": math.degrees(math.atan(slope)), "intercept_m": float(icpt)}
            BORE["hist"].append(rec)
            outd = BORE.get("out_dir")
            if outd:
                with open(os.path.join(outd, "boresight_history.jsonl"), "a") as fh:
                    fh.write(json.dumps(rec) + "\n")
    if BORE["slope"] is not None:
        x = dataclasses.replace(x, fix=(raw_fix[0] - BORE["slope"] * x.agl_m, raw_fix[1], raw_fix[2]))
    return x


_orig_tick_mem = None


def _tick_with_memory(self, x):
    global F_USE
    SIM_T["t"] = x.t_s
    if MON["on"] and x.fix is not None and x.agl_m is not None and x.agl_m >= VPS_BAND_LOW and MEM.get("last_out") is not None:
        est_mon = MEM["last_out"]
        st = MON["mon"].add_fix(x.agl_m, x.fix[0] - est_mon.east_m)
        with open(os.path.join(MON["out"], "monitor_log.jsonl"), "a") as fh:
            fh.write(json.dumps({"t_s": x.t_s, "agl": x.agl_m, "status": st, "mean_deg": MON["mon"].mean_deg(),
                                 "w_eff_deg": getattr(MON["mon"], "w_eff", None)}) + "\n")
    if BORE["on"] and not MEM["on"]:
        return _tick_boresight_only(self, x)
    """A7: keyframes on the climb (estimate good, every 35 m), and below the VPS band a memory fix from the nearest
    keyframe, verified by the match (inliers) and a consistency gate. Every decision is logged with the truth."""
    import dataclasses
    from services.flight_memory.image_memory import make_keyframe, relative_displacement
    est = MEM["last_out"]
    img, R = MEM["last_view"], MEM["last_R"]
    t = x.t_s
    if MEM["on"] and est is not None and img is not None and R is not None and x.agl_m is not None and x.fix is None:
        if x.agl_m >= 60.0 and (MEM["schedule"] or est.sigma_h_m < 5.0):
            last = MEM["kfs"][-1] if MEM["kfs"] else None
            if last is None or math.hypot(est.east_m - last.e, est.north_m - last.n) >= 35.0:
                MEM["kfs"].append(make_keyframe(len(MEM["kfs"]), t, est.east_m, est.north_m, x.agl_m, _f_use(), img, R,
                                                sigma=est.sigma_h_m))
                MEM.setdefault("kf_truth", {})[MEM["kfs"][-1].idx] = (_link_ref["link"].truth if _link_ref["link"] is not None else None)
        if x.agl_m < VPS_BAND_LOW and MEM["kfs"]:
            # A7 selection (services/flight_memory core): nearest K keyframes in footprint reach, rate-limited ones skipped
            from services.flight_memory.image_memory import select_memory_fix
            lf = MEM.setdefault("last_fix", {})
            sel = select_memory_fix(
                MEM["kfs"], est.east_m, est.north_m, x.agl_m, _f_use(),
                try_match=lambda kf: relative_displacement(kf, img, R, x.agl_m, _f_use()),
                can_try=lambda kf: lf.get(kf.idx) is None or t - lf[kf.idx] >= 5.0)
            if sel is not None:
                kf, res, inl = sel
                tl_now = _link_ref["link"].truth if _link_ref["link"] is not None else None
                tl_kf = MEM.get("kf_truth", {}).get(kf.idx)
                focal_status = None
                focal_info = None
                if FOCAL is not None:
                    if tl_now is not None and tl_kf is not None:
                        d_true = math.hypot(tl_now[0] - tl_kf[0], tl_now[1] - tl_kf[1])
                        d_meas = math.hypot(res[0], res[1])
                        if d_meas > 0:
                            FOCAL.add_pair(d_meas * _f_use() / x.agl_m, x.agl_m, d_true)   # reference: truth distance (labelled)
                    r_f = FOCAL.estimate()
                    focal_status = r_f["status"]
                    focal_info = {"reason": r_f["reason"], "pairs": r_f["n"], "rel_spread": r_f.get("rel_spread"), "f_est": r_f["f_px"]}
                    if r_f["status"] == "CONVERGED" and FOCAL_SWITCH["done"] is None:
                        global F_USE
                        F_USE = r_f["f_px"]
                        FOCAL_SWITCH["done"] = t
                lf[kf.idx] = t
                cand = (kf.e + res[0], kf.n + res[1])
                d = math.hypot(cand[0] - est.east_m, cand[1] - est.north_m)
                gate = max(30.0, 3.0 * est.sigma_h_m)
                accepted = d <= gate
                tl = _link_ref["link"].truth if _link_ref["link"] is not None else None
                terr = None if tl is None else math.hypot(cand[0] - tl[0], cand[1] - tl[1])
                MEM["log"].append({"t_s": t, "kf": kf.idx, "inliers": inl, "cand_e": cand[0], "cand_n": cand[1],
                                   "est_e": est.east_m, "est_n": est.north_m, "jump_m": d, "gate_m": gate,
                                   "accepted": accepted, "focal": focal_status, "focal_info": focal_info, "f_use": _f_use(), "cand_err_truth_m": terr,
                                   "truth_e": None if tl is None else tl[0], "truth_n": None if tl is None else tl[1]})
                if accepted:
                    # never more certain than the keyframe: sigma = hypot(keyframe sigma, match sigma)
                    # bias allowance (0.5 m, stated): the relative-match systematic (about 0.05 m offline) plus the
                    # rectification attitude error; carried as the fix's systematic part (protection level allowance)
                    fix = (cand[0], cand[1], math.hypot(kf.sigma, 2.0 + 0.01 * math.hypot(res[0], res[1])), 0.5)
                    x = dataclasses.replace(x, fix=fix)
    x = _bore_update(x, est)
    out = _orig_tick_mem(self, x)
    MEM["last_out"] = out
    return out


def _tick_boresight_only(self, x):
    """Pipeline tick with only the A1 boresight estimator (memory off)."""
    est = MEM["last_out"]
    x = _bore_update(x, est)
    out = _orig_tick_mem(self, x)
    MEM["last_out"] = out
    return out


def main():
    global VARIANT, _orig_match, VPS_ATT, ROT_SRC, HPL_K, _orig_tick_mem
    global RECT_ATT, RECT_MODE
    if "--rect-mode" in sys.argv:
        k = sys.argv.index("--rect-mode")
        RECT_MODE = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if RECT_MODE not in ("perframe", "chained", "points"):
        raise SystemExit("--rect-mode must be perframe, chained or points")
    global OUTAGE_PAUSE
    if "--outage-pause" in sys.argv:
        k = sys.argv.index("--outage-pause")
        OUTAGE_PAUSE = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    if "--rect-attitude" in sys.argv:
        k = sys.argv.index("--rect-attitude")
        RECT_ATT = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if RECT_ATT not in ("fc", "truth"):
        raise SystemExit("--rect-attitude must be fc or truth")
    global COAST_MODEL, VPS_GATE
    if "--coast-model" in sys.argv:
        k = sys.argv.index("--coast-model")
        COAST_MODEL = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if COAST_MODEL not in ("legacy", "image"):
        raise SystemExit("--coast-model must be legacy or image")
    if "--vps-gate" in sys.argv:
        k = sys.argv.index("--vps-gate")
        VPS_GATE = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if VPS_GATE not in ("legacy", "combined"):
        raise SystemExit("--vps-gate must be legacy or combined")
    if "--rotation-source" in sys.argv:
        k = sys.argv.index("--rotation-source")
        ROT_SRC = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if ROT_SRC not in ("gyro", "truth"):
        raise SystemExit("--rotation-source must be gyro or truth")
    if "--vio-variant" in sys.argv:
        k = sys.argv.index("--vio-variant")
        VARIANT = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if VARIANT not in ("interim", "imu", "fcrect", "ov"):
        raise SystemExit("--vio-variant must be interim, imu, fcrect or ov")
    if "--vps-attitude" in sys.argv:
        k = sys.argv.index("--vps-attitude")
        VPS_ATT = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if VPS_ATT not in ("fc", "truth"):
        raise SystemExit("--vps-attitude must be fc or truth")
    # Guard: never fly unless this lane's SITL launch and flight URL are in place (ports 5800-5839 only).
    if live.start_sitl is not run_live_a.start_sitl_a or live.connect is not run_live_a.connect_a:
        raise SystemExit("refusing to run: SITL launch / connect is not the Session 2 instance-4 lane")
    run_live_a._own_unit()                                # must be inside a vnav-a-* unit (fail closed)
    from services.vps.backends import SiftBackend
    global _orig_match
    _orig_match = SiftBackend.match
    SiftBackend.match = _match_rectified                   # VPS sees the rectified (nadir) view
    global RENDER_ATT
    if "--no-render-attitude" in sys.argv:
        RENDER_ATT = False
        sys.argv.remove("--no-render-attitude")
    if "--memory-schedule" in sys.argv:
        MEM["schedule"] = True
        sys.argv.remove("--memory-schedule")
    global F_USE, FOCAL
    if "--monitor-cal" in sys.argv:
        k = sys.argv.index("--monitor-cal")
        cal = json.load(open(sys.argv[k + 1]))
        del sys.argv[k:k + 2]
        from services.vio.boresight_monitor import BoresightMonitor
        MON["on"] = True
        MON["mon"] = BoresightMonitor(cal["boresight_deg"], cal["half_width_deg"], cal["intercept_m"])
        MON["out"] = sys.argv[sys.argv.index("--out") + 1]
    if "--inject-drift-deg" in sys.argv:
        k = sys.argv.index("--inject-drift-deg")
        DRIFT["deg"] = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
        k = sys.argv.index("--drift-at")
        DRIFT["t"] = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    if "--wrong-focal-frac" in sys.argv:
        k = sys.argv.index("--wrong-focal-frac")
        F_USE = live.F_PX * float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    if "--focal-calib" in sys.argv:
        sys.argv.remove("--focal-calib")
        from services.vio.focal_calib import FocalCalibrator
        FOCAL = FocalCalibrator(_f_use())
    if "--memory-reach" in sys.argv:
        k = sys.argv.index("--memory-reach")
        MEM["reach"] = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    if "--bore-reference" in sys.argv:
        k = sys.argv.index("--bore-reference")
        BORE["ref"] = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if "--gps-noise" in sys.argv:
        sys.argv.remove("--gps-noise")
        BORE["gps_noise"] = True
        BORE["gps_state"] = {"t": None, "bias": [0.0, 0.0], "rng": np.random.default_rng(42)}
    if "--boresight-online" in sys.argv:
        BORE["on"] = True
        BORE["out_dir"] = sys.argv[sys.argv.index("--out") + 1]
        sys.argv.remove("--boresight-online")
        from sim.v2.pipeline import Pipeline as _PLB
        if _orig_tick_mem is None:
            _orig_tick_mem = _PLB.tick
            _PLB.tick = _tick_with_memory
    if "--memory" in sys.argv:
        MEM["on"] = True
        sys.argv.remove("--memory")
        from sim.v2.pipeline import Pipeline as _PLM
        _orig_tick_mem = _PLM.tick
        _PLM.tick = _tick_with_memory
    if VARIANT == "ov":
        from ov_driver import OvDriver
        out_dir = sys.argv[sys.argv.index("--out") + 1]
        os.makedirs(out_dir, exist_ok=True)
        OV_DRIVER["ov"] = OvDriver(log_path=os.path.join(out_dir, "ov_bridge.log"))
    if OUTAGE_PAUSE > 0:
        from sim.v2.pipeline import Pipeline as _P
        live.Pipeline = functools.partial(_P, outage_pause_s=OUTAGE_PAUSE)
    if COAST_MODEL == "image" or HPL_K is not None:
        from services.fusion.core import FusionParams
        kw = {}
        if COAST_MODEL == "image":
            kw.update(coast_corr_frac=0.15, coast_unknown_sd_m=0.5)
        if HPL_K is not None:
            kw.update(hpl_k=HPL_K)          # A2: protection level multiplier of sigma (default 6 in fusion)
        live.FusionParams = functools.partial(FusionParams, **kw)
    global HEADING_MODE, VELOCITY_MODE, BOOT_POS_ONLY
    if "--hpl-k" in sys.argv:
        k = sys.argv.index("--hpl-k")
        HPL_K = float(sys.argv[k + 1])
        del sys.argv[k:k + 2]
    for flag, key in (("--heading", "HEADING_MODE"), ("--velocity-mode", "VELOCITY_MODE")):
        if flag in sys.argv:
            k = sys.argv.index(flag)
            globals()[key] = sys.argv[k + 1]
            del sys.argv[k:k + 2]
    if "--boot-position-only" in sys.argv:
        BOOT_POS_ONLY = True
        sys.argv.remove("--boot-position-only")
    if HEADING_MODE not in ("fc", "vps") or VELOCITY_MODE not in ("legacy", "none"):
        raise SystemExit("--heading must be fc or vps; --velocity-mode must be legacy or none")
    if BOOT_POS_ONLY:
        live.DEFAULTS = live.DEFAULTS + "," + os.path.join(HERE, "boot_position_only.parm")
    if VELOCITY_MODE == "none":
        from sim.v2.pipeline import Pipeline as _P2
        live.Pipeline = functools.partial(_P2, velocity_mode="none", outage_pause_s=OUTAGE_PAUSE)
    if VPS_GATE == "combined":
        _orig_verify = live.verify

        def _verify_combined(m, agl_m, grazing_deg, prior_e, prior_n, prior_sigma_m, fix_e, fix_n, p):
            # fix sigma as the harness forms it after verify: hypot(max(2, 0.5 est), agl * tan(bore_unc))
            sig_fix = math.hypot(max(2.0, 0.5 * prior_sigma_m), agl_m * math.tan(math.radians(0.2)))
            comb = math.hypot(prior_sigma_m, sig_fix)
            return _orig_verify(m, agl_m, grazing_deg, prior_e, prior_n, comb, fix_e, fix_n, p)
        live.verify = _verify_combined
    if HEADING_MODE == "vps":
        _verify_before_heading = live.verify

        def _verify_heading(*a, **k):
            v = _verify_before_heading(*a, **k)
            if v.accepted and _pending_heading["psi"] is not None:
                HOLD.update_vps(_pending_heading["psi"], _pending_heading["t"])
            _pending_heading["psi"] = None
            return v
        live.verify = _verify_heading
    live.Link.pump = _pump
    live.render_view = _render_time_wrapper
    live.flow_displacement = _flow
    try:
        live.main()
    finally:
        if OV_DRIVER["ov"] is not None:
            try:
                OV_DRIVER["ov"].close()
            except Exception:  # noqa: BLE001
                pass
        out = None
        if "--out" in sys.argv:
            out = sys.argv[sys.argv.index("--out") + 1]
        if out and os.path.exists(os.path.join(out, "result.json")):
            p = os.path.join(out, "result.json")
            r = json.load(open(p))
            if VARIANT == "fcrect":
                r["vio_variant"] = "fcrect (each frame rectified with its FC absolute attitude; flow with yaw 0)"
                r["labels"] = ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION",
                               "image VIO, FC-attitude rectification", "not a flight result"]
            elif VARIANT == "imu":
                r["vio_variant"] = "imu (IMU-aided rotation, range-aided scale)"
                r["labels"] = ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION",
                               "image VIO with SYNTHETIC 200 Hz IMU", "not a flight result"]
            else:
                r["vio_variant"] = "interim (flow, no IMU)"
            r["attitude_in_render"] = True
            if VPS_ATT == "fc":
                r["vps_input"] = "rectified to nadir before SIFT; attitude = FC attitude (autopilot ATTITUDE, time-aligned)"
            else:
                r["vps_input"] = "rectified to nadir before SIFT; attitude = TRUTH (DIAGNOSTIC ONLY, not for claims)"
            r["rotation_source"] = ROT_SRC
            r["rect_attitude"] = RECT_ATT
            r["rect_mode"] = RECT_MODE
            r["coast_model"] = COAST_MODEL
            r["heading_mode"] = HEADING_MODE
            r["render_attitude"] = RENDER_ATT
            r["boresight_online"] = BORE["on"]
            if BORE["on"]:
                r["boresight_hist"] = BORE["hist"]
                r["boresight_final_deg"] = BORE["hist"][-1]["boresight_deg"] if BORE["hist"] else None
            if MEM["on"]:
                r["memory"] = {"keyframes": len(MEM["kfs"]), "decisions": len(MEM["log"]),
                               "accepted": sum(1 for m in MEM["log"] if m["accepted"])}
                with open(os.path.join(out, "memory_log.jsonl"), "w") as fh:
                    for m in MEM["log"]:
                        fh.write(json.dumps(m) + "\n")
            if VARIANT == "ov":
                r["vio_variant"] = "ov (OpenVINS 6948812 image VIO, static init, fixed ENU alignment at init; SYNTHETIC)"
                r["labels"] = ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION", "OpenVINS (GPLv3, internal)", "not a flight result"]
                r["ov_align_t_sim"] = OV_DRIVER["align_t"]
                r["ov_init_frames"] = sum(1 for e in OV_DRIVER["ov"].log if e[1]) if OV_DRIVER["ov"] else 0
            r["velocity_mode"] = VELOCITY_MODE
            r["boot_position_only"] = BOOT_POS_ONLY
            r["outage_pause_s"] = OUTAGE_PAUSE
            r["vps_gate"] = VPS_GATE
            if RECT_ATT == "truth":
                r["rect_attitude_note"] = "ORACLE DIAGNOSTIC: fcrect rectification with TRUE attitude; not an honest result"
            if ROT_SRC == "truth":
                r["rotation_source_note"] = "ORACLE DIAGNOSTIC: between-frame rotation from true SIM_STATE attitude; not an honest result"
            r["vps_attitude_source"] = VPS_ATT
            r["vps_attitude_stats"] = dict(_att_stats)
            r["imu_stats"] = dict(_stats)
            r["imu_model"] = {"rate_hz": RATE_HZ, "nd_gyro_rad_s_rthz": 3.5e-4, "nd_accel_m_s2_rthz": 0.02,
                              "gyro_bias0_sig_rad_s": 0.003, "gyro_bias_rw_rad_s_rts": 1e-5}
            json.dump(r, open(p, "w"), indent=2, sort_keys=True)
            with open(os.path.join(out, "pairing.jsonl"), "w") as fh:
                for row in _pair_log:
                    fh.write(json.dumps(row) + "\n")


def _render_time_wrapper(world, e, n, agl_m, f_px, size=(240, 320), boresight_deg=1.5, lighting_gain=1.0,
                         lighting_offset=0.0):
    # the truth time of this tick is the harness link time base; read it from the live link state
    _truth_t["t"] = _current_link_t()
    return _render(world, e, n, agl_m, f_px, size=size, boresight_deg=boresight_deg,
                   lighting_gain=lighting_gain, lighting_offset=lighting_offset)


_link_ref = {"link": None}


def _current_link_t():
    link = _link_ref["link"]
    return link.truth[3] if link is not None and link.truth is not None else None


_orig_link_init = live.Link.__init__


def _link_init(self, m):
    _orig_link_init(self, m)
    _link_ref["link"] = self


live.Link.__init__ = _link_init

if __name__ == "__main__":
    main()

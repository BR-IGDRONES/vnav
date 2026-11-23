"""Closed-loop SITL run: ArduCopter 4.7.3 SITL (SITL physics, headless) flies a guided route at ~160 m AGL.
Each tick: read SIM_STATE truth -> render the downward view (OV9281 2.8 mm calculated profile, 1280x800)
-> VIO (C) -> VPS (D, every 10th frame) -> particle filter (E) -> health (G) -> GPS_INPUT (F) as the only
position source. Truth is never given to the estimator.

Labels: SITL + SYNTHETIC world + calculated profile. Nothing is sent to a real flight controller.
Usage: python3 -I sitl/closed_loop.py --name nominal [--drop 0.25] [--lost-from 60 --lost-for 30]
       [--stream-stop 60] [--honest]
"""
import argparse, glob, json, math, os, shutil, sys, time
sys.path.insert(0, "/home/jetson/vnav/src")
import cv2
import numpy as np
from pymavlink import mavutil

import vnav_sitl as s
import vnav_mavlink as vm
import vnav_geo
import vnav_profile as vpf
import vnav_vio as vio
import vnav_vps as vp
import vnav_pf as pf
import vnav_health as vh
import vnav_world as vw

HOME = (12.9716, 77.5946, 920.0)
ENU = vnav_geo.LocalENU(*HOME)
ROUTE = [(600.0, 0.0), (600.0, 300.0), (0.0, 300.0), (0.0, 0.0)]     # ENU from home, ~1.5 km
CRUISE_AGL = 160.0
MAP_R = 0.5                                                             # metres per map px
WORLD_PX = 3000
E0, N_TOP = -750.0, 750.0
GUIDED, LAND = 4, 9
GPS_HZ = 5.0
LOOP_DT = 0.1
POS_ONLY_MASK = 3576
VEL_ACC_MPS = 0.3          # assumed VIO velocity accuracy (not yet measured; labelled)                                                    # position-only setpoint


def gps_week_ms(unix_s):
    gps_s = unix_s - 315964800 + 18
    return int(gps_s // 604800), int((gps_s % 604800) * 1000)


def honest_view(world, rng):
    """Drone view differs from the map: gamma/brightness, blur, a shadow band, small geometric warp (SYNTHETIC)."""
    img = world.astype(np.float32) / 255.0
    img = np.power(img, 0.8) * 230.0 + 20.0
    img = cv2.GaussianBlur(img, (0, 0), 1.0)
    h, w = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    shadow = (xx + yy) > 1500
    img[shadow] *= 0.85
    ph = rng.uniform(0, 2 * math.pi)
    mx = xx + 1.0 * np.sin(yy / 90.0 + ph)
    my = yy + 1.0 * np.cos(xx / 120.0 + ph)
    img = cv2.remap(img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR)
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--drop", type=float, default=0.0, help="share of VPS fixes removed")
    ap.add_argument("--lost-from", type=float, default=None, help="s after route start: force LOST (no-fix)")
    ap.add_argument("--lost-for", type=float, default=0.0)
    ap.add_argument("--stream-stop", type=float, default=None, help="s after route start: stop GPS_INPUT entirely")
    ap.add_argument("--honest", action="store_true", help="map/view difference, VIO scale and heading bias, AGL error, boresight, timestamp jitter")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    out = os.path.expanduser(f"~/vnav/logs/closed_loop/{args.name}")
    os.makedirs(out, exist_ok=True)

    prof = vpf.load_profile("OV9281_2p8mm_calculated")
    h_min, h_max, fpx = vp.vps_band(prof, MAP_R)
    W, H = prof["config"]["width"], prof["config"]["height"]
    cx, cy = prof["intrinsics"]["cx_px"], prof["intrinsics"]["cy_px"]
    K = np.array([[fpx, 0, cx], [0, fpx, cy], [0, 0, 1.0]])

    world_map, _ = vw.make_world(size_px=(WORLD_PX, WORLD_PX), r_m_per_px=MAP_R, seed=1)
    world_view = honest_view(world_map, rng) if args.honest else world_map

    m = s.connect()
    mav = vm.make_mav()
    matcher = vp.SiftMatcher()
    v = vio.InterimVio(fpx, track_scale=0.5, E0=0.0, N0=0.0)
    filt = pf.ParticleFilter(n=600, init_EN=(0.0, 0.0), init_sigma_m=5.0, seed=args.seed + 1)
    buf = pf.PoseBuffer(max_seconds=10.0)
    hm = vh.HealthMonitor((h_min, h_max))

    ticks = open(os.path.join(out, "ticks.jsonl"), "w")
    events = []
    acks = {}
    truth = None; ekf = None; est_status = None; mode_now = None; last_mode = None
    gps_sent_t = []; latencies = []; vps_attempt = vps_ok = 0
    pending = []
    biasE = biasN = 0.0
    pE = pN = 0.0
    last_gps = 0.0; phase = "pre"; t_phase = time.monotonic()
    arm_tries = 0
    route_i = 0; route_t0 = None; k = 0; prev_truth = None; vel_hist = []; last_fix_t = None
    lost_forced = False; stream_up = True; stream_stop_at = None
    agl_bias = 1.0 if args.honest else 0.0
    roll_off = math.radians(1.5) if args.honest else 0.0
    pitch_off = math.radians(1.0) if args.honest else 0.0
    scale_bias = 1.015 if args.honest else 1.0
    heading_bias = math.radians(1.0) if args.honest else 0.0
    jitter_sd = 0.010 if args.honest else 0.0

    def drain():
        nonlocal truth, ekf, est_status, mode_now
        while True:
            x = m.recv_match(blocking=False)
            if x is None:
                break
            ty = x.get_type()
            if ty == "SIM_STATE":
                truth = (x.lat / 1e7, x.lon / 1e7, x.alt, x.roll, x.pitch, x.yaw, time.monotonic())
            elif ty == "GLOBAL_POSITION_INT":
                ekf = (x.lat / 1e7, x.lon / 1e7, x.alt / 1000.0)
            elif ty == "ESTIMATOR_STATUS":
                est_status = {"flags": x.flags, "pos_h_ratio": round(x.pos_horiz_ratio, 3),
                              "pos_h_acc": round(x.pos_horiz_accuracy, 3), "vel_ratio": round(x.vel_ratio, 3),
                              "pos_v_ratio": round(x.pos_vert_ratio, 3)}
            elif ty == "HEARTBEAT":
                mode_now = x.custom_mode
            elif ty == "STATUSTEXT":
                events.append({"t": round(time.monotonic() - t_start, 2), "type": "statustext", "text": x.text})
            elif ty == "COMMAND_ACK":
                acks[x.command] = x.result

    def send_home_fix(alt=None):
        now = time.time(); wk, ms = gps_week_ms(now)
        alt_m = HOME[2] if alt is None else alt
        msg = vm.build_gps_input(mav, int(now * 1e6), HOME[0], HOME[1], alt_m, 0.5, 0.75, 0.0, 0.0, 0.0,
                                 "GOOD", 10, gps_week=wk, gps_ms=ms, ignore_vertical=True, speed_acc_mps=0.1)
        m.mav.send(msg)

    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, 108, 50000, 0, 0, 0, 0, 0)   # SIM_STATE truth 20 Hz
    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, 230, 200000, 0, 0, 0, 0, 0)
    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, 193, 200000, 0, 0, 0, 0, 0)
    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, 33, 100000, 0, 0, 0, 0, 0)
    t_start = time.monotonic()
    last_tick = t_start
    route_end_reason = None

    while True:
        loop_start = time.monotonic()
        drain()
        if phase != "pre" and time.monotonic() - t_start > 420:
            route_end_reason = "timeout"; break
        # ----- state machine
        if phase == "pre":
            if loop_start - last_gps >= 1 / GPS_HZ:
                send_home_fix(); last_gps = loop_start
            if loop_start - t_phase > 25:
                m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, 1, GUIDED, 0, 0, 0, 0, 0)
                phase, t_phase = "mode", loop_start
        elif phase == "mode":
            if loop_start - last_gps >= 1 / GPS_HZ:
                send_home_fix(); last_gps = loop_start
            if loop_start - t_phase > 2:
                m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
                phase, t_phase = "arm", loop_start
        elif phase == "arm":
            if loop_start - last_gps >= 1 / GPS_HZ:
                send_home_fix(); last_gps = loop_start
            if acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM) == 0:
                m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, 0, CRUISE_AGL)
                phase, t_phase = "climb", loop_start
            elif loop_start - t_phase > 4:
                arm_tries += 1
                if arm_tries > 6:
                    route_end_reason = f"arm not accepted after {arm_tries - 1} tries: {acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM)}"; break
                acks.pop(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, None)
                m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
                t_phase = loop_start
        elif phase == "climb":
            if loop_start - last_gps >= 1 / GPS_HZ:
                # simulated baro altitude (truth + noise): same measurement model as the chain
                send_home_fix(truth[2] + rng.normal(0, 0.15) if truth is not None else None); last_gps = loop_start
            if truth is not None and loop_start - t_phase >= 2.0:
                dE_, dN_, _ = ENU.from_geodetic(truth[0], truth[1], truth[2])
                eE_ = eN_ = None
                if ekf is not None:
                    print("CLIMB", round(loop_start - t_start, 1), [round(dE_, 1), round(dN_, 1), round(truth[2] - HOME[2], 1)], None if eE_ is None else [round(eE_, 1), round(eN_, 1)], flush=True)
                    eE_, eN_, _ = ENU.from_geodetic(ekf[0], ekf[1], ekf[2])
                events.append({"t": round(loop_start - t_start, 2), "type": "climb_dbg", "truth_EN_U": [round(dE_, 1), round(dN_, 1), round(truth[2] - HOME[2], 1)],
                               "ekf_EN": None if eE_ is None else [round(eE_, 1), round(eN_, 1)]})
                t_phase = loop_start
            if truth is not None and truth[2] - HOME[2] >= 150.0:
                phase = "route"; route_t0 = loop_start; t_phase = loop_start
                events.append({"t": round(loop_start - t_start, 2), "type": "route_start"})
        elif phase == "route":
            # guided waypoint, position-only setpoint
            if truth is not None:
                tE, tN, _ = ENU.from_geodetic(truth[0], truth[1], truth[2])
                wE, wN = ROUTE[route_i]
                if math.hypot(wE - tE, wN - tN) < 10.0:
                    route_i += 1
                    if route_i >= len(ROUTE):
                        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, 1, LAND, 0, 0, 0, 0, 0)
                        phase, t_phase = "land", loop_start
                        events.append({"t": round(loop_start - t_start, 2), "type": "route_done_land"})
                if phase == "route" and (loop_start - t_phase >= 1.0):
                    wE, wN = ROUTE[route_i]
                    wlat, wlon, _ = ENU.to_geodetic(wE, wN, 0.0)
                    m.mav.set_position_target_global_int_send(0, m.target_system, m.target_component,
                        mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT, POS_ONLY_MASK,
                        int(round(wlat * 1e7)), int(round(wlon * 1e7)), CRUISE_AGL, 0, 0, 0, 0, 0, 0, 0, 0)
                    t_phase = loop_start
        elif phase == "land":
            if loop_start - t_phase > 60 or (truth is not None and truth[2] - HOME[2] < 1.0 and loop_start - t_phase > 15):
                break
        # ----- chain (route phase only), plus GPS_INPUT in every phase
        chain_on = phase in ("route", "land")
        if chain_on and truth is not None:
            t_now_mono = time.monotonic()
            rel = t_now_mono - route_t0
            tE, tN, _ = ENU.from_geodetic(truth[0], truth[1], truth[2])
            tU = truth[2] - HOME[2]
            if prev_truth is not None:
                dt_t = max(1e-3, truth[6] - prev_truth[6])
                tvE = (tE - prev_truth[0]) / dt_t; tvN = (tN - prev_truth[1]) / dt_t
            else:
                tvE = tvN = 0.0
            prev_truth = (tE, tN, truth[2], None, None, None, truth[6])
            t_frame_ns = int((t_now_mono + rng.normal(0, jitter_sd)) * 1e9)
            agl_meas = tU + agl_bias + rng.normal(0, 0.3 if args.honest else 0.15)
            tU_meas = agl_meas
            img = vw.render_view(world_view, E0, N_TOP, MAP_R, K, (W, H), (tE, tN, tU),
                                 roll=truth[3] + roll_off, pitch=truth[4] + pitch_off, yaw=0.0,
                                 ground_speed=(tvE, tvN), exposure_s=0.002, noise_sd=2.0, seed=args.seed * 100000 + k)
            vs, dE, dN = v.process(img, t_frame_ns, agl_meas)
            # VIO error model: scale drift and heading bias (honest mode); identity otherwise
            ch, sh = math.cos(heading_bias), math.sin(heading_bias)
            dE2 = scale_bias * (ch * dE - sh * dN); dN2 = scale_bias * (sh * dE + ch * dN)
            filt.predict(dE2, dN2)
            pE += dE2; pN += dN2
            buf.add(t_frame_ns, pE, pN)
            vel_hist.append((dE2, dN2, LOOP_DT)); vel_hist = vel_hist[-5:]
            vE_est = sum(a for a, _, _ in vel_hist) / (LOOP_DT * len(vel_hist))
            vN_est = sum(b for _, b, _ in vel_hist) / (LOOP_DT * len(vel_hist))
            # deliver fixes from the previous tick (one tick of transport latency + measured compute)
            still = []
            for (t_f_ns, fx, t_arr_mono) in pending:
                if fx.accepted:
                    status, _, _ = filt.apply_fix(t_frame_ns, fx.E, fx.N, fx.sigma_m, t_f_ns, buf)
                    if status == "accepted":
                        last_fix_t = time.monotonic()
            pending = still
            if k % 10 == 0:
                vps_attempt += 1
                drop = rng.random() < args.drop
                if not drop:
                    est0 = filt.estimate(t_frame_ns)
                    tv0 = time.monotonic()
                    fx = vp.localize(img, t_frame_ns, agl_meas, prof, MAP_R, world_map, E0, N_TOP,
                                     (est0.E, est0.N), max(est0.sigma_m, 5.0), matcher=matcher)
                    vps_compute_ms = (time.monotonic() - tv0) * 1000
                    if fx.accepted:
                        vps_ok += 1
                    pending.append((t_frame_ns, fx, time.monotonic()))
                else:
                    vps_compute_ms = 0.0
            est = filt.estimate(t_frame_ns)
            fix_age = None if last_fix_t is None else time.monotonic() - last_fix_t
            input_age = 0.0
            if args.stream_stop is not None and rel >= args.stream_stop:
                if stream_stop_at is None:
                    stream_stop_at = time.monotonic(); events.append({"t": round(time.monotonic() - t_start, 2), "type": "stream_stopped"})
                input_age = time.monotonic() - stream_stop_at
            hs = hm.evaluate(t_frame_ns, est.sigma_m, est.multimodal, vs.flag, fix_age, agl_meas, input_age)
            state = hs.state
            if args.lost_from is not None and args.lost_from <= rel < args.lost_from + args.lost_for:
                if not lost_forced:
                    lost_forced = True; events.append({"t": round(time.monotonic() - t_start, 2), "type": "forced_lost_on"})
                state = "LOST"
            elif lost_forced:
                lost_forced = False; events.append({"t": round(time.monotonic() - t_start, 2), "type": "forced_lost_off"})
            # GPS_INPUT
            send_now = (args.stream_stop is None or rel < args.stream_stop) and time.monotonic() - last_gps >= 1 / GPS_HZ
            ekf_err = None
            if ekf is not None:
                eE, eN, _ = ENU.from_geodetic(ekf[0], ekf[1], ekf[2])
                ekf_err = math.hypot(eE - tE, eN - tN)
            if send_now:
                lat, lon, _ = ENU.to_geodetic(est.E, est.N, 0.0)
                now = time.time(); wk, ms = gps_week_ms(now)
                msg = vm.build_gps_input(mav, int(t_frame_ns // 1000), lat, lon, HOME[2] + tU_meas, max(est.sigma_m, 0.5),
                                         max(est.sigma_m, 0.5) * 1.5, vE_est, vN_est, 0.0, state, 10,
                                         gps_week=wk, gps_ms=ms, ignore_vertical=True, speed_acc_mps=VEL_ACC_MPS)
                m.mav.send(msg)
                t_sent = time.monotonic()
                last_gps = t_sent
                gps_sent_t.append(t_sent)
                latencies.append((t_sent - t_now_mono) * 1000)
            rec = {"t": round(rel, 3), "truth_E": round(tE, 3), "truth_N": round(tN, 3), "truth_U": round(tU, 2),
                   "pf_E": round(est.E, 3), "pf_N": round(est.N, 3), "pf_sigma": round(est.sigma_m, 3),
                   "pf_err": round(math.hypot(est.E - tE, est.N - tN), 3), "health": state, "vio_flag": vs.flag,
                   "ekf_err": None if ekf_err is None else round(ekf_err, 3),
                   "ekf_E": None if ekf is None else round(eE, 3), "ekf_N": None if ekf is None else round(eN, 3),
                   "est_status": est_status, "mode": mode_now, "sent": bool(send_now),
                   "vps_compute_ms": round(vps_compute_ms, 1) if k % 10 == 0 else None}
            ticks.write(json.dumps(rec) + "\n")
            k += 1
        elif truth is not None and phase != "pre":
            pass
        if phase in ("pre", "mode", "arm", "climb", "route") and not chain_on:
            pass
        # keep the GPS_INPUT stream alive during climb and land (home point, no chain yet)
        if phase in ("climb", "land") and not chain_on:
            pass
        dt_sleep = LOOP_DT - (time.monotonic() - loop_start)
        if dt_sleep > 0:
            time.sleep(dt_sleep)
    ticks.close()
    # ---- summary
    stop_reason = route_end_reason or "completed"
    recs = [json.loads(l) for l in open(os.path.join(out, "ticks.jsonl"))]
    rr = [r for r in recs if r["health"] is not None]
    def pct(a, q):
        return float(np.percentile(a, q)) if len(a) else None
    pf_err = [r["pf_err"] for r in rr]
    ekf_err = [r["ekf_err"] for r in rr if r["ekf_err"] is not None]
    cover = [1 if r["pf_err"] <= 2 * r["pf_sigma"] else 0 for r in rr]
    ekf_steps = [abs(rr[i]["ekf_E"] - rr[i - 1]["ekf_E"]) + 0 for i in range(1, len(rr)) if rr[i].get("ekf_E") is not None and rr[i - 1].get("ekf_E") is not None]
    jumps = []
    for i in range(1, len(rr)):
        a, b = rr[i - 1], rr[i]
        if a.get("ekf_E") is not None and b.get("ekf_E") is not None:
            jumps.append(math.hypot(b["ekf_E"] - a["ekf_E"], b["ekf_N"] - a["ekf_N"]))
    gps_rate = None
    if len(gps_sent_t) > 1:
        gps_rate = round((len(gps_sent_t) - 1) / (gps_sent_t[-1] - gps_sent_t[0]), 2)
    # dataflash log copy: newest BIN written during this run
    bins = sorted(glob.glob(os.path.expanduser("~/ardupilot/logs/*.BIN")), key=os.path.getmtime)
    bin_copy = None
    if bins and os.path.getmtime(bins[-1]) >= t_start - 5:
        bin_copy = os.path.join(out, "dataflash.BIN")
        shutil.copy(bins[-1], bin_copy)
    summary = {"name": args.name, "labels": ["SITL", "SYNTHETIC world", "calculated OV9281 2.8 mm profile",
                                             "honest error model" if args.honest else "no injected errors"],
               "stop_reason": stop_reason, "ticks": len(rr),
               "drop_share": args.drop, "lost_window_s": [args.lost_from, args.lost_for], "stream_stop_s": args.stream_stop,
               "vps_attempts": vps_attempt, "vps_accepted": vps_ok,
               "pf_err_m": {"median": pct(pf_err, 50), "p95": pct(pf_err, 95), "max": max(pf_err) if pf_err else None},
               "pf_2sigma_coverage": round(float(np.mean(cover)), 3) if cover else None,
               "ekf_err_m": {"median": pct(ekf_err, 50), "p95": pct(ekf_err, 95), "max": max(ekf_err) if ekf_err else None},
               "ekf_jump_max_m_per_tick": round(max(jumps), 3) if jumps else None,
               "gps_input_rate_hz": gps_rate,
               "end_to_end_latency_ms": {"median": pct(latencies, 50), "p95": pct(latencies, 95), "max": max(latencies) if latencies else None},
               "acks": {str(k2): v2 for k2, v2 in acks.items()}, "dataflash_copy": bin_copy}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    json.dump(events, open(os.path.join(out, "events.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    t_start = time.monotonic()
    main()

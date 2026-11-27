"""Closed-loop SITL flight, v2. ArduCopter 4.7.3 SITL (built-in physics, headless). SITL ONLY: nothing goes
to a real flight controller.

Chain (from the first tick, including on the ground):
  start: particle filter at the known home point (0, 0) with stated initial sigma.
  every tick: the measured AGL decides the mode. Below VIO_MIN_AGL nothing is rendered or tracked: the
  filter diffuses (stated coast noise) and publishes its estimate. Above VIO_MIN_AGL the drone view is
  rendered (1280x800, OV9281 2.8 mm calculated profile, truth pose and attitude), the frame is warped to
  the north-up nadir reference with the EKF attitude (VIO, module C), and VIO motion goes to the filter (E).
  VPS (D) runs in a worker thread when AGL is inside the 2.8 mm band (146-467 m). Its fixes are applied
  with the delayed-fix shift (E). Health (G) is evaluated every tick.
GPS_INPUT (F) is sent by a separate 10 Hz thread from the latest filter state, propagated to send time.
Truth (SIM_STATE) renders the camera and is used for logging and waypoint switching only. It never reaches
the estimator otherwise.

Labels: SITL, SYNTHETIC world, calculated OV9281 2.8 mm profile.
"""
import argparse, glob, json, math, os, queue, shutil, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import cv2
import numpy as np
from pymavlink import mavutil

import vnav_sitl as s
import vnav_mavlink as vm
import vnav_geo
from vnav_truth import TruthBlend
import vnav_profile as vpf
import vnav_vio as vio
import vnav_vps as vp
import vnav_pf as pf
import vnav_health as vh
import vnav_world as vw
import vnav_coast as vcoast
import vnav_honest as vhon

HOME = (12.9716, 77.5946, 920.0)
ENU = vnav_geo.LocalENU(*HOME)
ROUTE = [(600.0, 0.0), (600.0, 300.0), (0.0, 300.0), (0.0, 0.0)]      # ENU from home, 1.8 km
CRUISE_AGL = 160.0
VIO_MIN_AGL = 60.0            # VIO starts here; below it the filter coasts (stated choice)
MAP_R = 0.5
WORLD_PX = 3000
E0, N_TOP = -750.0, 750.0
GUIDED, LAND = 4, 9


def guidance_allowed(mode):
    """Guidance (position targets) only while the vehicle is in GUIDED (S-1b): after an EKF failsafe LAND the runner must not keep steering."""
    return mode == GUIDED
POS_ONLY = 3576               # position-only setpoint type mask
TICK = 0.1
SEND_HZ = 10.0
COAST_SD = 0.02               # m per tick, filter diffusion while on the ground (assumed; vehicle is stationary)
INIT_SIGMA_M = 0.5            # known, surveyed start point (stated assumption)
VEL_ACC_FLYING = 0.3          # m/s, assumed VIO velocity accuracy (not measured)
VEL_ACC_COAST = 0.1           # m/s, on the ground the vehicle is stationary (assumed velocity accuracy, stated)
VPS_EVERY = 10
MAX_RUN_S = 480.0
DISARM_END_S = 5.0   # route phase ends this long after the vehicle is disarmed (failsafe landing)


def disarmed_in_route(armed, disarm_since, now, limit=DISARM_END_S):
    """True when the route phase must end: the vehicle has been disarmed for longer than `limit` seconds."""
    return (not armed) and disarm_since is not None and (now - disarm_since) > limit


def ren_att(roll, pitch, yaw):
    """SITL/NED attitude (radians) -> renderer and VIO camera convention (vnav_world.camera_rotation).
    Checked 23 Nov 2026 (tests/test_vio_closedloop_path.py): nose-down (pitch < 0) must put the ground point under
    the image centre FORWARD, and right-wing-down (roll > 0) must put it to the RIGHT. Yaw: heading north -> pi/2."""
    return (-roll, pitch, math.pi / 2 - yaw)


def gps_week_ms(unix_s):
    g = unix_s - 315964800 + 18
    return int(g // 604800), int((g % 604800) * 1000)


class Shared:
    def __init__(self):
        self.lock = threading.Lock()
        self.d = dict(E=0.0, N=0.0, sigma=5.0, vE=0.0, vN=0.0, vel_acc=VEL_ACC_COAST, alt=HOME[2],
                      health="GOOD", t_mono=None, send=False, lost=False)

    def set(self, **kw):
        with self.lock:
            self.d.update(kw)

    def get(self):
        with self.lock:
            return dict(self.d)


def sender(stop, sh, m, mlock, sent_log):
    """Fixed-rate GPS_INPUT sender. Uses the latest filter state, propagated to send time."""
    mav = vm.make_mav()
    period = 1.0 / SEND_HZ
    nxt = time.monotonic()
    while not stop.is_set():
        nxt += period
        d = sh.get()
        now_m = time.monotonic()
        if d["send"] and d["t_mono"] is not None:
            age = now_m - d["t_mono"]
            E = d["E"] + d["vE"] * age
            N = d["N"] + d["vN"] * age
            lat, lon, _ = ENU.to_geodetic(E, N, 0.0)
            wk, ms = gps_week_ms(time.time())
            health = "LOST" if d["lost"] else d["health"]
            msg = vm.build_gps_input(mav, int(time.time() * 1e6), lat, lon, d["alt"], max(d["sigma"], 0.5),
                                     max(d["sigma"], 0.5) * 1.5, d["vE"], d["vN"], 0.0, health, 10,
                                     gps_week=wk, gps_ms=ms, ignore_vertical=True, speed_acc_mps=d["vel_acc"])
            with mlock:
                m.mav.send(msg)
            sent_log.append((now_m, age * 1000.0, health, d.get("render_ms", 0.0)))
        sleep = nxt - time.monotonic()
        if sleep > 0:
            time.sleep(sleep)
        else:
            nxt = time.monotonic()


def vps_worker(jobs, results, stop, prof, matcher, world_map):
    while not stop.is_set():
        try:
            job = jobs.get(timeout=0.2)
        except queue.Empty:
            continue
        img, t_ns, agl, prior, sig, truth = job
        t0 = time.monotonic()
        fx = vp.localize(img, t_ns, agl, prof, MAP_R, world_map, E0, N_TOP, prior, sig, matcher=matcher)
        results.put((t_ns, fx, (time.monotonic() - t0) * 1000.0, truth))


def frame_writer(q, out, stop):
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)
    while not stop.is_set() or not q.empty():
        try:
            k, img = q.get(timeout=0.2)
        except queue.Empty:
            continue
        small = cv2.resize(img, (320, 200), interpolation=cv2.INTER_AREA)
        cv2.imwrite(os.path.join(out, "frames", f"warp_{k:05d}.jpg"), small, [cv2.IMWRITE_JPEG_QUALITY, 80])


class StallWatch:
    """Diagnostics for the 759 ms frame-to-send spike (24 Nov). Main loop calls beat() each tick.
    A watchdog thread writes every thread's stack when the main loop has not beaten for STALL_S,
    and a gc callback logs collections longer than 50 ms. Nothing here changes the chain."""
    STALL_S = 0.3

    def __init__(self, out):
        import gc, traceback
        self.out = out; self.last = time.monotonic(); self.dumped_for = None; self.n = 0
        self.log = open(os.path.join(out, "stall_log.jsonl"), "w")
        self._gc_t = None
        self.paused = False
        def cb(phase, info):
            if phase == "start":
                self._gc_t = time.monotonic()
            elif phase == "stop" and self._gc_t is not None:
                d = time.monotonic() - self._gc_t
                if d > 0.05:
                    self.log.write(json.dumps({"event": "gc", "gen": info.get("generation"), "ms": round(d * 1000, 1)}) + "\n")
                    self.log.flush()
        gc.callbacks.append(cb)
        self._tb = traceback
        threading.Thread(target=self._run, daemon=True).start()

    def beat(self):
        self.last = time.monotonic()

    def stop(self):
        """Called when the flight loop has ended. The end-of-run file writes are not flight-loop stalls."""
        self.paused = True

    def _run(self):
        import sys
        while True:
            time.sleep(0.05)
            if self.paused:
                continue
            gap = time.monotonic() - self.last
            if gap > self.STALL_S and self.dumped_for != self.last:
                self.dumped_for = self.last
                self.n += 1
                frames = sys._current_frames()
                stacks = {str(tid): "".join(self._tb.format_stack(f)[-6:]) for tid, f in frames.items()}
                self.log.write(json.dumps({"event": "stall", "gap_ms": round(gap * 1000, 1), "stacks": stacks}) + "\n")
                self.log.flush()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--drop", type=float, default=0.0, help="share of VPS fixes removed")
    ap.add_argument("--lost-from", type=float, default=None, help="s after route start: force LOST")
    ap.add_argument("--lost-for", type=float, default=0.0)
    ap.add_argument("--stream-stop", type=float, default=None, help="s after route start: stop GPS_INPUT")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--end-at-route-end", action="store_true",
                    help="filter-accuracy cases: end the run when the route is complete, without commanding LAND")
    ap.add_argument("--render-on-demand", action="store_true",
                    help="model VIO only: render and warp only on VPS ticks and every 5th tick (video); no image tracking. REDUCED RENDERING, not for latency claims")
    ap.add_argument("--vio-scale-pct", type=float, default=1.5, help="INJECTED VIO scale error (percent)")
    ap.add_argument("--vio-heading-deg", type=float, default=1.0, help="INJECTED VIO heading bias (deg)")
    ap.add_argument("--vps-sigma-m", type=float, default=0.9, help="VPS fix 1-sigma per axis, fitted from logs (24-25 Nov)")
    ap.add_argument("--vps-floor-m", type=float, default=0.5, help="posterior floor per axis = BIAS part of the VPS fix error (lag-1 rho 0.95-0.98, scripts/vps_error_correlation.py; 26 Nov)")
    ap.add_argument("--vio-max-speed", type=float, default=10.0, help="max horizontal speed while VIO is off (m/s, = route speed WP_SPD)")
    ap.add_argument("--vel-acc", type=float, default=0.15, help="velocity accuracy sent in GPS_INPUT, fitted from logs (25 Nov)")
    ap.add_argument("--route-scale", type=float, default=1.0, help="scale of the 1.8 km route (short runs: 0.5)")
    ap.add_argument("--pf-scale-sd", type=float, default=0.02, help="FIXED filter prior (not equal to the injected error)")
    ap.add_argument("--pf-heading-deg", type=float, default=1.5, help="FIXED filter prior (not equal to the injected error)")
    ap.add_argument("--honest", action="store_true",
                    help="HONEST SIMULATION (N-1): view differs from map; boresight 1.5/-1.0 deg (render only); AGL scale bias 2 %%; VPS stamp jitter 30 ms")
    ap.add_argument("--decoy", action="store_true", help="LOOK-ALIKE map (N-2): copy of a 320 m block written 110 m east in the MAP only")
    ap.add_argument("--consensus", action="store_true", help="v8: apply a VPS fix only when a second accepted fix agrees within 3 m (<= 3 s apart)")
    ap.add_argument("--sigma-adapt", action="store_true", help="v8: VPS sigma = max(fitted, RMS of fix-minus-filter residual over the last 20 accepted fixes); no truth used")
    ap.add_argument("--legacy-filter", action="store_true", help="original filter prior (0, 0) for comparison")
    ap.add_argument("--vio", choices=["image", "model"], default="image",
                    help="image: image-based VIO (vnav_vio). model: VIO ERROR MODEL on SIM truth displacement (labelled, not image-based)")
    ap.add_argument("--climb-only", action="store_true", help="stop once cruise AGL is reached")
    ap.add_argument("--vio-attitude", choices=["ekf", "imu"], default="imu",
                    help="imu: SIM truth attitude + random walk of 1e-4 rad per tick (stand-in for gyro-integrated IMU attitude; "
                         "per-frame relative error is what matters for VIO). ekf: ArduPilot EKF attitude (ATTITUDE msg).")
    args = ap.parse_args()
    global ROUTE
    ROUTE = [(e * args.route_scale, n * args.route_scale) for e, n in ROUTE]   # short runs: same path, shorter loop
    t_start_wall = time.time()
    rng = np.random.default_rng(args.seed)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs", "closed_loop", args.name)
    os.makedirs(out, exist_ok=True)

    prof = vpf.load_profile("OV9281_2p8mm_calculated")
    h_min, h_max, fpx = vp.vps_band(prof, MAP_R)
    W, H = prof["config"]["width"], prof["config"]["height"]
    cx, cy = prof["intrinsics"]["cx_px"], prof["intrinsics"]["cy_px"]
    K = np.array([[fpx, 0, cx], [0, fpx, cy], [0, 0, 1.0]])
    world_map, _ = vw.make_world(size_px=(WORLD_PX, WORLD_PX), r_m_per_px=MAP_R, seed=1)
    # camera view (truth) and VPS map are the same raster unless --honest / --decoy (N-1, N-2; SYNTHETIC)
    world_view = world_map
    if args.honest:
        world_view = vhon.make_view_world(world_map, MAP_R, seed=args.seed + 11)
    decoy_meta = None
    if args.decoy:
        world_map, decoy_meta = vhon.make_lookalike_map(world_map, E0, N_TOP, MAP_R, (300.0, 300.0))
    BORESIGHT_RAD = np.radians(np.array(vhon.BORESIGHT_DEG)) if args.honest else np.zeros(3)

    m = s.connect(os.environ.get("VNAV_CONN", "tcp:127.0.0.1:5760"))   # demo: MAVProxy hub on udpin:127.0.0.1:14560
    mlock = threading.Lock()
    matcher = vp.SiftMatcher()
    v = vio.InterimVio(fpx, track_scale=0.5, E0=0.0, N0=0.0)
    fsd, fhd = (0.0, 0.0) if args.legacy_filter else (args.pf_scale_sd, args.pf_heading_deg)
    filt = pf.ParticleFilter(n=600, init_EN=(0.0, 0.0), init_sigma_m=INIT_SIGMA_M, seed=args.seed + 1,
                             scale_sd=fsd, heading_sd_rad=math.radians(fhd))
    buf = pf.PoseBuffer(max_seconds=10.0)
    hm = vh.HealthMonitor((h_min, h_max))
    sh = Shared()
    stop = threading.Event()
    sent_log = []
    jobs = queue.Queue(maxsize=1)
    results = queue.Queue()

    # parameters as read back from the running SITL, stored with the run (evidence)
    names = ["GPS1_TYPE", "GPS1_DELAY_MS", "SIM_GPS1_ENABLE", "ARMING_SKIPCHK", "EK3_SRC1_POSXY", "EK3_SRC1_POSZ",
             "EK3_SRC1_VELZ", "FS_EKF_ACTION", "FS_EKF_THRESH", "FS_THR_ENABLE", "WP_SPD", "FENCE_ENABLE"]
    params_read = s.fetch_params(m, names)
    with open(os.path.join(out, "params.json"), "w") as fh:
        json.dump({"read_back": params_read, "requested_names": names, "vio": args.vio,
                   "vio_attitude": args.vio_attitude, "drop": args.drop, "lost_from": args.lost_from,
                   "lost_for": args.lost_for, "stream_stop": args.stream_stop}, fh, indent=1)
    with mlock:
        for mid, iv in ((108, 50000), (30, 50000), (33, 100000), (193, 200000), (24, 200000)):
            m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                                    0, mid, iv, 0, 0, 0, 0, 0)

    th_send = threading.Thread(target=sender, args=(stop, sh, m, mlock, sent_log), daemon=True)
    th_vps = threading.Thread(target=vps_worker, args=(jobs, results, stop, prof, matcher, world_map), daemon=True)
    th_send.start(); th_vps.start()

    ticks = open(os.path.join(out, "ticks.jsonl"), "w")
    vps_log = []
    watch = StallWatch(out)
    coast = vcoast.CoastTracker()
    frame_q = queue.Queue(maxsize=200)
    frame_stop = threading.Event()
    threading.Thread(target=frame_writer, args=(frame_q, out, frame_stop), daemon=True).start()
    events = []
    acks = {}
    st = dict(truth=None, att=None, ekf=None, est=None, mode=None, armed=False, truth_blend=TruthBlend(alpha=0.3))
    t_start = time.monotonic()
    vps_attempt = vps_busy = vps_ok = 0
    vps_reasons = {}
    vps_lat = []
    apply_log = []
    vel_hist = []
    rw_off = np.zeros(3)
    resid_hist = []
    pending_fix = None
    phase = "pre"; t_phase = t_start
    disarm_since = None
    route_i = 0; route_t0 = None
    lost_forced = False; stream_stop_t = None
    last_fix_mono = None
    arm_tries = 0
    k = 0
    end_reason = "completed"

    def drain():
        with mlock:
            while True:
                x = m.recv_match(blocking=False)
                if x is None:
                    break
                ty = x.get_type()
                if ty == "SIM_STATE":
                    now_m = time.monotonic()
                    # lat/lon floats in SIM_STATE carry only ~7 digits (about 0.09 m steps): use the int32 fields
                    lat_d, lon_d = x.lat_int / 1e7, x.lon_int / 1e7
                    st["truth"] = (lat_d, lon_d, x.alt, x.roll, x.pitch, x.yaw, now_m)
                    key = (x.lat_int, x.lon_int, round(x.alt, 3))
                    if key != st.get("pos_key"):
                        # velocity is m/s (NED). Between position updates the position is propagated with it (labelled).
                        E_, N_, _ = ENU.from_geodetic(lat_d, lon_d, x.alt)
                        st["pos_key"] = key
                        # S-3: blended truth (propagated with the SIM velocity; corrected a fraction of the way to each sample)
                        st["truth_blend"].sample((E_, N_, x.alt - HOME[2]), (x.ve, x.vn, -x.vd), now_m)
                elif ty == "ATTITUDE":
                    st["att"] = (x.roll, x.pitch, x.yaw)
                elif ty == "GLOBAL_POSITION_INT":
                    if x.lat != 0:
                        st["ekf"] = (x.lat / 1e7, x.lon / 1e7, x.alt / 1000.0)
                elif ty == "EKF_STATUS_REPORT":
                    # ESTIMATOR_STATUS (230) is not available in this build; innovation ratios are therefore not logged
                    st["est"] = {"flags": int(x.flags), "vel_var": round(float(x.velocity_variance), 3),
                                 "pos_h_var": round(float(x.pos_horiz_variance), 3), "pos_v_var": round(float(x.pos_vert_variance), 3)}
                elif ty == "HEARTBEAT":
                    if x.custom_mode != st["mode"]:
                        events.append({"t": round(time.monotonic() - t_start, 2), "type": "mode", "mode": int(x.custom_mode)})
                    st["mode"] = x.custom_mode
                    st["armed"] = bool(x.base_mode & 128)
                elif ty == "STATUSTEXT":
                    events.append({"t": round(time.monotonic() - t_start, 2), "type": "statustext", "text": x.text})
                elif ty == "COMMAND_ACK":
                    acks[x.command] = x.result

    def truth_enu():
        """Truth position (ENU about home), propagated from the last SIM position update with SIM velocity."""
        return st["truth_blend"].at(time.monotonic())

    def send_cmd(cmd, *p):
        pp = list(p) + [0] * (7 - len(p))
        with mlock:
            m.mav.command_long_send(m.target_system, m.target_component, cmd, 0, *pp)

    try:
        while True:
            t_loop = time.monotonic()
            watch.beat()
            drain()
            if t_loop - t_start > MAX_RUN_S:
                end_reason = "timeout"; break

            # ---------- chain tick (every tick, from the first tick)
            tr = st["truth"]
            att_true = (tr[3], tr[4], tr[5]) if tr else None
            te_ = truth_enu()
            tU_true = te_[2] if te_ else 0.0
            t_frame_ns = int(t_loop * 1e9)
            # the chain sees a measured AGL (simulated baro/AGL = truth + noise), not truth
            agl = max(0.0, tU_true * (1.0 + (vhon.AGL_SCALE_BIAS if args.honest else 0.0)) + rng.normal(0, 0.15))
            # the error model needs no image texture, so it runs from takeoff; image VIO keeps its minimum height
            render_ms = 0.0
            vio_on = (tr is not None and st["att"] is not None) if args.vio == "model" else (agl >= VIO_MIN_AGL and tr is not None and st["att"] is not None)
            vio_flag = None
            vio_dbg = {}
            if vio_on:
                tE_t, tN_t = te_[0], te_[1]
                ra = ren_att(*att_true)
                # render uses the real mounting (boresight); the pipeline attitude does not know it (honest only)
                ra_render = ren_att(*(a + b for a, b in zip(att_true, BORESIGHT_RAD)))
                t_r0 = time.monotonic()
                reduced = bool(args.render_on_demand) and args.vio == "model"
                need_img = (not reduced) or (k % VPS_EVERY == 0) or (k % 5 == 0)
                img = None
                if need_img:
                    img = vw.render_view(world_view, E0, N_TOP, MAP_R, K, (W, H), (tE_t, tN_t, tU_true),
                                         roll=ra_render[0], pitch=ra_render[1], yaw=ra_render[2], ground_speed=(0.0, 0.0),
                                         exposure_s=0.002, noise_sd=2.0, seed=args.seed * 100000 + k)
                model_out = None
                if args.vio == "model":
                    # VIO ERROR MODEL (labelled): SIM truth displacement + stated scale/heading/noise errors.
                    # The image VIO still runs below, for the north-up warped frame and tracks that VPS needs.
                    from vnav_vio_model import VioErrorModel
                    if "vio_model" not in st:
                        st["vio_model"] = VioErrorModel(scale_frac=args.vio_scale_pct / 100.0,
                                                        heading_bias_deg=args.vio_heading_deg, seed=args.seed + 7, E0=0.0, N0=0.0)
                        st["vio_model"].stationary_no_noise = True     # no model noise when stationary (25 Nov)
                        st["prev_true"] = (tE_t, tN_t)
                    pE_, pN_ = st["prev_true"]
                    st["last_truth_d"] = (tE_t - pE_, tN_t - pN_)
                    model_out = st["vio_model"].process(tE_t - pE_, tN_t - pN_, t_frame_ns, TICK, flag="GOOD")
                    st["prev_true"] = (tE_t, tN_t)
                if args.vio_attitude == "imu":
                    rw_off = rw_off + rng.normal(0, 1e-4, 3)           # rad per tick, relative drift
                    att_vio = ren_att(*(a + o for a, o in zip(att_true, rw_off)))
                else:
                    att_vio = ren_att(*st["att"])
                render_ms = (time.monotonic() - t_r0) * 1000.0      # simulator render cost (not part of the vehicle pipeline)
                if reduced:
                    # render on demand: the model supplies the motion; only the north-up warp is needed (VPS, video)
                    if need_img:
                        v.last_warped = vio.warp_north_up(img, v.f_px, att_vio, cx=cx, cy=cy)
                    smp, dE, dN = model_out
                    vs = type("VS", (), {"E": smp.E, "N": smp.N, "flag": "GOOD", "tracked": -1})()
                else:
                    vs, dE, dN = v.process_attitude(img, t_frame_ns, agl, att_vio, cx=cx, cy=cy)
                    if model_out is not None:
                        smp, dE, dN = model_out
                        vs.flag = "GOOD"
                        vs.tracked = -1
                        vs.E, vs.N = smp.E, smp.N
                filt.predict(dE, dN)
                buf.add(t_frame_ns, vs.E, vs.N)
                vel_hist.append((dE, dN)); vel_hist = vel_hist[-5:]
                vE = sum(a for a, _ in vel_hist) / (TICK * len(vel_hist))
                vN = sum(b for _, b in vel_hist) / (TICK * len(vel_hist))
                vio_flag = vs.flag                       # GOOD / LOW_TEXTURE / LOST (string, as in run_flight)
                vio_dbg = {"vio_dE": round(dE, 3), "vio_dN": round(dN, 3), "tracked": int(vs.tracked), "att_deg": [round(math.degrees(x), 2) for x in att_true]}
                if args.vio == "model" and "last_truth_d" in st:
                    vio_dbg["truth_dE"], vio_dbg["truth_dN"] = [round(x, 3) for x in st["last_truth_d"]]
                if k % 5 == 0 and v.last_warped is not None:
                    # run evidence: north-up warped view every 5 ticks; written by a background thread, because
                    # the disk write in the main loop stalled it for 300 ms or more (stall_log.jsonl, 25 Nov)
                    frame_q.put((k, v.last_warped.copy()))
                vel_acc = args.vel_acc
                if k % VPS_EVERY == 0:
                    vps_attempt += 1
                    if rng.random() < args.drop:
                        vps_reasons["removed_by_test"] = vps_reasons.get("removed_by_test", 0) + 1
                    elif not (h_min <= agl <= h_max):
                        vps_reasons["outside_envelope"] = vps_reasons.get("outside_envelope", 0) + 1
                    elif jobs.empty():
                        est0 = filt.estimate(t_frame_ns)
                        t_job = t_frame_ns + (int(rng.normal(0, vhon.VPS_STAMP_JITTER_S) * 1e9) if args.honest else 0)
                        jobs.put((v.last_warped.copy(), t_job, agl, (est0.E, est0.N), max(est0.sigma_m, 5.0), (tE_t, tN_t)))
                    else:
                        vps_busy += 1
            else:
                # VIO off: spread grows with the maximum possible drift. On the ground the vehicle cannot move: no spread.
                filt.coast_diffuse(args.vio_max_speed if agl > 1.0 else 0.0, TICK)
                vE = vN = 0.0
                vel_acc = VEL_ACC_COAST
                vel_hist = []

            # VPS results from the worker thread, applied with the delayed-fix shift
            while not results.empty():
                t_f_ns, fx, comp_ms, truth_f = results.get()
                vps_lat.append(comp_ms)
                vps_reasons[fx.reason] = vps_reasons.get(fx.reason, 0) + 1
                # fix error against truth AT THE FRAME TIME (evidence for the VPS covariance; never fed back)
                fix_err = math.hypot(fx.E - truth_f[0], fx.N - truth_f[1]) if fx.accepted else None
                if fx.accepted:
                    fx.sigma_m = args.vps_sigma_m          # fitted per-axis sigma replaces the footprint heuristic
                    if args.sigma_adapt:
                        est_r = filt.estimate(t_f_ns)
                        resid_hist.append((fx.E - est_r.E, fx.N - est_r.N)); del resid_hist[:-20]
                        rms_axis = math.sqrt(sum(a * a + b * b for a, b in resid_hist) / (2 * len(resid_hist)))
                        fx.sigma_m = max(args.vps_sigma_m, rms_axis)
                if fx.accepted and args.consensus:
                    ok_pair = False
                    if pending_fix is not None:
                        dt_p = (t_f_ns - pending_fix[2]) / 1e9
                        if 0 < dt_p <= 3.0 and math.hypot(fx.E - pending_fix[0], fx.N - pending_fix[1]) <= 3.0:
                            ok_pair = True
                    if ok_pair:
                        pending_fix = None
                    else:
                        pending_fix = (fx.E, fx.N, t_f_ns)
                        consensus_withheld = globals().get("consensus_withheld", 0) + 1
                        fx.accepted = False; fx.reason = "consensus_pending"
                vps_log.append({"t": round(t_loop - t_start, 2), "accepted": bool(fx.accepted), "reason": fx.reason,
                                "inliers": int(fx.inliers), "sigma_m": round(float(fx.sigma_m), 3) if fx.accepted else None,
                                "err_m": None if fix_err is None else round(fix_err, 3),
                                "E": round(fx.E, 3) if fx.accepted else None, "N": round(fx.N, 3) if fx.accepted else None,
                                "truth_E": round(truth_f[0], 3), "truth_N": round(truth_f[1], 3)})
                if fx.accepted:
                    status, _, _ = filt.apply_fix(t_frame_ns, fx.E, fx.N, fx.sigma_m, t_f_ns, buf)
                    if status == "accepted":
                        filt.apply_floor(args.vps_floor_m)            # posterior floor at the measured fix error
                        vps_ok += 1
                        last_fix_mono = time.monotonic()
                        apply_log.append({"t": round(t_loop - t_start, 2), "E": round(fx.E, 2), "N": round(fx.N, 2)})

            est = filt.estimate(t_frame_ns)
            cov2 = np.asarray(est.cov, float)
            lam_max = float(np.max(np.linalg.eigvalsh(cov2))) if np.all(np.isfinite(cov2)) else float("nan")
            # GPS_INPUT horizontal accuracy = 1-sigma of the MAJOR axis (sqrt of the largest eigenvalue).
            # ArduPilot EKF3 applies one horizontal sigma to both axes (AP_NavEKF3_Measurements.cpp:621-628).
            gps_h_sigma = math.sqrt(max(lam_max, 0.0)) if np.isfinite(lam_max) else est.sigma_m
            fix_age = None if last_fix_mono is None else time.monotonic() - last_fix_mono
            input_age = 0.0
            if phase == "route" and route_t0 is not None:
                rel = t_loop - route_t0
                if args.stream_stop is not None and rel >= args.stream_stop and stream_stop_t is None:
                    stream_stop_t = t_loop
                    events.append({"t": round(t_loop - t_start, 2), "type": "stream_stopped"})
                if stream_stop_t is not None:
                    input_age = t_loop - stream_stop_t
                if args.lost_from is not None and args.lost_from <= rel < args.lost_from + args.lost_for:
                    if not lost_forced:
                        lost_forced = True; events.append({"t": round(t_loop - t_start, 2), "type": "forced_lost_on"})
                elif lost_forced:
                    lost_forced = False; events.append({"t": round(t_loop - t_start, 2), "type": "forced_lost_off"})
            hs = hm.evaluate(t_frame_ns, est.sigma_m, est.multimodal, vio_flag if vio_flag is not None else "OFF", fix_age, agl, input_age)
            # coast limits (25 Nov): no accepted fix AND no VIO GOOD for too long -> DEGRADED / LOST, independent of sigma
            fix_now = last_fix_mono is not None and (time.monotonic() - last_fix_mono) < 2 * TICK
            coast_s = coast.update(TICK, fix_now, vio_flag == "GOOD")
            new_state, why = coast.limit_state(hs.state)
            if why:
                hs.state = new_state
                hs.reasons = list(hs.reasons) + [why]   # OFF = VIO not running below VIO_MIN_AGL (not a VIO loss)
            sh.set(render_ms=render_ms, E=est.E, N=est.N, sigma=gps_h_sigma, vE=vE, vN=vN, vel_acc=vel_acc, alt=HOME[2] + agl,
                   health=hs.state, t_mono=t_loop, send=stream_stop_t is None, lost=lost_forced)

            # ---------- flight phases (phase changes use the measured AGL)
            if phase == "pre":
                if t_loop - t_phase > 25:
                    send_cmd(mavutil.mavlink.MAV_CMD_DO_SET_MODE, 1, GUIDED)
                    phase, t_phase = "mode", t_loop
            elif phase == "mode":
                if t_loop - t_phase > 2:
                    send_cmd(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 1)
                    phase, t_phase = "arm", t_loop
            elif phase == "arm":
                if acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM) == 0:
                    send_cmd(mavutil.mavlink.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, CRUISE_AGL)
                    phase, t_phase = "climb", t_loop
                elif t_loop - t_phase > 4:
                    arm_tries += 1
                    if arm_tries > 8:
                        end_reason = f"arm refused {arm_tries - 1} times, last ack {acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM)}"
                        break
                    acks.pop(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, None)
                    send_cmd(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 1)
                    t_phase = t_loop
            elif phase == "climb":
                if agl >= 150.0:
                    phase, t_phase = "route", t_loop; route_t0 = t_loop
                    events.append({"t": round(t_loop - t_start, 2), "type": "route_start", "agl_meas": round(agl, 1)})
                    if args.climb_only:
                        end_reason = "climb_only"; break
            elif phase == "route":
                if st["armed"]:
                    disarm_since = None
                elif disarm_since is None:
                    disarm_since = t_loop
                if disarmed_in_route(st["armed"], disarm_since, t_loop):
                    events.append({"t": round(t_loop - t_start, 2), "type": "disarmed_in_route"})
                    end_reason = "disarmed_in_route"; break
                if tr is not None:
                    tE, tN = te_[0], te_[1]
                    wE, wN = ROUTE[route_i]
                    if math.hypot(wE - tE, wN - tN) < 10.0:
                        route_i += 1
                        if route_i >= len(ROUTE) and args.end_at_route_end:
                            events.append({"t": round(t_loop - t_start, 2), "type": "route_done_end"})
                            end_reason = "route_complete"; break
                        if route_i >= len(ROUTE):
                            send_cmd(mavutil.mavlink.MAV_CMD_DO_SET_MODE, 1, LAND)
                            phase, t_phase = "land", t_loop
                            events.append({"t": round(t_loop - t_start, 2), "type": "route_done_land"})
                    if phase == "route" and t_loop - t_phase >= 1.0 and guidance_allowed(st["mode"]):
                        wE, wN = ROUTE[route_i]
                        wlat, wlon, _ = ENU.to_geodetic(wE, wN, 0.0)
                        with mlock:
                            m.mav.set_position_target_global_int_send(0, m.target_system, m.target_component,
                                mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT, POS_ONLY,
                                int(round(wlat * 1e7)), int(round(wlon * 1e7)), CRUISE_AGL, 0, 0, 0, 0, 0, 0, 0, 0)
                        t_phase = t_loop
            elif phase == "land":
                if (not st["armed"]) and t_loop - t_phase > 5:
                    break
                if t_loop - t_phase > 180:
                    end_reason = "land timeout"; break

            # ---------- log
            ekf_err = None; ekf_EN = None
            if st["ekf"] is not None and tr is not None:
                eE, eN, _ = ENU.from_geodetic(st["ekf"][0], st["ekf"][1], st["ekf"][2])
                ekf_EN = [round(eE, 3), round(eN, 3)]
                ekf_err = round(math.hypot(eE - tE_t, eN - tN_t), 3) if vio_on else None
            rec = {"t": round(t_loop - t_start, 3), "phase": phase, "agl_meas": round(agl, 2), **(vio_dbg if vio_on else {}),
                   "truth_U": round(tU_true, 2), "pf_E": round(est.E, 3), "pf_N": round(est.N, 3),
                   "pf_sigma": round(est.sigma_m, 3), "vio": vio_flag, "health": hs.state,
                   "fix_age": None if fix_age is None else round(fix_age, 2), "ekf_EN": ekf_EN,
                   "cov": [round(float(cov2[0, 0]), 4), round(float(cov2[0, 1]), 4), round(float(cov2[1, 1]), 4)],
                   "gps_h_sigma": round(gps_h_sigma, 3), "coast_s": round(coast_s, 2),
                   "est": st["est"], "mode": st["mode"], "tick_ms": round((time.monotonic() - t_loop) * 1000, 1)}
            if tr is not None:
                tE_l, tN_l = te_[0], te_[1]
                rec["truth_E"] = round(tE_l, 3); rec["truth_N"] = round(tN_l, 3)
                rec["pf_err"] = round(math.hypot(est.E - tE_l, est.N - tN_l), 3)
                rec["ekf_err"] = ekf_err
            ticks.write(json.dumps(rec) + "\n")
            k += 1
            dt_sleep = TICK - (time.monotonic() - t_loop)
            if dt_sleep > 0:
                time.sleep(dt_sleep)
    finally:
        stop.set()
        ticks.close()
        th_send.join(timeout=2)

    # ---------- summary
    recs = [json.loads(l) for l in open(os.path.join(out, "ticks.jsonl"))]
    route = [r for r in recs if r["phase"] == "route"]

    def pct(a, q):
        return None if not len(a) else round(float(np.percentile(a, q)), 3)
    ekf_e = [r["ekf_err"] for r in route if r.get("ekf_err") is not None]
    pf_e = [r["pf_err"] for r in route if "pf_err" in r]
    watch.stop()   # end-of-run writes (dataflash copy, sends file) are not flight-loop stalls
    cover = [1 if r["pf_err"] <= 2 * r["pf_sigma"] else 0 for r in route if "pf_err" in r]
    jumps = []
    for a, b in zip(recs[:-1], recs[1:]):
        if a.get("ekf_EN") and b.get("ekf_EN"):
            jumps.append(math.hypot(b["ekf_EN"][0] - a["ekf_EN"][0], b["ekf_EN"][1] - a["ekf_EN"][1]))
    ages = [a for _, a, _, _ in sent_log]
    ages_pipe = [a - r for _, a, _, r in sent_log]
    gps_rate = None
    if len(sent_log) > 1:
        gps_rate = round((len(sent_log) - 1) / (sent_log[-1][0] - sent_log[0][0]), 2)
    est_last = [r["est"] for r in route if r.get("est")]
    bins = sorted(glob.glob(os.path.expanduser("~/ardupilot/logs/*.BIN")), key=os.path.getmtime)
    bin_copy = None
    if bins and os.path.getmtime(bins[-1]) >= t_start_wall - 5:
        bin_copy = os.path.join(out, "dataflash.BIN")
        shutil.copy(bins[-1], bin_copy)
    honest_labels = ([vhon.HONEST_LABEL, f"boresight {vhon.BORESIGHT_DEG} deg (render only)", f"AGL scale bias {vhon.AGL_SCALE_BIAS*100:.0f} %", f"VPS stamp jitter {vhon.VPS_STAMP_JITTER_S*1000:.0f} ms"] if args.honest else []) + (["LOOK-ALIKE map (copy 110 m east, in the map only)"] if args.decoy else [])
    summary = {"name": args.name, "honest": bool(args.honest), "decoy": bool(args.decoy), "labels": ["SITL", "SYNTHETIC world", "calculated OV9281 2.8 mm profile"] + honest_labels + [("VIO ERROR MODEL, not image-based VIO" if args.vio == "model" else "image-based VIO (vnav_vio)"), f"VIO attitude: {args.vio_attitude}" + (" (IMU stand-in: truth + random walk 1e-4 rad/tick)" if args.vio_attitude == "imu" else "")] + (["REDUCED RENDERING (render on demand): not for latency claims"] if (args.render_on_demand and args.vio == "model") else []),
               "render_on_demand": bool(args.render_on_demand and args.vio == "model"),
               "stop_reason": end_reason, "ticks": len(recs), "route_ticks": len(route),
               "drop_share": args.drop, "lost_window_s": [args.lost_from, args.lost_for],
               "stream_stop_s": args.stream_stop,
               "vps_attempts": vps_attempt, "vps_busy_skipped": vps_busy, "vps_accepted": vps_ok,
               "vps_reasons": vps_reasons, "vps_compute_ms_median": pct(vps_lat, 50),
               "pf_err_m": {"median": pct(pf_e, 50), "p95": pct(pf_e, 95), "max": pct(pf_e, 100)},
               "pf_2sigma_coverage": None if not cover else round(float(np.mean(cover)), 3),
               "ekf_err_m": {"median": pct(ekf_e, 50), "p95": pct(ekf_e, 95), "max": pct(ekf_e, 100)},
               "ekf_jump_max_m_per_tick": None if not jumps else round(max(jumps), 3),
               "gps_input_rate_hz": gps_rate,
               "frame_to_send_ms": {"median": pct(ages, 50), "p95": pct(ages, 95), "p99": pct(ages, 99), "max": pct(ages, 100)},
               "pipeline_only_ms": {"median": pct(ages_pipe, 50), "p95": pct(ages_pipe, 95), "p99": pct(ages_pipe, 99), "max": pct(ages_pipe, 100)},
               "render_ms": {"median": pct([r for _, _, _, r in sent_log], 50), "max": pct([r for _, _, _, r in sent_log], 100)},
               "sends_above_250ms_with_render": sum(1 for a in ages if a > 250),
               "sends_above_250ms_pipeline_only": sum(1 for a in ages_pipe if a > 250),
               "est_status_last": est_last[-1] if est_last else None,
               "ekf_pos_h_var_max": max([e["pos_h_var"] for e in est_last], default=None),
               "ekf_vel_var_max": max([e["vel_var"] for e in est_last], default=None),
               "ekf_flags_seen": sorted({e["flags"] for e in est_last}),
               "acks": {str(a): b for a, b in acks.items()}, "dataflash_copy": bin_copy,
               "vps_applied_first": apply_log[:20]}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    json.dump(events, open(os.path.join(out, "events.json"), "w"), indent=1)
    with open(os.path.join(out, "vps.jsonl"), "w") as fh:
        for r_ in vps_log:
            fh.write(json.dumps(r_) + "\n")
    # atomic write: temp file, then rename, so the file can never be left cut off
    _tmp = os.path.join(out, "gps_input_sends.json.tmp")
    with open(_tmp, "w") as fh:
        json.dump([{"t_mono": round(t, 3), "age_ms": round(a, 1), "render_ms": round(r, 1),
                    "pipeline_age_ms": round(a - r, 1), "health": h} for t, a, h, r in sent_log], fh)
        fh.flush(); os.fsync(fh.fileno())
    os.replace(_tmp, os.path.join(out, "gps_input_sends.json"))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
    # clean exit (H-3): every output is written; end the process before native threads are torn down
    import vnav_shutdown
    vnav_shutdown.exit_clean(0)

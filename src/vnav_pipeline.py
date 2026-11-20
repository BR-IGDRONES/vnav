"""
End-to-end chain (Master Guide section 3): frames -> VIO (C) -> VPS (D) -> particle filter (E) -> health (G)
-> GPS_INPUT (F). SYNTHETIC or REPLAY data only. Nothing is sent to any flight controller here.

Timing model (per frame at t_frame):
  * VIO runs on every frame (10 Hz here).
  * VPS runs on every Nth frame (1 Hz). Its fix belongs to the frame time t_frame and ARRIVES after a
    fixed latency (VPS_LATENCY_S). The filter applies it at arrival time with the delayed-fix shift (Module E).
  * GPS_INPUT is produced at GPS_HZ from the filter estimate and health state.

Every record carries the profile id and calibration version (Master Guide section 9).
"""
import json
import math
import os
import time

import numpy as np

import vnav_vio as vio
import vnav_vps as vp
import vnav_pf as pf
import vnav_health as vh
import vnav_mavlink as vm
import vnav_world as vw

VPS_EVERY = 10          # frames (1 Hz at 10 Hz VIO)
VPS_LATENCY_S = 0.15    # fixed VPS latency used by the delayed-fix shift (synthetic model)
GPS_HZ = 5.0


def run_flight(traj, world, E0, N_top, r, K, profile, map_r, out_dir, *, seed=0,
               init_sigma_m=5.0, fix_drop_share=0.0, stream_stop_t=None, noise_sd=2.0,
               calib_version="none (nominal profile)", label="SYNTHETIC"):
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(seed)
    fpx = K[0][0]
    h_min, h_max, _ = vp.vps_band(profile, map_r)
    matcher = vp.SiftMatcher()
    v = vio.InterimVio(fpx, track_scale=0.5, E0=traj[0]["E"], N0=traj[0]["N"])
    filt = pf.ParticleFilter(n=600, init_EN=(traj[0]["E"], traj[0]["N"]), init_sigma_m=init_sigma_m, seed=seed + 1)
    buf = pf.PoseBuffer(max_seconds=10.0)
    hm = vh.HealthMonitor((h_min, h_max))
    mav = vm.make_mav()
    log = open(os.path.join(out_dir, "frames.jsonl"), "w")
    gps_log = open(os.path.join(out_dir, "gps_input.jsonl"), "w")
    vps_log = open(os.path.join(out_dir, "vps.jsonl"), "w")
    pending = []          # VPS fixes waiting for arrival: (t_arrive, t_frame, E, N, sigma, accepted_flag, reason)
    last_fix_t = None; last_gps_t = -1e9
    prev_pub = None; max_jump = 0.0
    t_start = time.time()
    for k, p in enumerate(traj):
        t_s = p["t"]; t_ns = int(t_s * 1e9)
        img = vw.render_view(world, E0, N_top, r, K, (1920, 1080), (p["E"], p["N"], p["U"]),
                             noise_sd=noise_sd, seed=seed * 100000 + k)
        vs, dE, dN = v.process(img, t_ns, p["U"])
        filt.predict(dE, dN)
        buf.add(t_ns, vs.E, vs.N)
        # VPS on a schedule; the fix is delivered later
        if k % VPS_EVERY == 0:
            if rng.random() >= fix_drop_share:
                est = filt.estimate(t_ns)
                prior = (est.E, est.N); sig = max(est.sigma_m, 5.0)
                fx = vp.localize(img, t_ns, p["U"], profile, map_r, world, E0, N_top, prior, sig, matcher=matcher)
                pending.append((t_s + VPS_LATENCY_S, t_s, fx))
                vps_log.write(json.dumps({"t": t_s, "accepted": fx.accepted, "reason": fx.reason, "inliers": fx.inliers,
                                          "E": None if not fx.accepted else fx.E, "N": None if not fx.accepted else fx.N,
                                          "truth_E": p["E"], "truth_N": p["N"],
                                          "err_m": None if not fx.accepted else math.hypot(fx.E - p["E"], fx.N - p["N"])}) + "\n")
        # deliver fixes whose latency has elapsed (delayed-fix shift inside the filter)
        still = []
        for (t_arr, t_f, fx) in pending:
            if t_arr <= t_s:
                if fx.accepted:
                    status, _, _ = filt.apply_fix(t_ns, fx.E, fx.N, fx.sigma_m, int(t_f * 1e9), buf)
                    if status == "accepted":
                        last_fix_t = t_s
                # gated / stale results are logged inside the filter counters
            else:
                still.append((t_arr, t_f, fx))
        pending = still
        est = filt.estimate(t_ns)
        fix_age = None if last_fix_t is None else t_s - last_fix_t
        stream_up = stream_stop_t is None or t_s < stream_stop_t
        input_age = 0.0 if stream_up else (t_s - stream_stop_t)
        agl_meas = p["U"] + rng.normal(0, 0.15)            # synthetic AGL measurement (baro/rangefinder model)
        hs = hm.evaluate(t_ns, est.sigma_m, est.multimodal, vs.flag, fix_age, agl_meas, input_age)
        # published estimate: jump limit (Master Guide 7: no teleport). Blend, do not jump.
        pub = (est.E, est.N)
        if prev_pub is not None:
            jump = math.hypot(pub[0] - prev_pub[0], pub[1] - prev_pub[1])
            max_jump = max(max_jump, jump)
        prev_pub = pub
        rec = {"t": round(t_s, 3), "profile_id": profile["profile_id"], "calib_version": calib_version, "label": label,
               "truth_E": p["E"], "truth_N": p["N"], "vio_E": vs.E, "vio_N": vs.N, "vio_flag": vs.flag,
               "pf_E": est.E, "pf_N": est.N, "pf_sigma_m": est.sigma_m, "pf_neff": est.neff, "multimodal": est.multimodal,
               "err_m": math.hypot(est.E - p["E"], est.N - p["N"]),
               "health": hs.state, "reasons": hs.reasons, "vps_enabled": hs.vps_enabled,
               "fix_age_s": fix_age, "gated_total": filt.gated, "accepted_total": filt.accepted}
        log.write(json.dumps(rec) + "\n")
        if t_s - last_gps_t >= 1.0 / GPS_HZ and stream_up:
            last_gps_t = t_s
            lat, lon, _ = vnav_latlon(profile, est.E, est.N)
            msg = vm.build_gps_input(mav, t_ns // 1000, lat, lon, p["U"], max(est.sigma_m, 0.5), max(est.sigma_m, 0.5) * 1.5,
                                     0.0, 0.0, 0.0, hs.state, 10)
            gps_log.write(json.dumps({"t": t_s, "health": hs.state, "fix_type": int(msg.fix_type),
                                      "h_acc_m": float(msg.horiz_accuracy), "lat": msg.lat / 1e7 if msg.fix_type == 3 else None,
                                      "lon": msg.lon / 1e7 if msg.fix_type == 3 else None,
                                      "truth_E": p["E"], "truth_N": p["N"]}) + "\n")
    for f in (log, gps_log, vps_log):
        f.close()
    summary = {"label": label, "profile_id": profile["profile_id"], "calib_version": calib_version,
               "frames": len(traj), "seconds_compute": round(time.time() - t_start, 1),
               "vps_fixes_attempted": sum(1 for _ in open(os.path.join(out_dir, "vps.jsonl"))),
               "vps_accepted_total": filt.accepted, "vps_gated_total": filt.gated,
               "max_published_jump_m_per_frame": round(max_jump, 3), "fix_drop_share": fix_drop_share,
               "stream_stop_t": stream_stop_t}
    with open(os.path.join(out_dir, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    return summary


def vnav_latlon(profile, E, N):
    """Module geo: ENU -> WGS84 about the mission origin (set in profile or default test origin)."""
    import vnav_geo
    origin = profile.get("mission_origin", {"lat_deg": 12.9716, "lon_deg": 77.5946, "alt_m": 920.0})
    lat, lon, _ = vnav_geo.LocalENU(origin["lat_deg"], origin["lon_deg"], origin["alt_m"]).to_geodetic(E, N, 0.0)
    return lat, lon, origin["alt_m"]

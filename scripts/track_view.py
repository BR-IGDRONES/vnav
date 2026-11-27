"""
Live feature tracking, nominal profile (uncalibrated). Capture+tracking run in a worker thread;
the display (--show) runs on the main thread at ~12 Hz and only reads the latest result, so it
can never slow tracking. Camera frame drops are counted from frame timestamps.

  python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "page slow"
  python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --show     # desktop session only
"""
import argparse, datetime as dt, json, os, statistics, subprocess, sys, threading, time
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "src"))
import cv2
from vnav_profile import load_profile
from vnav_capture import GrayCapture, open_capture
from vnav_tracker import FeatureTracker, StillWriter, draw
from vnav_logging import check_write
import signal
from vnav_shutdown import exit_clean
from vnav_http import MjpegServer
from vnav_profile import static_mask

ap = argparse.ArgumentParser()
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--show", action="store_true")
ap.add_argument("--every", type=int, default=2)
ap.add_argument("--scale", type=float, default=0.5)
ap.add_argument("--save-every", type=float, default=4.0)
ap.add_argument("--max-corners", type=int, default=300)
ap.add_argument("--label", default="")
ap.add_argument("--redetect", type=int, default=120, help="re-detect when tracks fall below this")
ap.add_argument("--http-port", type=int, default=0, help="serve the annotated image as MJPEG on this port (0 = off; demo uses 8080)")
ap.add_argument("--exposure-ctrl", type=int, default=None, help="V4L2 'exposure' control value (raw driver value; units not yet verified on the camera)")
ap.add_argument("--analogue-gain-ctrl", type=int, default=None, help="V4L2 'analogue_gain' control value (100 to 1500)")
ap.add_argument("--profile", default=None, help="camera profile id (default: calib/ACTIVE_PROFILE; not switched by this tool)")
a = ap.parse_args()

prof = load_profile(a.profile)
FRAME_MS = 1000.0 / prof["config"]["fps"]
run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_track"
run_dir = os.path.join(ROOT_DIR, "logs", run_id)
still_dir = os.path.join(ROOT_DIR, "stills", run_id)
os.makedirs(run_dir, exist_ok=True); os.makedirs(still_dir, exist_ok=True)
check_write(200e6)
json.dump({"run_id": run_id, "label": a.label, "profile_id": prof["profile_id"],
           "approval": prof["approval_level"], "args": vars(a)}, open(os.path.join(run_dir, "meta.json"), "w"), indent=2)

lock = threading.Lock()
latest = {"seq": 0, "small": None, "tracks": [], "res": None, "frame": -1}
exposure = {"exp_us": None, "gain": None}
ctrl_info = {"readback": None}     # V4L2 control values read back when the camera opened (set by worker)
from collections import deque
recent_ts = deque(maxlen=120)      # (kernel or pipeline ts ns, receive ns) for live fps and jitter
recent_proc = deque(maxlen=120)    # processing ms of recent tracked frames

stop = threading.Event()
stats = {"camera_missing": 0, "pts_gaps": [], "loop_gaps": [], "proc": [], "flags": {"GOOD": 0, "LOW_TEXTURE": 0, "LOST": 0},
         "tracked": [], "inlier": [], "fb": [], "resid": [], "stage": {}, "stills_submitted": 0}


def poll_exposure():
    while not stop.is_set():
        try:
            ctl = "exposure,analogue_gain" if prof["capture"]["backend"] == "v4l2" else "exposure,gain"
            out = subprocess.run(["v4l2-ctl", "-d", "/dev/video0", "-C", ctl],
                                 capture_output=True, text=True, timeout=2).stdout
            vals = dict(l.split(":") for l in out.strip().splitlines() if ":" in l)
            with lock:
                if prof["capture"]["backend"] == "v4l2":
                    exposure["exp_us"] = None; exposure["ctrl"] = int(vals["exposure"]); exposure["gain"] = None
                    exposure["agc"] = int(vals["analogue_gain"])
                else:
                    exposure["exp_us"] = int(vals["exposure"]); exposure["gain"] = int(vals["gain"]) / 16.0
        except Exception:
            pass
        stop.wait(1.0)


def live_line():
    """fps, processing latency and kernel-timestamp jitter over the last 120 frames (V4L2 backend)."""
    ts = list(recent_ts); pr = list(recent_proc)
    if len(ts) < 3:
        return "fps n/a"
    fps = (len(ts) - 1) / ((ts[-1][0] - ts[0][0]) / 1e9)
    proc = statistics.median(pr) if pr else float("nan")
    d = [(r - p) / 1e6 for p, r in ts]
    med = statistics.median(d)
    jit = max(abs(x - med) for x in sorted(d)[int(0.02*len(d)):]) if len(d) > 5 else float("nan")
    return f"fps {fps:.1f} | processing {proc:.1f} ms | capture jitter (p98) {jit:.1f} ms | missing {stats['camera_missing']}"


def caption(res, n):
    e = exposure["exp_us"]; g = exposure["gain"]
    if prof["capture"]["backend"] == "v4l2":
        l0 = f"{prof['profile_id']} | {res['flag']} | {a.label}"
        l1 = (f"tracked {res['tracked']} | inliers {('%.0f%%' % (100*res['inlier_ratio'])) if res['inlier_ratio'] is not None else 'n/a'}"
              f" | FB ok {('%.0f%%' % (100*res['fb_share'])) if res['fb_share'] is not None else 'n/a'}"
              f" | resid {('%.2f px' % res['residual_px']) if res['residual_px'] is not None else 'n/a'}")
        l2 = (f"exposure ctrl {exposure.get('ctrl')} | analogue gain ctrl {exposure.get('agc')} | frame {n} | uncalibrated")
        return [l0, l1, l2, live_line()]
    l0 = f"{prof['profile_id']} | {res['flag']} | {a.label}"
    l1 = (f"tracked {res['tracked']} | inliers {('%.0f%%' % (100*res['inlier_ratio'])) if res['inlier_ratio'] is not None else 'n/a'}"
          f" | FB ok {('%.0f%%' % (100*res['fb_share'])) if res['fb_share'] is not None else 'n/a'}"
          f" | resid {('%.2f px' % res['residual_px']) if res['residual_px'] is not None else 'n/a'}")
    l2 = (f"exposure {e/1000:.1f} ms" if e else "exposure n/a") + (f" | gain {g:.1f}x" if g else "") + f" | frame {n} | uncalibrated"
    return [l0, l1, l2]


def worker():
    cap = open_capture(prof, exposure_ctrl=a.exposure_ctrl, analogue_gain_ctrl=a.analogue_gain_ctrl); cap.start()
    ctrl_info["readback"] = getattr(cap, "ctrl_readback", None)
    if ctrl_info["readback"]:
        print("V4L2 controls read back:", ctrl_info["readback"], flush=True)
    _sh = (int(prof['config']['height'] * a.scale), int(prof['config']['width'] * a.scale))
    trk = FeatureTracker(max_corners=a.max_corners, redetect_below=a.redetect, static_mask=static_mask(prof, _sh))
    writer = StillWriter()
    flog = open(os.path.join(run_dir, "frames.jsonl"), "w")
    t_start = time.monotonic(); last_pts = None; last_recv = None; last_save = -1e9
    n = 0; tracked_runs = 0
    while time.monotonic() - t_start < a.seconds and not stop.is_set():
        item = cap.read()
        if item is None:
            break
        gray, pts_ns, recv_ns = item
        if last_pts is not None:
            gap = (pts_ns - last_pts) / 1e6
            stats["pts_gaps"].append(gap)
            if gap > 1.5 * FRAME_MS:
                stats["camera_missing"] += int(round(gap / FRAME_MS)) - 1
        if last_recv is not None:
            stats["loop_gaps"].append((recv_ns - last_recv) / 1e6)
        last_pts, last_recv = pts_ns, recv_ns
        recent_ts.append((pts_ns, recv_ns))
        if prof["capture"]["backend"] == "v4l2":   # kernel end-of-frame timestamp and receive time, same clock
            stats.setdefault("kernel_to_recv_ms", []).append((recv_ns - pts_ns) / 1e6)
        if n % a.every == 0:
            small = gray if a.scale == 1.0 else cv2.resize(gray, None, fx=a.scale, fy=a.scale, interpolation=cv2.INTER_AREA)
            res = trk.update(small)
            tracked_runs += 1
            stats["proc"].append(res["timing"]["total_ms"]); recent_proc.append(res["timing"]["total_ms"])
            for k, v in res["timing"].items():
                stats["stage"].setdefault(k, []).append(v)
            stats["flags"][res["flag"]] += 1
            stats["tracked"].append(res["tracked"]); stats.setdefault("persist", []).append(res.get("persistent", 0))
            stats["static_total"] = stats.get("static_total", 0) + (res.get("static_removed") or 0)
            stats["cons_total"] = stats.get("cons_total", 0) + (res.get("consistency_removed") or 0)
            stats.setdefault("contam", []).append(res.get("contamination_share") or 0.0)
            if res["inlier_ratio"] is not None: stats["inlier"].append(res["inlier_ratio"])
            if res["fb_share"] is not None: stats["fb"].append(res["fb_share"])
            if res["residual_px"] is not None: stats["resid"].append(res["residual_px"])
            tracks = trk.tracks
            with lock:
                latest["seq"] += 1; latest["small"] = small; latest["tracks"] = tracks
                latest["res"] = res; latest["frame"] = n
            now = time.monotonic() - t_start
            cap_lines = caption(res, n)
            if now - last_save >= a.save_every or tracked_runs == 1:
                writer.submit(small, tracks, cap_lines, res["flag"], os.path.join(still_dir, f"track_{n:05d}.jpg"))
                stats["stills_submitted"] += 1; last_save = now
            flog.write(json.dumps({"i": n, "pts_ns": int(pts_ns), "recv_ns": int(recv_ns), "tracked": res["tracked"],
                                   "flag": res["flag"], "persistent": res.get("persistent"), "static_removed": res.get("static_removed"), "consistency_removed": res.get("consistency_removed"), "contamination_share": res.get("contamination_share"), "n_prev": res.get("n_prev"), "inliers": res["inliers"], "inlier_ratio": res["inlier_ratio"],
                                   "fb_share": res["fb_share"], "residual_px": res["residual_px"],
                                   "timing": {k: round(v, 3) for k, v in res["timing"].items()}}) + "\n")
        n += 1
    stats["frames"] = n; stats["tracked_runs"] = tracked_runs
    stats["elapsed"] = time.monotonic() - t_start
    stats["lifetimes"] = trk.lifetimes()
    stats["alive_ages"] = [len(x) for x in trk.tracks]
    stats["redetects"] = trk.redetects
    cap.stop(); writer.close(); flog.close()
    stop.set()


def pct(xs, q):
    if not xs: return None
    s = sorted(xs); return round(s[min(len(s) - 1, int(q * len(s)))], 3)


def http_encoder(srv):
    """Annotated JPEG (points, health flag, fps, latency) for the browser view, at most about 10 per second."""
    seen = 0
    while not stop.is_set():
        with lock:
            seq = latest["seq"]; small = latest["small"]; tracks = list(latest["tracks"]); res = latest["res"]; n = latest["frame"]
        if seq != seen and small is not None:
            seen = seq
            img = draw(small, tracks, caption(res, n), res["flag"])
            ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                srv.set_frame(jpg.tobytes())
        time.sleep(0.1)


def on_sigint(signum, frame):
    # Ctrl+C: ask the worker to stop; the normal end of run then writes summary.json and the files close
    stop.set()


signal.signal(signal.SIGINT, on_sigint)
signal.signal(signal.SIGTERM, on_sigint)
http_srv = None
if a.http_port:
    http_srv = MjpegServer(port=a.http_port).start()
    print(f"browser view: {http_srv.url()}  (open it on the laptop; stop with Ctrl+C)", flush=True)
    threading.Thread(target=http_encoder, args=(http_srv,), daemon=True).start()
cap_thr = threading.Thread(target=worker, daemon=True)
exp_thr = threading.Thread(target=poll_exposure, daemon=True)
exp_thr.start(); cap_thr.start()

if a.show:
    # display: half-size image, ~8 Hz, reads only the latest result; never gates the worker
    cv2.namedWindow("tracks", cv2.WINDOW_NORMAL)
    seen = 0
    while cap_thr.is_alive() and not stop.is_set():
        with lock:
            seq = latest["seq"]; small = latest["small"]; tracks = list(latest["tracks"]); res = latest["res"]; n = latest["frame"]
        if seq != seen and small is not None:
            seen = seq
            shown = cv2.resize(draw(small, tracks, caption(res, n), res["flag"]), None, fx=0.5, fy=0.5,
                               interpolation=cv2.INTER_AREA)
            cv2.imshow("tracks", shown)
        if cv2.waitKey(120) & 0xFF == ord("q"):     # q in the window: same as Ctrl+C
            stop.set()
    cv2.destroyAllWindows()
else:
    while cap_thr.is_alive() and not stop.is_set():  # Ctrl+C or SIGTERM ends the wait
        cap_thr.join(0.5)
cap_thr.join(10)                                    # the worker releases the camera in cap.stop()
stop.set()
if http_srv is not None:
    http_srv.stop()
cap_thr.join()
stop.set()

rows = [json.loads(l) for l in open(os.path.join(run_dir, "frames.jsonl"))]
lt = stats["lifetimes"]
summary = {
    "run_id": run_id, "label": a.label, "profile_id": prof["profile_id"],
    "approval_level": prof["approval_level"], "scale": a.scale, "show": a.show,
    "frames_delivered": stats["frames"], "camera_frames_missing_est": stats["camera_missing"],
    "loop_fps": round(stats["frames"] / stats["elapsed"], 2), "track_rate_hz": round(stats["tracked_runs"] / stats["elapsed"], 2),
    "pts_gaps_over_50ms": sum(1 for g in stats["pts_gaps"] if g > 50), "pts_max_gap_ms": round(max(stats["pts_gaps"]), 1) if stats["pts_gaps"] else None,
    "kernel_ts_base": (None if not stats.get("kernel_to_recv_ms") else {"note": "driver timestamps are on a base offset from CLOCK_MONOTONIC; only jitter is a latency measure", "base_offset_ms_median": round(statistics.median(stats["kernel_to_recv_ms"]), 3), "jitter_about_median_ms": {"min": round(min(x - statistics.median(stats["kernel_to_recv_ms"]) for x in stats["kernel_to_recv_ms"]), 3), "p50": 0.0, "p99": round(sorted(x - statistics.median(stats["kernel_to_recv_ms"]) for x in stats["kernel_to_recv_ms"])[int(0.99*len(stats["kernel_to_recv_ms"]))-1], 3), "max": round(max(x - statistics.median(stats["kernel_to_recv_ms"]) for x in stats["kernel_to_recv_ms"]), 3)}}),
    "loop_gaps_over_50ms": sum(1 for g in stats["loop_gaps"] if g > 50), "loop_gap_ms_max": round(max(stats["loop_gaps"]), 1) if stats["loop_gaps"] else None,
    "flags": stats["flags"],
    "flag_share_GOOD": round(stats["flags"]["GOOD"] / max(1, stats["tracked_runs"]), 3),
    "tracked_median": statistics.median(stats["tracked"]) if stats["tracked"] else 0,
    "persistent_median": statistics.median(stats["persist"]) if stats.get("persist") else None,
    "removed_static_total": stats.get("static_total", 0), "removed_consistency_total": stats.get("cons_total", 0),
    "contamination_share_median": statistics.median(stats["contam"]) if stats.get("contam") else None,
    "persistent_min": min(stats["persist"]) if stats.get("persist") else None,
    "tracked_min": min(stats["tracked"]) if stats["tracked"] else 0,
    "inlier_ratio_median": pct(stats["inlier"], 0.5), "fb_share_median": pct(stats["fb"], 0.5),
    "residual_px_median": pct(stats["resid"], 0.5), "residual_px_p90": pct(stats["resid"], 0.9),
    "track_lifetime_frames_median": statistics.median(lt) if lt else None,
    "finished_tracks": len(lt), "finished_share_le2_steps": round(sum(1 for x in lt if x <= 2) / len(lt), 3) if lt else None,
    "alive_age_steps_median_at_end": statistics.median(stats["alive_ages"]) if stats.get("alive_ages") else None,
    "track_lifetime_frames_p90": pct(lt, 0.9), "track_lifetime_frames_max": max(lt) if lt else None,
    "proc_ms_p50": pct(stats["proc"], 0.5), "proc_ms_p99": pct(stats["proc"], 0.99),
    "stage_p50_ms": {k: pct(v, 0.5) for k, v in stats["stage"].items()},
    "stage_p99_ms": {k: pct(v, 0.99) for k, v in stats["stage"].items()},
    "exposure_us_last": exposure["exp_us"], "gain_last": exposure["gain"],
    "v4l2_ctrl_readback_at_start": ctrl_info["readback"], "v4l2_ctrl_requested": {"exposure": a.exposure_ctrl, "analogue_gain": a.analogue_gain_ctrl},
    "redetects": stats["redetects"], "stills_submitted": stats["stills_submitted"],
    "uncalibrated": True,
}
json.dump(summary, open(os.path.join(run_dir, "summary.json"), "w"), indent=2)
with open(os.path.join(ROOT_DIR, "logs", "runs.jsonl"), "a") as fh:
    fh.write(json.dumps(summary) + "\n")
print(json.dumps(summary, indent=2)); print("stills:", still_dir)
sys.stdout.flush()
exit_clean(0)     # clean exit: all files are closed; no native thread is left to abort the interpreter (H-3)

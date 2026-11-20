"""
Live feature tracking on the Argus mode 2 grayscale stream (nominal profile, uncalibrated).
Tracking runs on every second frame (30 Hz); stills are written by a background thread.

Usage:
  python3 -I scripts/track_view.py --seconds 30            # headless: stills + logs
  python3 -I scripts/track_view.py --seconds 30 --show     # also a live window (needs the desktop display)
"""
import argparse, datetime as dt, json, os, statistics, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2
cv2.setNumThreads(int(os.environ.get("VNAV_CV_THREADS", "0")) or cv2.getNumThreads())
from vnav_profile import load_profile
from vnav_capture import GrayCapture
from vnav_tracker import FeatureTracker, StillWriter, draw
from vnav_logging import check_write

ap = argparse.ArgumentParser()
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--show", action="store_true")
ap.add_argument("--every", type=int, default=2, help="track every Nth frame (2 = 30 Hz)")
ap.add_argument("--save-every", type=float, default=4.0)
ap.add_argument("--max-corners", type=int, default=300)
ap.add_argument("--scale", type=float, default=1.0, help="tracking input scale (0.5 = 960x540)")
a = ap.parse_args()

prof = load_profile()
run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_track"
run_dir = os.path.expanduser(f"~/vnav/logs/{run_id}")
still_dir = os.path.expanduser(f"~/vnav/stills/{run_id}")
os.makedirs(run_dir, exist_ok=True); os.makedirs(still_dir, exist_ok=True)
with open(os.path.join(run_dir, "meta.json"), "w") as fh:
    json.dump({"run_id": run_id, "profile_id": prof["profile_id"], "approval": prof["approval_level"],
               "mode": prof["config"]["sensor_mode"], "args": vars(a)}, fh, indent=2)

check_write(200e6)  # disk guard: logs + stills small, refuse if limits would be breached
cap = GrayCapture(prof); cap.start()
trk = FeatureTracker(max_corners=a.max_corners)
writer = StillWriter()
frame_log = open(os.path.join(run_dir, "frames.jsonl"), "w")
t_start = time.monotonic(); last_save = -1e9
n_frames = 0; n_tracked_runs = 0; proc_ms = []; tracked = []; loop_gaps = []
last_loop = None
if a.show:
    cv2.namedWindow("tracks", cv2.WINDOW_NORMAL)

while time.monotonic() - t_start < a.seconds:
    item = cap.read()
    if item is None:
        print("no frame"); break
    gray, pts_ns, recv_ns = item
    if last_loop is not None:
        loop_gaps.append((recv_ns - last_loop) / 1e6)
    last_loop = recv_ns
    rec = {"i": n_frames, "pts_ns": int(pts_ns), "recv_ns": int(recv_ns)}
    if n_frames % a.every == 0:
        small = gray if a.scale == 1.0 else cv2.resize(gray, None, fx=a.scale, fy=a.scale, interpolation=cv2.INTER_AREA)
        tracks, dt_ms = trk.update(small)
        n_tracked_runs += 1
        proc_ms.append(dt_ms); tracked.append(len(tracks))
        rec.update({"tracked": len(tracks), "proc_ms": round(dt_ms, 3)})
        now = time.monotonic() - t_start
        text = f"{prof['profile_id']} | tracked {len(tracks)} | frame {n_frames}"
        if now - last_save >= a.save_every or n_tracked_runs == 1:
            text = f"{prof['profile_id']} | tracked {len(tracks)} | frame {n_frames}"
            writer.submit(small, tracks, text, os.path.join(still_dir, f"track_{n_frames:05d}.jpg"))
            last_save = now
        if a.show:  # live window updates on every tracked frame
            cv2.imshow("tracks", draw(small, tracks, text)); cv2.waitKey(1)
    frame_log.write(json.dumps(rec) + "\n")
    n_frames += 1

elapsed = time.monotonic() - t_start
cap.stop(); writer.close(); frame_log.close()

rows = [json.loads(l) for l in open(os.path.join(run_dir, "frames.jsonl"))]
pts_gaps = [(rows[k]["pts_ns"] - rows[k-1]["pts_ns"]) / 1e6 for k in range(1, len(rows))]
summary = {
    "run_id": run_id, "profile_id": prof["profile_id"], "approval_level": prof["approval_level"],
    "label": "uncalibrated (nominal profile): pipeline test, no metric claims",
    "frames_delivered": n_frames, "loop_fps": round(n_frames / elapsed, 2),
    "tracked_runs": n_tracked_runs, "track_rate_hz": round(n_tracked_runs / elapsed, 2),
    "pts_interval_ms_median": round(statistics.median(pts_gaps), 3) if pts_gaps else None,
    "pts_interval_ms_sd": round(statistics.pstdev(pts_gaps), 3) if pts_gaps else None,
    "pts_gaps_over_50ms": sum(1 for g in pts_gaps if g > 50),
    "pts_max_gap_ms": round(max(pts_gaps), 1) if pts_gaps else None,
    "loop_gap_ms_max": round(max(loop_gaps), 1) if loop_gaps else None,
    "loop_gaps_over_50ms": sum(1 for g in loop_gaps if g > 50),
    "proc_ms_median": round(statistics.median(proc_ms), 3) if proc_ms else None,
    "proc_ms_p99": round(sorted(proc_ms)[int(0.99 * (len(proc_ms)-1))], 3) if proc_ms else None,
    "tracked_median": statistics.median(tracked) if tracked else 0,
    "tracked_min": min(tracked) if tracked else 0,
    "redetects": trk.redetects,
    "stills_written": writer.written, "stills_dropped": writer.dropped,
}
json.dump(summary, open(os.path.join(run_dir, "summary.json"), "w"), indent=2)
with open(os.path.expanduser("~/vnav/logs/runs.jsonl"), "a") as fh:
    fh.write(json.dumps(summary) + "\n")
print(json.dumps(summary, indent=2)); print("stills:", still_dir)

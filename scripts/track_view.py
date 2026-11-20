"""
Live feature detection and tracking on the Argus mode 2 grayscale stream.
Detect: Shi-Tomasi corners (goodFeaturesToTrack); track: pyramidal Lucas-Kanade.
Shows tracks on screen when a display is available (--show); always writes
annotated stills and a per-run log with profile id and timing.

Usage: python3 -I scripts/track_view.py --seconds 20 [--show]
"""
import argparse, datetime as dt, json, os, statistics, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2, numpy as np
from vnav_profile import load_profile
from vnav_capture import GrayCapture

ap = argparse.ArgumentParser()
ap.add_argument("--seconds", type=float, default=20)
ap.add_argument("--show", action="store_true")
ap.add_argument("--save-every", type=float, default=4.0, help="seconds between saved stills")
ap.add_argument("--max-corners", type=int, default=300)
ap.add_argument("--redetect-below", type=int, default=120, help="re-detect when tracked points fall below this")
a = ap.parse_args()

prof = load_profile()
run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_track"
run_dir = os.path.expanduser(f"~/vnav/logs/{run_id}")
still_dir = os.path.expanduser(f"~/vnav/stills/{run_id}")
os.makedirs(run_dir, exist_ok=True); os.makedirs(still_dir, exist_ok=True)
log = open(os.path.join(run_dir, "frames.jsonl"), "w")
meta = {"run_id": run_id, "profile_id": prof["profile_id"], "approval": prof["approval_level"],
        "mode": prof["config"]["sensor_mode"], "size": [prof["config"]["width"], prof["config"]["height"]],
        "params": vars(a)}
with open(os.path.join(run_dir, "meta.json"), "w") as fh:
    json.dump(meta, fh, indent=2)

cap = GrayCapture(prof)
cap.start()
lk = dict(winSize=(21, 21), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
prev = None; pts = None; tracks = None
t_start = time.monotonic(); last_save = -1e9
n = 0; proc_ms = []; tracked_hist = []; lens = []; redetects = 0
if a.show:
    cv2.namedWindow("tracks", cv2.WINDOW_NORMAL)

while time.monotonic() - t_start < a.seconds:
    item = cap.read()
    if item is None:
        print("no frame"); break
    gray, pts_ns, recv_ns = item
    t0 = time.perf_counter()
    if prev is None:
        pts = cv2.goodFeaturesToTrack(gray, a.max_corners, 0.01, 8)
        tracks = [[p[0]] for p in pts] if pts is not None else []
        redetects += 1
    else:
        if pts is not None and len(pts) > 0:
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, gray, pts, None, **lk)
            keep = []
            new_tracks = []
            for i, (ok, p) in enumerate(zip(st.reshape(-1), nxt.reshape(-1, 2))):
                if ok and 0 <= p[0] < gray.shape[1] and 0 <= p[1] < gray.shape[0]:
                    tracks[i].append(p)
                    keep.append(i); new_tracks.append(tracks[i])
            tracks = new_tracks
            pts = nxt.reshape(-1, 1, 2)[keep]
        if pts is None or len(pts) < a.redetect_below:
            fresh = cv2.goodFeaturesToTrack(gray, a.max_corners, 0.01, 8)
            redetects += 1
            if fresh is not None:
                pts = fresh if pts is None or len(pts) == 0 else np.vstack([pts, fresh[:max(0, a.max_corners - len(pts))]])
                tracks = tracks + [[p[0]] for p in fresh[:max(0, a.max_corners - len(tracks))]]
            tracks = tracks[:len(pts)]
    prev = gray
    dt_ms = (time.perf_counter() - t0) * 1e3
    proc_ms.append(dt_ms)
    n_tr = len(tracks)
    tracked_hist.append(n_tr)
    lens = [len(t) for t in tracks]
    rec = {"n": n, "pts_ns": int(pts_ns), "recv_monotonic_ns": int(recv_ns),
           "tracked": n_tr, "median_track_len": float(np.median(lens)) if lens else 0,
           "proc_ms": round(dt_ms, 3)}
    log.write(json.dumps(rec) + "\n")
    now = time.monotonic() - t_start
    if now - last_save >= a.save_every or n == 0:
        vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        for t in tracks:
            if len(t) >= 2:
                for p0, p1 in zip(t[:-1], t[1:]):
                    cv2.line(vis, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), (0, 200, 255), 1)
            cv2.circle(vis, (int(t[-1][0]), int(t[-1][1])), 3, (0, 255, 0), -1)
        cv2.putText(vis, f"{prof['profile_id']} | tracked {n_tr} | frame {n}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        cv2.imwrite(os.path.join(still_dir, f"track_{n:05d}.jpg"), vis)
        last_save = now
        if a.show:
            cv2.imshow("tracks", vis); cv2.waitKey(1)
    n += 1

cap.stop(); log.close()
ints = []
with open(os.path.join(run_dir, "frames.jsonl")) as fh:
    rows = [json.loads(l) for l in fh]
for k in range(1, len(rows)):
    ints.append((rows[k]["pts_ns"] - rows[k-1]["pts_ns"]) / 1e6)
summary = {
    "run_id": run_id, "profile_id": prof["profile_id"], "approval_level": prof["approval_level"],
    "frames": n, "fps_measured": round(n / (time.monotonic() - t_start), 2),
    "interval_ms_mean": round(statistics.mean(ints), 3) if ints else None,
    "interval_ms_sd": round(statistics.pstdev(ints), 3) if ints else None,
    "proc_ms_median": round(statistics.median(proc_ms), 3) if proc_ms else None,
    "proc_ms_p99": round(sorted(proc_ms)[int(0.99 * len(proc_ms))], 3) if proc_ms else None,
    "tracked_median": float(np.median(tracked_hist)) if tracked_hist else 0,
    "tracked_min": int(min(tracked_hist)) if tracked_hist else 0,
    "redetects": redetects,
    "label": "uncalibrated (nominal profile): pipeline test, no metric claims",
}
with open(os.path.join(run_dir, "summary.json"), "w") as fh:
    json.dump(summary, fh, indent=2)
with open(os.path.expanduser("~/vnav/logs/runs.jsonl"), "a") as fh:
    fh.write(json.dumps(summary) + "\n")
print(json.dumps(summary, indent=2))
print("stills:", still_dir)

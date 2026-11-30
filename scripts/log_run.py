"""
Logging pass: raw grayscale at tracking resolution (960x540) and rate (30 Hz) to disk.
Camera frame drops are counted from timestamps; logger drops are counted when the write queue
is full (the capture never waits for the disk). Uncalibrated nominal profile.
Usage: python3 -I scripts/log_run.py --seconds 180
"""
import argparse, datetime as dt, json, os, queue, statistics, sys, threading, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2
from vnav_profile import load_profile
from vnav_capture import open_capture
from vnav_logging import check_write

ap = argparse.ArgumentParser(); ap.add_argument("--seconds", type=float, default=180)
ap.add_argument("--label", default="logging pass")
ap.add_argument("--queue", type=int, default=256, help="frames in flight (256 = ~133 MB RAM)")
ap.add_argument("--chunk", type=int, default=8, help="frames per disk write")
ap.add_argument("--sink", default="disk", choices=["disk", "null"], help="null = same pipeline, no disk write (test)")
a = ap.parse_args()
prof = load_profile()
FRAME_MS = 1000.0 / prof["config"]["fps"]
W, H = 960, 540
expected_bytes = int(a.seconds * 30) * W * H
if a.sink == "disk": check_write(expected_bytes)
rid = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_log"
d = os.path.expanduser(f"~/vnav/logs/{rid}"); os.makedirs(d, exist_ok=True)

q = queue.Queue(maxsize=a.queue)
stats = {"write_s": 0.0, "written": 0, "logger_drops": 0, "max_q": 0}
def writer():
    dev = "/dev/null" if a.sink == "null" else os.path.join(d, "frames_960x540_gray_u8.raw")
    with open(dev, "wb") as fh, open(os.path.join(d, "index.jsonl"), "w") as idx:
        buf = []
        def flush():
            if not buf: return
            t0 = time.perf_counter()
            fh.write(b"".join(x.tobytes() for x in buf))
            stats["write_s"] += time.perf_counter() - t0
            stats["written"] += len(buf); buf.clear()
        while True:
            item = q.get()
            if item is None:
                flush(); break
            img, i, pts, recv = item
            buf.append(img)
            idx.write(json.dumps({"i": i, "pts_ns": int(pts), "recv_ns": int(recv)}) + "\n")
            if len(buf) >= a.chunk: flush()
th = threading.Thread(target=writer, daemon=True); th.start()

cap = open_capture(prof); cap.start()
t_start = time.monotonic(); n = 0; saved = 0; last_pts = None; gaps = []; cam_missing = 0
while time.monotonic() - t_start < a.seconds:
    item = cap.read()
    if item is None: break
    gray, pts, recv = item
    if last_pts is not None:
        g = (pts - last_pts) / 1e6; gaps.append(g)
        if g > 1.5 * FRAME_MS: cam_missing += int(round(g / FRAME_MS)) - 1
    last_pts = pts
    if n % 2 == 0:                       # 30 Hz
        small = cv2.resize(gray, (W, H), interpolation=cv2.INTER_AREA)
        try:
            q.put_nowait((small, saved, pts, recv)); saved += 1
            stats["max_q"] = max(stats["max_q"], q.qsize())
        except queue.Full:
            stats["logger_drops"] += 1
    n += 1
cap.stop(); q.put(None); th.join()
elapsed = time.monotonic() - t_start
size = saved * W * H if a.sink == "null" else os.path.getsize(os.path.join(d, "frames_960x540_gray_u8.raw"))
summary = {
    "run_id": rid, "label": a.label, "profile_id": prof["profile_id"], "uncalibrated": True,
    "seconds": round(elapsed, 1), "camera_frames_delivered": n, "camera_frames_missing_est": cam_missing,
    "camera_gaps_over_50ms": sum(1 for g in gaps if g > 50),
    "logged_frames": saved, "written_frames": stats["written"], "logger_drops": stats["logger_drops"],
    "max_queue_depth": stats["max_q"], "queue_limit": a.queue, "chunk_frames": a.chunk, "bytes": size, "rate_hz": round(saved / elapsed, 2),
    "write_MB_per_s_effective": round(size / 1e6 / max(stats["write_s"], 1e-6), 1),
    "disk_write_seconds_total": round(stats["write_s"], 2),
    "frame_interval_ms_median": round(statistics.median(gaps), 3) if gaps else None,
    "frame_interval_ms_sd": round(statistics.pstdev(gaps), 3) if gaps else None,
    "storage": ("none (sink=null test)" if a.sink == "null" else "system SD/eMMC (NVMe not installed)"), "sink": a.sink,
}
json.dump(summary, open(os.path.join(d, "summary.json"), "w"), indent=2)
with open(os.path.expanduser("~/vnav/logs/runs.jsonl"), "a") as fh:
    fh.write(json.dumps(summary) + "\n")
print(json.dumps(summary, indent=2)); print("log:", d)

"""
Capture-to-app latency probe on the Argus path (mode 2, grayscale).
For each frame: latency = (time the frame reaches Python) - (frame capture timestamp).
Timebases are checked: GStreamer pipeline clock vs CLOCK_MONOTONIC.
Usage: python3 -I scripts/latency_probe.py --frames 600 --label "..."
"""
import argparse, json, os, statistics, time
import gi
gi.require_version("Gst", "1.0"); gi.require_version("GstApp", "1.0")
from gi.repository import Gst, GstApp

PIPE = ("nvarguscamerasrc sensor-id=0 sensor-mode=2 exposuretimerange='\"13000 16000000\"' ! "
        "video/x-raw(memory:NVMM),width=1920,height=1080,framerate=60/1 ! "
        "nvvidconv ! video/x-raw,format=GRAY8 ! appsink name=sink drop=false max-buffers=4 sync=false")

ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=int, default=600)
ap.add_argument("--label", default="latency probe")
a = ap.parse_args()

Gst.init(None)
pipe = Gst.parse_launch(PIPE)
sink = pipe.get_by_name("sink")
clock = pipe.get_pipeline_clock()
base = pipe.get_base_time()
pipe.set_state(Gst.State.PLAYING)

# timebase check: GStreamer clock vs CLOCK_MONOTONIC, read back to back
g0 = clock.get_time(); m0 = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
offsets = []
rows = []
for i in range(a.frames):
    s = sink.emit("pull-sample")
    recv_m = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    if s is None:
        break
    buf = s.get_buffer()
    pts = buf.pts  # ns, relative to base time
    if pts == Gst.CLOCK_TIME_NONE:
        continue
    cap_ns_gst = base + pts           # capture timestamp on the GStreamer clock
    now_gst = clock.get_time()
    offsets.append(now_gst - time.clock_gettime_ns(time.CLOCK_MONOTONIC))
    rows.append((cap_ns_gst, now_gst, recv_m))
pipe.set_state(Gst.State.NULL)

if len(rows) < 10:
    raise SystemExit("too few frames with timestamps: %d" % len(rows))

# Buffer PTS on this path are relative to the pipeline start (base_time = 0), not
# the monotonic clock. The absolute start offset T0 is unknown, so estimate it as the
# smallest (receive - pts) seen. Delivery delay relative to the earliest frame is then
# (receive - pts - T0) >= 0. Absolute capture latency needs a reference (see report).
off = statistics.median(offsets)  # gst clock minus monotonic
recv = [recv_m + off for (_, _, recv_m) in rows]
pts_ns = [cap - base for (cap, _, _) in rows]
T0 = min(r - p for r, p in zip(recv, pts_ns))
lat = sorted((r - p - T0) / 1e6 for r, p in zip(recv, pts_ns))
intervals = [(pts_ns[k] - pts_ns[k-1]) / 1e6 for k in range(1, len(pts_ns))]
def pct(p): return lat[min(len(lat)-1, int(p*len(lat)))]
res = {
    "label": a.label,
    "frames_timestamped": len(rows),
    "clock_offset_gst_minus_monotonic_ms": round(off/1e6, 3),
    "clock_offset_spread_ms": round((max(offsets)-min(offsets))/1e6, 3),
    "capture_interval_ms_mean": round(statistics.mean(intervals), 3),
    "capture_interval_ms_sd": round(statistics.pstdev(intervals), 3),
    "delivery_delay_ms_relative_to_earliest_frame": {
        "median": round(pct(0.5), 2), "p95": round(pct(0.95), 2), "p99": round(pct(0.99), 2),
        "max": round(lat[-1], 2)},
    "absolute_capture_latency": "NOT measured: Argus PTS are relative to pipeline start; offset unknown",
}
print(json.dumps(res, indent=2))
os.makedirs(os.path.expanduser("~/vnav/logs"), exist_ok=True)
with open(os.path.expanduser("~/vnav/logs/latency_probe.jsonl"), "a") as fh:
    fh.write(json.dumps(res) + "\n")

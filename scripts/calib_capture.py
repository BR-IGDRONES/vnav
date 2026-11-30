"""
Calibration capture (REAL CAMERA, operator step). Fixed exposure and gain, grayscale, mode from the
active profile. Saves PNG frames plus an index with timestamps, sequence numbers, exposure and gain.
NOT RUN YET: needs the camera and the printed board in view.
Usage: python3 -I scripts/calib_capture.py --session <name> --frames 60 --exposure-ms 16 --gain 4
"""
import argparse, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2
from vnav_profile import load_profile
from vnav_capture import open_capture, v4l2_set_command


from vnav_logging import check_write

ap = argparse.ArgumentParser()
ap.add_argument("--session", default=dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
ap.add_argument("--profile", default="OV9281_hw_lens_pending", help="camera profile (default: uncalibrated OV9281 bench profile)")
ap.add_argument("--frames", type=int, default=60)
ap.add_argument("--every", type=int, default=2, help="keep every Nth frame (spreads views)")
ap.add_argument("--exposure-ms", type=float, default=16.0)
ap.add_argument("--gain", type=float, default=4.0)
a = ap.parse_args()
prof = load_profile(a.profile)
W, H = prof["config"]["width"], prof["config"]["height"]
check_write(a.frames * W * H)                       # PNG is smaller than raw; this is a conservative check
out = os.path.expanduser(f"~/vnav/logs/calib/{a.session}")
if os.path.exists(out) and os.listdir(out):
    ap.error(f"refusing to overwrite non-empty calibration session: {out}")
os.makedirs(out, exist_ok=True)
if prof["capture"]["backend"] == "v4l2":
    import subprocess
    cmd = v4l2_set_command(prof["capture"]["device"], exposure=None, analogue_gain=None)  # OV9281: control values are set by the operator; see docs/calibration_ov9281.md
    if cmd: subprocess.run(cmd, check=True)
cap = open_capture(prof, exposure_ns=int(a.exposure_ms * 1e6), gain=a.gain)
cap.start()
index = []; kept = 0; n = 0
while kept < a.frames:
    item = cap.read()
    if item is None:
        break
    gray, pts, recv = item
    if n % a.every == 0:
        fn = f"view_{kept:03d}.png"
        cv2.imwrite(os.path.join(out, fn), gray)
        index.append({"file": fn, "seq": n, "pts_ns": int(pts), "recv_monotonic_ns": int(recv),
                      "exposure_ms": a.exposure_ms, "gain_requested": a.gain})
        kept += 1
    n += 1
cap.stop()
meta = {"session": a.session, "profile_id": prof["profile_id"], "mode": prof["config"]["sensor_mode"],
        "size": [W, H], "exposure_ms_requested": a.exposure_ms, "gain_requested": a.gain,
        "frames_kept": kept, "frames_seen": n, "uncalibrated_profile_in_use": prof.get("uncalibrated", False)}
with open(os.path.join(out, "index.json"), "w") as fh:
    json.dump({"meta": meta, "frames": index}, fh, indent=1)
print(json.dumps(meta, indent=1)); print("session:", out)

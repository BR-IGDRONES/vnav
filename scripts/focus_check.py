#!/usr/bin/env python3
"""
Live focus / exposure check through the runtime capture path (Argus,
nvarguscamerasrc, mode 2), so the numbers match what the pipeline will see.

Captures one frame (after a warm-up), then reports:
  * sharpness: variance of the Laplacian over the full frame and over a
    central region of interest (higher = sharper);
  * brightness: mean and 99.9th percentile of the luma, and clipped-pixel share;
  * camera controls read back from V4L2 (exposure, gain) after capture.

Usage:
  python3 -I scripts/focus_check.py --label "F4 focus 3.0m" [--roi 0.25]
Saves the frame and appends one JSON line to logs/focus_checks.jsonl.
"""
import argparse
import datetime as dt
import json
import os
import subprocess

import cv2
import numpy as np

ROOT = os.path.expanduser("~/vnav")


def capture(path, warmup, fixed):
    if fixed:  # exposure and gain locked so scores compare fairly between focus steps
        ctrl = "exposuretimerange='\"16000000 16000000\"' gainrange='\"4 4\"'"
    else:
        ctrl = "exposuretimerange='\"13000 16000000\"'"
    pipe = (
        f"gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 sensor-mode=2 "
        f"num-buffers={warmup + 1} {ctrl} ! "
        "'video/x-raw(memory:NVMM),width=1920,height=1080,framerate=60/1' ! "
        "nvvidconv ! 'video/x-raw,format=I420' ! jpegenc quality=95 ! "
        f"multifilesink location={path} max-files=1"
    )
    r = subprocess.run(pipe, shell=True, capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not os.path.exists(path):
        raise SystemExit("capture failed:\n" + r.stderr[-800:])


def v4l2_value(ctrl):
    r = subprocess.run(["v4l2-ctl", "-d", "/dev/video0", "-C", ctrl],
                       capture_output=True, text=True)
    return r.stdout.strip()


def score(img, roi_frac):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    lap = cv2.Laplacian(gray, cv2.CV_32F)
    h, w = gray.shape
    rh, rw = int(h * roi_frac), int(w * roi_frac)
    y0, x0 = (h - rh) // 2, (w - rw) // 2
    roi = lap[y0:y0 + rh, x0:x0 + rw]
    return {
        "lap_var_full": round(float(lap.var()), 2),
        "lap_var_centre": round(float(roi.var()), 2),
        "luma_mean": round(float(gray.mean()), 1),
        "luma_p999": round(float(np.percentile(gray, 99.9)), 1),
        "clipped_share": round(float((gray >= 250).mean()), 5),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--roi", type=float, default=0.25, help="centre ROI size as fraction of each side")
    ap.add_argument("--warmup", type=int, default=30, help="frames before the saved one (AE settles)")
    ap.add_argument("--fixed", action="store_true", help="lock exposure 16 ms and gain 4x (use for focus sweeps)")
    a = ap.parse_args()

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    outdir = os.path.join(ROOT, "stills", "focus")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, f"focus_{stamp}.jpg")
    capture(path, a.warmup, a.fixed)
    img = cv2.imread(path)
    res = score(img, a.roi)
    rec = {
        "time": stamp,
        "label": a.label,
        "file": path,
        **res,
        "v4l2_exposure_us": v4l2_value("exposure"),
        "v4l2_gain": v4l2_value("gain"),
    }
    print(json.dumps(rec, indent=2))
    logs = os.path.join(ROOT, "logs")
    os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, "focus_checks.jsonl"), "a") as fh:
        fh.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()

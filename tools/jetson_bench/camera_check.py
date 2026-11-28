#!/usr/bin/env python3
"""UNTESTED (Jetson only). Camera check for the IMX477 / OV9281 bench: format, fps, dropped frames, exposure readback.
Uses v4l2-ctl for formats and controls, and OpenCV (GStreamer pipeline with the Argus sensor, mode 2 for IMX477) for frames.
Writes camera_check.json. Does NOT change any camera setting; exposure is read back only (see docs/exposure_units.md).
Usage: camera_check.py --device /dev/video0 --seconds 60 --out camera_check.json [--gst]"""
import argparse, json, subprocess, time
import numpy as np
import cv2

def v4l(args):
    return subprocess.run(["v4l2-ctl", *args], capture_output=True, text=True).stdout

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="/dev/video0")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--gst", action="store_true", help="IMX477 via Argus: nvarguscamerasrc sensor-id=0 sensor-mode=2")
    ap.add_argument("--out", default="camera_check.json")
    a = ap.parse_args()
    res = {"labels": ["UNTESTED", "Jetson bench", "not a flight result"], "device": a.device}
    res["formats"] = v4l(["-d", a.device, "--list-formats-ext"])
    res["controls_read_back"] = v4l(["-d", a.device, "--get-ctrl=exposure,gain"])   # read only
    if a.gst:
        pipe = ("nvarguscamerasrc sensor-id=0 sensor-mode=2 ! video/x-raw(memory:NVMM),width=1920,height=1080,"
                "framerate=60/1 ! nvvidconv ! video/x-raw,format=GRAY8 ! appsink drop=true max-buffers=1")
    else:
        pipe = a.device
    cap = cv2.VideoCapture(pipe, cv2.CAP_GSTREAMER if a.gst else cv2.CAP_V4L2)
    if not cap.isOpened():
        res["error"] = "camera not opened"
    else:
        t0 = time.monotonic(); n = 0; last_seq = None; dropped = 0; stamps = []; means = []
        while time.monotonic() - t0 < a.seconds:
            ok, f = cap.read()
            t = time.monotonic()
            if not ok:
                dropped += 1
                continue
            n += 1; stamps.append(t); means.append(float(np.mean(f)))
        cap.release()
        dt = np.diff(stamps) if len(stamps) > 1 else np.array([0.0])
        res.update({"frames": n, "fps": n / max(1e-9, a.seconds), "frame_interval_ms_median": float(np.median(dt) * 1000),
                    "frame_interval_ms_p99": float(np.percentile(dt, 99) * 1000), "failed_reads": dropped,
                    "grey_mean_min": min(means) if means else None, "grey_mean_max": max(means) if means else None,
                    "gaps_over_1p5x_interval": int(np.sum(dt > 1.5 * np.median(dt))) if len(dt) else 0})
    json.dump(res, open(a.out, "w"), indent=2)
    print(json.dumps({k: v for k, v in res.items() if k not in ("formats", "controls_read_back")}, indent=2))

if __name__ == "__main__":
    main()

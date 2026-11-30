#!/usr/bin/env python3
"""Camera-only OV9281 timing/reliability soak; does not connect to a flight controller."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vnav_camera_soak import PROFILES_SECONDS, summarize
from vnav_profile import load_profile
from vnav_capture import open_capture

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--profile", choices=PROFILES_SECONDS, default="DEVELOPMENT")
ap.add_argument("--out", default=None, help="new evidence directory; refuses existing directory")
ap.add_argument("--camera-profile", default="OV9281_hw_lens_pending")
a = ap.parse_args()
target = PROFILES_SECONDS[a.profile]
run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + a.profile.lower()
out = Path(a.out) if a.out else ROOT / "logs" / "ov9281_soaks" / run_id
if out.exists() and any(out.iterdir()):
    ap.error(f"refusing to overwrite nonempty evidence directory: {out}")
out.mkdir(parents=True, exist_ok=True)
profile = load_profile(a.camera_profile)
if profile["capture"]["backend"] != "v4l2" or profile["camera"]["model"].find("OV9281") < 0:
    ap.error("camera profile must select the OV9281 V4L2 path")
stop = False
def request_stop(_sig, _frame):
    global stop
    stop = True
signal.signal(signal.SIGINT, request_stop)
signal.signal(signal.SIGTERM, request_stop)
rows = []; error = None; cap = None; start_ns = time.monotonic_ns()
(out / "meta.json").write_text(json.dumps({"label":"OV9281 daylight camera only", "profile":a.profile,
    "target_duration_s":target,"camera_profile":a.camera_profile,"requested_fps":profile["config"]["fps"],
    "resolution":[profile["config"]["width"],profile["config"]["height"]], "start_local":dt.datetime.now().astimezone().isoformat()},indent=2))
with (out / "frames.jsonl").open("x") as f:
    try:
        cap = open_capture(profile); cap.start()
        start_ns = time.monotonic_ns(); deadline = start_ns + int(target*1e9)
        while not stop and time.monotonic_ns() < deadline:
            item = cap.read()
            if item is None:
                continue
            _frame, pts, recv = item
            seq = cap.last_seq if profile["capture"]["backend"] == "v4l2" else None
            row={"n":len(rows)+1,"pts_ns":int(pts),"recv_ns":int(recv),"seq":seq}
            rows.append(row); f.write(json.dumps(row)+"\n")
            if len(rows)%500==0: f.flush()
    except Exception as exc:
        error=repr(exc)
    finally:
        if cap is not None:
            try: cap.stop()
            except Exception as exc: error=error or ("shutdown: "+repr(exc))
        f.flush(); os.fsync(f.fileno())
end_ns=time.monotonic_ns()
result=summarize(a.profile,target,rows,start_ns,end_ns,error=error,clean_shutdown=(cap is not None and error is None))
result["end_local"]=dt.datetime.now().astimezone().isoformat()
(out/"summary.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
sys.exit(0 if result["acceptance_pass"] else 1)

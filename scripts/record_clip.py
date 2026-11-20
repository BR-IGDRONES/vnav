"""Record a short grayscale clip (mode 2, Argus) with per-frame timestamps, for replay.
Usage: python3 -I scripts/record_clip.py --seconds 5"""
import argparse, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np
from vnav_profile import load_profile
from vnav_capture import GrayCapture
from vnav_logging import check_write

ap = argparse.ArgumentParser(); ap.add_argument("--seconds", type=float, default=5)
a = ap.parse_args()
prof = load_profile()
W, H = prof["config"]["width"], prof["config"]["height"]
frames = int(a.seconds * prof["config"]["fps"])
need = frames * W * H
check_write(need)
cid = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_clip"
d = os.path.expanduser(f"~/vnav/logs/{cid}"); os.makedirs(d, exist_ok=True)
cap = GrayCapture(prof); cap.start()
idx = open(os.path.join(d, "index.jsonl"), "w")
with open(os.path.join(d, "frames_gray_u8.raw"), "wb") as fh:
    n = 0
    while n < frames:
        item = cap.read()
        if item is None: break
        gray, pts, recv = item
        gray.tofile(fh)
        idx.write(json.dumps({"i": n, "pts_ns": int(pts), "recv_ns": int(recv)}) + "\n")
        n += 1
cap.stop(); idx.close()
meta = {"clip_id": cid, "profile_id": prof["profile_id"], "frames": n, "width": W, "height": H,
        "format": "uint8 gray, row-major, frames back to back", "bytes": n * W * H}
json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=2)
print(json.dumps(meta, indent=2)); print("clip:", d)

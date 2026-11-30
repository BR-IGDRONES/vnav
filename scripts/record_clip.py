"""Record a short grayscale clip using the active profile's capture backend, for replay.
Usage: python3 -I scripts/record_clip.py --seconds 5"""
import argparse, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np
from vnav_profile import load_profile
from vnav_capture import open_capture
from vnav_logging import check_write
from vnav_tracker import FeatureTracker, result_digest
import cv2, hashlib

ap = argparse.ArgumentParser(); ap.add_argument("--seconds", type=float, default=5)
a = ap.parse_args()
prof = load_profile()
W, H = prof["config"]["width"], prof["config"]["height"]
frames = int(a.seconds * prof["config"]["fps"])
need = frames * W * H
check_write(need)
cid = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_clip"
d = os.path.expanduser(f"~/vnav/logs/{cid}"); os.makedirs(d, exist_ok=True)
cap = open_capture(prof); cap.start()
idx = open(os.path.join(d, "index.jsonl"), "w")
trk = FeatureTracker(max_corners=300)   # "live" pass, same code and settings as track_view.py
live_digests = []
with open(os.path.join(d, "frames_gray_u8.raw"), "wb") as fh:
    n = 0
    while n < frames:
        item = cap.read()
        if item is None: break
        gray, pts, recv = item
        gray.tofile(fh)
        idx.write(json.dumps({"i": n, "pts_ns": int(pts), "recv_ns": int(recv)}) + "\n")
        if n % 2 == 0:
            small = cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            res = trk.update(small)
            live_digests.append(result_digest(n, res, trk.tracks))
        n += 1
cap.stop(); idx.close()
live_hash = hashlib.sha256("".join(live_digests).encode()).hexdigest()
meta = {"live_sha256_over_tracked_frames": live_hash, "clip_id": cid, "profile_id": prof["profile_id"], "frames": n, "width": W, "height": H,
        "format": "uint8 gray, row-major, frames back to back", "bytes": n * W * H}
json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=2)
print(json.dumps(meta, indent=2)); print("clip:", d)

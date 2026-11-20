"""Replay a recorded clip through the same tracker the live run uses, and hash the outputs.
Two replays of the same clip must give identical hashes. Usage: python3 -I scripts/replay_clip.py <clip_dir>"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2, numpy as np
from vnav_tracker import FeatureTracker

clip = sys.argv[1]
meta = json.load(open(os.path.join(clip, "meta.json")))
W, H, n = meta["width"], meta["height"], meta["frames"]
frames = np.memmap(os.path.join(clip, "frames_gray_u8.raw"), dtype=np.uint8, mode="r", shape=(n, H, W))
EVERY, SCALE = 2, 0.5                 # same settings as the live run (30 Hz, half resolution)
trk = FeatureTracker(max_corners=300)
h = hashlib.sha256(); per = []
for i in range(n):
    if i % EVERY: continue
    g = np.asarray(frames[i])
    small = cv2.resize(g, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
    tracks, _ = trk.update(small)
    ends = np.array([t[-1] for t in tracks], dtype=np.float64).round(3) if tracks else np.zeros((0, 2))
    h.update(np.int64(i).tobytes()); h.update(ends.tobytes())
    per.append(len(tracks))
res = {"clip": os.path.basename(clip), "tracked_frames": len(per), "tracked_per_frame_median": float(np.median(per)),
       "tracked_min": int(min(per)), "redetects": trk.redetects, "sha256": h.hexdigest()}
print(json.dumps(res, indent=2))

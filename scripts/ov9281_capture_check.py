"""Check the V4L2 GREY capture path on the OV9281 (profile-selected backend).
Reports frame count, buffer PTS intervals (from the V4L2 buffer timestamp) and receive intervals
(CLOCK_MONOTONIC at pull). Usage: python3 -I scripts/ov9281_capture_check.py --profile <id> --seconds 20"""
import argparse, os, statistics, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vnav_profile import load_profile
from vnav_capture import open_capture

ap = argparse.ArgumentParser()
ap.add_argument("--profile", default="OV9281_hw_lens_pending")
ap.add_argument("--seconds", type=float, default=20)
a = ap.parse_args()
prof = load_profile(a.profile)
cap = open_capture(prof)
cap.start()
pts, recv, shape = [], [], None
t_end = time.monotonic() + a.seconds
while time.monotonic() < t_end:
    r = cap.read()
    if r is None:
        continue
    frame, p, rc = r
    shape = frame.shape
    pts.append(p); recv.append(rc)
cap.stop()
n = len(pts)
dp = [(b - a_) / 1e6 for a_, b in zip(pts, pts[1:])]
dr = [(b - a_) / 1e6 for a_, b in zip(recv, recv[1:])]
print(f"profile={prof['profile_id']} backend={prof['capture']['backend']} frame shape={shape}")
print(f"frames={n} over {(recv[-1]-recv[0])/1e9:.2f} s")
print(f"buffer PTS interval ms: median={statistics.median(dp):.3f} min={min(dp):.3f} max={max(dp):.3f} "
      f"fps={1000/statistics.mean(dp):.2f} PTS-zero-count={sum(1 for p in pts if p == 0)}")
print(f"receive interval ms (CLOCK_MONOTONIC at pull): median={statistics.median(dr):.3f} "
      f"min={min(dr):.3f} max={max(dr):.3f} over_25ms={sum(1 for x in dr if x > 25)}")

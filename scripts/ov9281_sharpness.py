"""Live sharpness reading for focusing the OV9281 (V4L2 path, profile OV9281_hw_lens_pending).
Reads 20 frames after a warm-up and prints the variance of the Laplacian over the centre crop.
Higher is sharper. Use while turning the focus ring; keep the best position.
Usage: python3 -I scripts/ov9281_sharpness.py [--profile OV9281_hw_lens_pending] [--frames 20]
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import cv2
from vnav_profile import load_profile
from vnav_capture import open_capture

ap = argparse.ArgumentParser()
ap.add_argument("--profile", default="OV9281_hw_lens_pending")
ap.add_argument("--frames", type=int, default=20)
a = ap.parse_args()
prof = load_profile(a.profile)
cap = open_capture(prof)
cap.start()
for _ in range(3):
    cap.read()                                   # warm-up
try:
    for k in range(a.frames):
        g, ts, rc = cap.read()
        h, w = g.shape
        crop = g[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
        v = cv2.Laplacian(crop, cv2.CV_64F).var()
        print(f"frame {k:3d}  sharpness (Laplacian variance, centre crop) {v:10.1f}", flush=True)
finally:
    cap.stop()

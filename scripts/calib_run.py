"""
Run the calibration pipeline on a folder of captured grayscale images (REAL CAMERA session, later).
Usage: python3 -I scripts/calib_run.py <session_dir> [--profile-id <id>]
Writes calibration YAML (standard and rational), coverage.png and report.json into <session_dir>/calib/.
"""
import argparse, json, os, sys, glob
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import cv2
import vnav_calib as c

ap = argparse.ArgumentParser(); ap.add_argument("session_dir")
ap.add_argument("--profile-id", default=None)
a = ap.parse_args()
index = json.load(open(os.path.join(a.session_dir, "index.json")))
meta_in = index["meta"]
files = [os.path.join(a.session_dir, f["file"]) for f in index["frames"]]
imgs = [cv2.imread(f, cv2.IMREAD_GRAYSCALE) for f in files]
size = (imgs[0].shape[1], imgs[0].shape[0])
meta = {"profile_id": a.profile_id or meta_in["profile_id"], "mode": meta_in["mode"], "session": meta_in["session"],
        "exposure_ms_requested": meta_in["exposure_ms_requested"], "gain_requested": meta_in["gain_requested"],
        "lens": "see profile", "focus": "3.00 m (bench, development)", "aperture": "F4"}
rep = c.run_pipeline(imgs, size, os.path.join(a.session_dir, "calib"), meta)
print(json.dumps({k: rep[k] for k in rep if k not in ("standard", "rational")}, indent=1))

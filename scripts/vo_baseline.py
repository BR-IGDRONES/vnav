"""
Drift-baseline tool for relative motion (Phase 4). Works on any recorded dataset folder that
contains frames_960x540_gray_u8.raw and meta.json (same layout as record_clip / replay).

Reports per step: similarity estimate (rotation, scale, translation px), health flag, and the
integrated path in image pixels. If gt.json with ground-truth matrices exists, also reports
error and drift against ground truth. For real flights, drift must be measured against an
external reference (known path or GPS) in metres. Pixel path is not metres until calibrated.

Usage: python3 -I scripts/vo_baseline.py <dataset_dir> [--out <json>]
Label on every output: uncalibrated, nominal profile.
"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src")); sys.path.insert(0, os.path.expanduser("~/vnav/scripts"))
import numpy as np, cv2
import vnav_tracker as vt
from vnav_profile import load_profile
import synth_tests as st

ap = argparse.ArgumentParser(); ap.add_argument("dataset"); ap.add_argument("--out")
a = ap.parse_args()
meta = json.load(open(os.path.join(a.dataset, "meta.json")))
W, H, n = meta["width"], meta["height"], meta["frames"]
frames = np.memmap(os.path.join(a.dataset, "frames_960x540_gray_u8.raw"), dtype=np.uint8, mode="r", shape=(n, H, W))
gt_path = os.path.join(a.dataset, "gt.json")
Ms = None
if os.path.exists(gt_path):
    g = json.load(open(gt_path))
    if g.get("matrices_base_to_frame"):
        Ms = [np.array(M) for M in g["matrices_base_to_frame"]]

trk = vt.FeatureTracker(max_corners=300)
acc = np.eye(3); path_px = 0.0; flags = {"GOOD": 0, "LOW_TEXTURE": 0, "LOST": 0}
steps = []; acc_gt = np.eye(3); rot_err = []; scl_err = []; tr_err = []
centre = np.array([W / 2, H / 2, 1.0])
for s in range(n):
    r = trk.update(np.asarray(frames[s])); flags[r["flag"]] += 1
    rec = {"s": s, "flag": r["flag"], "tracked": r["tracked"], "persistent": r.get("persistent")}
    if s >= 1:
        pairs = [(t[-2], t[-1]) for t in trk.tracks if len(t) >= 2]
        if len(pairs) >= 8:
            src = np.float32([p for p, _ in pairs]); dst = np.float32([q for _, q in pairs])
            A, _ = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0)
            if A is not None:
                rot = math.degrees(math.atan2(A[1, 0], A[0, 0])); sc = math.hypot(A[0, 0], A[1, 0])
                rec.update({"rot_deg": round(rot, 4), "scale": round(sc, 5), "tx_px": round(float(A[0, 2]), 3), "ty_px": round(float(A[1, 2]), 3)})
                acc = st.to3(A) @ acc
                path_px += float(np.hypot(A[0, 2], A[1, 2]))
                if Ms is not None:
                    G = st.to3(Ms[s]) @ np.linalg.inv(st.to3(Ms[s - 1]))
                    rot_err.append(abs(rot - math.degrees(math.atan2(G[1, 0], G[0, 0]))))
                    scl_err.append(100 * abs(sc - math.hypot(G[0, 0], G[1, 0])) / math.hypot(G[0, 0], G[1, 0]))
                    tr_err.append(float(np.hypot(A[0, 2] - G[0, 2], A[1, 2] - G[1, 2])))
                    acc_gt = G @ acc_gt
    steps.append(rec)

summary = {"dataset": os.path.basename(os.path.normpath(a.dataset)), "profile_id": load_profile()["profile_id"],
           "label": "uncalibrated, nominal profile" + (", SYNTHETIC (ground truth)" if Ms is not None else ", NO ground truth"),
           "steps": n, "flags": flags, "path_px_integrated": round(path_px, 1),
           "end_position_px_estimated": [round(float((acc @ centre)[0] - centre[0]), 2), round(float((acc @ centre)[1] - centre[1]), 2)]}
if Ms is not None and rot_err:
    drift = float(np.hypot(*((acc @ centre)[:2] - (acc_gt @ centre)[:2])))
    summary.update({"rot_err_deg_median": round(float(np.median(rot_err)), 4), "scale_err_pct_median": round(float(np.median(scl_err)), 4),
                    "trans_err_px_median": round(float(np.median(tr_err)), 4), "drift_px_end": round(drift, 3),
                    "drift_pct_of_path": round(100 * drift / path_px, 3) if path_px > 1 else None})
print(json.dumps(summary, indent=1))
if a.out:
    json.dump({"summary": summary, "steps": steps}, open(a.out, "w"), indent=1)
    print("wrote", a.out)

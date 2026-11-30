"""
Phase 4 evaluation (uncalibrated, nominal profile, SYNTHETIC data with ground truth only).

Builds datasets from one recorded page frame, runs the tracker and a per-step similarity
estimate (rotation, scale, translation), and measures:
  * relative-motion error per step, and drift after the sequence (vs ground truth)
  * tracking-failure detection: steps where the estimate is wrong must not carry flag GOOD
  * replay determinism (same dataset, two runs, identical digests)
Datasets: ~/vnav/logs/datasets/p4_*/  (frames_960x540_gray_u8.raw, gt.json, meta.json)
Results:  ~/vnav/logs/phase4_results.json
Usage:    python3 -I scripts/phase4_eval.py [build] [run]
"""
import hashlib, json, math, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
sys.path.insert(0, os.path.expanduser("~/vnav/scripts"))
import numpy as np, cv2
import vnav_tracker as vt
from vnav_profile import synthetic_6mm_profile
import synth_tests as st

ROOT = os.path.expanduser("~/vnav")
DS = os.path.join(ROOT, "logs", "datasets")
OUT = os.path.join(ROOT, "logs", "phase4_results.json")
W, H = st.W, st.H
STEPS = 40
PROF = synthetic_6mm_profile()
LABEL = "uncalibrated, nominal profile, SYNTHETIC (ground truth)"

SPECS = {
    "p4_translate_3px": dict(rot_deg=0.0, scale=1.0, vx=3, vy=0),
    "p4_rotate_2deg": dict(rot_deg=2.0, scale=1.0, vx=0, vy=0),
    "p4_scale_1pct": dict(rot_deg=0.0, scale=1.01, vx=0, vy=0),
    "p4_combined": dict(rot_deg=1.0, scale=1.01, vx=2, vy=1),
}


def write_dataset(name, frames, Ms, extra=None):
    d = os.path.join(DS, name); os.makedirs(d, exist_ok=True)
    np.stack(frames).tofile(os.path.join(d, "frames_960x540_gray_u8.raw"))
    json.dump({"steps": len(frames), "matrices_base_to_frame": [M.tolist() for M in Ms] if Ms else None,
               "extra": extra or {}, "label": LABEL}, open(os.path.join(d, "gt.json"), "w"))
    json.dump({"name": name, "width": W, "height": H, "frames": len(frames), "profile_id": PROF["profile_id"]},
              open(os.path.join(d, "meta.json"), "w"), indent=1)


def build():
    base = st.base_page()
    for name, m in SPECS.items():
        frames, Ms = st.make_sequence(base, STEPS, **m)
        write_dataset(name, frames, Ms, extra=m)
    frames, Ms = st.make_sequence(base, STEPS, **SPECS["p4_combined"])
    occ = []
    for s, f in enumerate(frames):
        g = f.copy()
        if 15 <= s < 25:                      # occluder fixed in the image, not on the page
            g[150:400, 300:600] = 0
        occ.append(g)
    write_dataset("p4_occlusion_15_25", occ, Ms, extra={"fault": "black rectangle fixed in the image, steps 15-24"})
    blur = []
    for s, f in enumerate(frames):
        sig = (s - 20) * 0.5 if s >= 20 else 0
        blur.append(cv2.GaussianBlur(f, (0, 0), sig) if sig > 0 else f)
    write_dataset("p4_blur_onset_step20", blur, Ms, extra={"fault": "defocus ramp from step 20, sigma +0.5 px per step"})
    jump = [np.clip(f.astype(np.float32) * (1.6 if s >= 20 else 1.0), 0, 255).astype(np.uint8) for s, f in enumerate(frames)]
    write_dataset("p4_exposure_jump_step20", jump, Ms, extra={"fault": "brightness x1.6 from step 20, no geometric fault"})
    print("datasets written:", ", ".join(sorted(x for x in os.listdir(DS) if x.startswith("p4_"))))


def load(name):
    d = os.path.join(DS, name)
    meta = json.load(open(os.path.join(d, "meta.json")))
    gt = json.load(open(os.path.join(d, "gt.json")))
    n = meta["frames"]
    frames = np.memmap(os.path.join(d, "frames_960x540_gray_u8.raw"), dtype=np.uint8, mode="r", shape=(n, H, W))
    Ms = [np.array(M) for M in gt["matrices_base_to_frame"]] if gt.get("matrices_base_to_frame") else None
    return frames, Ms, gt


def track_errors(trk, s, Ms):
    """Per-track error (px) against ground truth at step s, for tracks with history."""
    errs = []
    for t in trk.tracks:
        L = len(t)
        if L < 3:
            continue
        s0 = s - (L - 1)
        origin = np.linalg.inv(st.to3(Ms[s0])) @ np.array([t[0][0], t[0][1], 1.0])
        gt = st.to3(Ms[s]) @ origin
        errs.append(math.hypot(t[-1][0] - gt[0], t[-1][1] - gt[1]))
    return errs


def run_one(frames, Ms=None):
    trk = vt.FeatureTracker(max_corners=300)
    rows = []; digests = []
    for s in range(len(frames)):
        r = trk.update(np.asarray(frames[s]))
        digests.append(vt.result_digest(s, r, trk.tracks))
        te = track_errors(trk, s, Ms) if Ms is not None else []
        bad_share = float(np.mean(np.array(te) > 2.0)) if te else None
        med = float(np.median(te)) if te else None
        est = None
        if s >= 1:
            pairs = [(t[-2], t[-1]) for t in trk.tracks if len(t) >= 2]
            if len(pairs) >= 8:
                src = np.float32([p for p, _ in pairs]); dst = np.float32([q for _, q in pairs])
                A, _ = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0)
                est = A
        rows.append({"s": s, "flag": r["flag"], "persistent": r.get("persistent"), "tracked": r["tracked"], "est": est,
                     "track_err_median": med, "track_bad_share": bad_share})
    return rows, hashlib.sha256("".join(digests).encode()).hexdigest()


def evaluate(rows, Ms):
    rot_err, scl_err, tr_err, fail_steps, unflagged = [], [], [], [], []
    acc_est = np.eye(3); acc_gt = np.eye(3); path = 0.0
    centre = np.array([W / 2, H / 2, 1.0])
    for r in rows:
        s = r["s"]
        if s == 0 or r["est"] is None or Ms is None:
            continue
        G = st.to3(Ms[s]) @ np.linalg.inv(st.to3(Ms[s - 1]))
        A = r["est"]; A3 = st.to3(A)
        ea = math.degrees(math.atan2(A[1, 0], A[0, 0])); ga = math.degrees(math.atan2(G[1, 0], G[0, 0]))
        es = math.hypot(A[0, 0], A[1, 0]); gs = math.hypot(G[0, 0], G[1, 0])
        re = abs(ea - ga); se = 100 * abs(es - gs) / gs; te = float(np.hypot(A[0, 2] - G[0, 2], A[1, 2] - G[1, 2]))
        rot_err.append(re); scl_err.append(se); tr_err.append(te)
        acc_est = A3 @ acc_est; acc_gt = G @ acc_gt
        path += float(np.hypot(G[0, 2], G[1, 2]))
        if te > 0.5 or se > 0.5 or re > 0.5:       # this step's estimate is wrong
            fail_steps.append(s)
            if r["flag"] == "GOOD":
                unflagged.append(s)
    drift = float(np.hypot(*((acc_est @ centre)[:2] - (acc_gt @ centre)[:2])))
    return {"steps_estimated": len(rot_err),
            "rot_err_deg_median": round(float(np.median(rot_err)), 4) if rot_err else None,
            "scale_err_pct_median": round(float(np.median(scl_err)), 4) if scl_err else None,
            "trans_err_px_median": round(float(np.median(tr_err)), 4) if tr_err else None,
            "drift_px_end": round(drift, 3), "path_px": round(path, 1),
            "drift_pct_of_path": round(100 * drift / path, 3) if path > 1 else None,
            "failing_steps": len(fail_steps), "failing_steps_flagged_GOOD": len(unflagged),
            "failing_step_list": fail_steps,
            "flag_share": {k: round(sum(1 for r in rows if r["flag"] == k) / len(rows), 3) for k in ("GOOD", "LOW_TEXTURE", "LOST")}}


def run():
    results = {"label": LABEL, "profile_id": PROF["profile_id"], "datasets": {}}
    for name in sorted(x for x in os.listdir(DS) if x.startswith("p4_")):
        frames, Ms, gt = load(name)
        rows, dig1 = run_one(frames, Ms)
        _, dig2 = run_one(frames, Ms)
        out = evaluate(rows, Ms)
        # track-level failure: median track error > 1 px, or > 20% of tracks off by > 2 px
        tf = [r["s"] for r in rows if r["track_err_median"] is not None and (r["track_err_median"] > 1.0 or r["track_bad_share"] > 0.2)]
        tf_unflagged = [r["s"] for r in rows if r["s"] in tf and r["flag"] == "GOOD"]
        out["track_failing_steps"] = len(tf); out["track_failing_steps_flagged_GOOD"] = len(tf_unflagged)
        out["track_failing_step_list"] = tf
        out["track_err_median_px_all_steps"] = round(float(np.median([r["track_err_median"] for r in rows if r["track_err_median"] is not None])), 3) if any(r["track_err_median"] is not None for r in rows) else None
        out["replay_identical"] = dig1 == dig2
        out["fault"] = gt.get("extra", {}).get("fault")
        results["datasets"][name] = out
        print(f"{name:26s} rot {out['rot_err_deg_median']} scale% {out['scale_err_pct_median']} trans {out['trans_err_px_median']} "
              f"drift {out['drift_px_end']}px ({out['drift_pct_of_path']}%) failing {out['failing_steps']} "
              f"unflagged GOOD {out['failing_steps_flagged_GOOD']} | TRACK failing {out['track_failing_steps']} (unflagged GOOD {out['track_failing_steps_flagged_GOOD']}) "
              f"track err med {out['track_err_median_px_all_steps']} | replay_identical {out['replay_identical']} flags {out['flag_share']}")
    json.dump(results, open(OUT, "w"), indent=2)
    print("wrote", OUT)


if __name__ == "__main__":
    args = sys.argv[1:] or ["build", "run"]
    if "build" in args: build()
    if "run" in args: run()

"""
Synthetic and recorded-data tests for the tracker (uncalibrated, nominal profile).
Everything here is labelled SYNTHETIC or STATIC: it is not real-motion evidence.

Parts:
  A  texture honesty: uniform, noise, blurred and low-contrast images (static)
  B  tracking accuracy under known motion (translation, rotation, scale), ground truth
  C  relative motion (similarity per step) and drift vs ground truth
  D  scale ambiguity demonstration
Datasets (frames + ground truth) are written to ~/vnav/logs/datasets/<name>/.
Results go to ~/vnav/logs/synth_results.json.

Usage: python3 -I scripts/synth_tests.py [A B C D]
"""
import json, math, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np, cv2
import vnav_tracker as vt
from vnav_profile import synthetic_6mm_profile

ROOT = os.path.expanduser("~/vnav")
W, H = 960, 540
PROF = synthetic_6mm_profile()
PIX_MM = PROF["config"]["pixel_pitch_mm_effective"]
F_MM = PROF["lens"]["focal_mm_nominal"]
OUT = os.path.join(ROOT, "logs", "synth_results.json")
results = {"profile_id": PROF["profile_id"], "approval": PROF["approval_level"],
            "label": "uncalibrated, nominal profile, SYNTHETIC or STATIC (not real motion)"}


def base_page():
    """Recorded page frame (real camera, 20 Nov), downscaled to tracking resolution."""
    clip = sorted(d for d in os.listdir(os.path.join(ROOT, "logs")) if d.endswith("_clip"))
    clip = os.path.join(ROOT, "logs", clip[0])            # earliest clip: 142754, page in view
    meta = json.load(open(os.path.join(clip, "meta.json")))
    n, h, w = meta["frames"], meta["height"], meta["width"]
    fr = np.memmap(os.path.join(clip, "frames_gray_u8.raw"), dtype=np.uint8, mode="r", shape=(n, h, w))
    return cv2.resize(np.asarray(fr[100]), (W, H), interpolation=cv2.INTER_AREA)


def run_tracker(frames, tracks_info=False):
    trk = vt.FeatureTracker(max_corners=300)
    flags, counts, timing = [], [], []
    for g in frames:
        r = trk.update(g)
        flags.append(r["flag"]); counts.append(r["tracked"]); timing.append(r["timing"]["total_ms"])
    shares = {f: flags.count(f) / len(flags) for f in ("GOOD", "LOW_TEXTURE", "LOST")}
    return {"tracked_median": float(np.median(counts)), "tracked_min": int(min(counts)),
            "flag_share": {k: round(v, 3) for k, v in shares.items()},
            "proc_p99_ms": round(float(np.percentile(timing, 99)), 2)}, trk


# ---------------------------------------------------------------- A: texture honesty
def part_A():
    base = base_page().astype(np.float32)
    mean = base.mean()
    rng = np.random.default_rng(1)
    rows = {}
    def cases():
        yield "uniform 128", np.full((H, W), 128, np.uint8), 20
        for sd in (1, 2, 4, 8, 16):
            yield f"noise sd{sd} (new each frame)", None, ("temporal", sd)
            yield f"noise sd{sd} (static pattern)", None, ("static", sd)
        for sig in (2, 4, 8, 16):
            b = cv2.GaussianBlur(base, (0, 0), sig)
            yield f"page blurred sigma {sig}px (simulated defocus)", np.clip(b, 0, 255).astype(np.uint8), 20
        for c in (1.0, 0.5, 0.25, 0.1):
            img = np.clip(mean + c * (base - mean), 0, 255).astype(np.uint8)
            yield f"page contrast x{c} (static)", img, 20
        blank = np.clip(mean + 0.1 * (base - mean), 0, 255).astype(np.float32)
        yield "blank-wall simulation: contrast x0.1 + noise sd2 (new each frame)", None, ("blanknoise", 2)
    for name, img, extra in cases():
        frames = []
        if img is not None:
            frames = [img] * extra
        elif extra[0] == "temporal":
            frames = [np.clip(128 + rng.normal(0, extra[1], (H, W)), 0, 255).astype(np.uint8) for _ in range(30)]
        elif extra[0] == "static":
            pat = 128 + rng.normal(0, extra[1], (H, W))
            frames = [np.clip(pat, 0, 255).astype(np.uint8)] * 30
        elif extra[0] == "blanknoise":
            low = mean + 0.1 * (base - mean)
            frames = [np.clip(low + rng.normal(0, 2, (H, W)), 0, 255).astype(np.uint8) for _ in range(30)]
        res, _ = run_tracker(frames)
        rows[name] = res
        print(f"{name:72s} tracked med {res['tracked_median']:6.0f}  flags {res['flag_share']}")
    results["A_texture"] = rows


# ---------------------------------------------------------------- motion model
def motion_matrix(s, rot_deg, scale, vx, vy, centre):
    """Forward map base -> frame at tracker step s (2x3)."""
    th = math.radians(rot_deg) * s
    sc = scale ** s
    c, sn = math.cos(th) * sc, math.sin(th) * sc
    cx, cy = centre
    R = np.array([[c, -sn], [sn, c]], np.float64)
    t = np.array([cx, cy]) - R @ np.array([cx, cy]) + np.array([vx * s, vy * s])
    return np.hstack([R, t[:, None]])


def make_sequence(base, steps, rot_deg, scale, vx, vy):
    centre = (W / 2, H / 2)
    Ms = [motion_matrix(s, rot_deg, scale, vx, vy, centre) for s in range(steps)]
    frames = [cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) for M in Ms]
    return frames, Ms


def to3(M):
    return np.vstack([M, [0, 0, 1]])


# ---------------------------------------------------------------- B: tracking accuracy
def part_B():
    base = base_page()
    motions = {
        "translate 1 px/step": dict(rot_deg=0, scale=1.0, vx=1, vy=0),
        "translate 3 px/step": dict(rot_deg=0, scale=1.0, vx=3, vy=0),
        "translate 6 px/step": dict(rot_deg=0, scale=1.0, vx=6, vy=0),
        "rotate 0.5 deg/step": dict(rot_deg=0.5, scale=1.0, vx=0, vy=0),
        "rotate 2 deg/step": dict(rot_deg=2.0, scale=1.0, vx=0, vy=0),
        "scale +1%/step": dict(rot_deg=0, scale=1.01, vx=0, vy=0),
        "scale -1%/step": dict(rot_deg=0, scale=0.99, vx=0, vy=0),
        "combined: rot 1 deg, scale +1%, shift 2 px": dict(rot_deg=1.0, scale=1.01, vx=2, vy=1),
    }
    rows = {}
    for name, m in motions.items():
        frames, Ms = make_sequence(base, 60, **m)
        trk = vt.FeatureTracker(max_corners=300)
        errs_all = []; bad_steps = []; flags = []; survive = []
        for s, g in enumerate(frames):
            r = trk.update(g); flags.append(r["flag"])
            step_err = []
            for t in trk.tracks:
                L = len(t)
                if L < 3: continue                       # need some history
                s0 = s - (L - 1)
                origin = np.linalg.inv(to3(Ms[s0])) @ np.array([t[0][0], t[0][1], 1.0])
                gt = to3(Ms[s]) @ origin
                e = float(np.hypot(t[-1][0] - gt[0], t[-1][1] - gt[1]))
                step_err.append(e)
            if step_err:
                errs_all.extend(step_err)
                med = float(np.median(step_err)); bad = float(np.mean(np.array(step_err) > 2.0))
                bad_steps.append((s, med, bad, r["flag"]))
            survive.append(r["tracked"])
        e = np.array(errs_all) if errs_all else np.array([np.nan])
        # failure = a step with median error > 2 px or more than 20% bad tracks
        fails = [(s, f) for (s, med, bad, f) in bad_steps if med > 2.0 or bad > 0.2]
        unflagged = [s for s, f in fails if f == "GOOD"]
        rows[name] = {
            "err_px_median": round(float(np.nanmedian(e)), 3),
            "err_px_p90": round(float(np.nanpercentile(e, 90)), 3),
            "share_err_over_2px": round(float(np.nanmean(e > 2.0)), 3),
            "tracked_median": float(np.median(survive)),
            "steps_failing": len(fails), "failures_flagged_GOOD": len(unflagged),
            "flag_share": {k: round(flags.count(k) / len(flags), 3) for k in ("GOOD", "LOW_TEXTURE", "LOST")},
        }
        print(f"B {name:42s} err med {rows[name]['err_px_median']:6.3f} p90 {rows[name]['err_px_p90']:6.3f}  "
              f"tracks {rows[name]['tracked_median']:5.0f}  failing steps {len(fails):2d} (flagged GOOD: {len(unflagged)})")
    results["B_tracking_accuracy_synthetic"] = rows


# ---------------------------------------------------------------- C: relative motion and drift
def part_C():
    base = base_page()
    motions = {
        "translate 3 px/step": dict(rot_deg=0, scale=1.0, vx=3, vy=0),
        "rotate 2 deg/step": dict(rot_deg=2.0, scale=1.0, vx=0, vy=0),
        "scale +1%/step": dict(rot_deg=0, scale=1.01, vx=0, vy=0),
        "combined: rot 1 deg, scale +1%, shift 2 px": dict(rot_deg=1.0, scale=1.01, vx=2, vy=1),
        "static (no motion)": dict(rot_deg=0, scale=1.0, vx=0, vy=0),
    }
    rows = {}
    centre = np.array([W / 2, H / 2, 1.0])
    for name, m in motions.items():
        frames, Ms = make_sequence(base, 60, **m)
        trk = vt.FeatureTracker(max_corners=300)
        prev_tracks = None
        est_rel = []; gt_rel = []; rot_err = []; scale_err = []; tr_err = []
        acc_est = np.eye(3); acc_gt = np.eye(3); path = 0.0
        for s, g in enumerate(frames):
            trk.update(g)
            cur = [(t[-2], t[-1]) for t in trk.tracks if len(t) >= 2]
            if s >= 1 and len(cur) >= 8:
                src = np.float32([p for p, _ in cur]); dst = np.float32([q for _, q in cur])
                A, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0)
                if A is not None:
                    A3 = to3(A)
                    G = to3(Ms[s]) @ np.linalg.inv(to3(Ms[s - 1]))     # ground-truth relative step
                    ea = math.degrees(math.atan2(A[1, 0], A[0, 0])); ga = math.degrees(math.atan2(G[1, 0], G[0, 0]))
                    es = math.hypot(A[0, 0], A[1, 0]); gs = math.hypot(G[0, 0], G[1, 0])
                    rot_err.append(abs(ea - ga)); scale_err.append(100 * abs(es - gs) / gs)
                    tr_err.append(float(np.hypot(A[0, 2] - G[0, 2], A[1, 2] - G[1, 2])))
                    acc_est = A3 @ acc_est; acc_gt = G @ acc_gt
                    path += float(np.hypot(G[0, 2], G[1, 2]))
        pos_est = (acc_est @ centre)[:2]; pos_gt = (acc_gt @ centre)[:2]
        drift = float(np.hypot(*(pos_est - pos_gt)))
        rows[name] = {
            "steps_estimated": len(rot_err),
            "rot_err_deg_median": round(float(np.median(rot_err)), 3) if rot_err else None,
            "scale_err_pct_median": round(float(np.median(scale_err)), 3) if scale_err else None,
            "trans_err_px_median": round(float(np.median(tr_err)), 3) if tr_err else None,
            "drift_px_after_60_steps": round(drift, 2),
            "path_px_gt": round(path, 1),
            "drift_pct_of_path": round(100 * drift / path, 2) if path > 1 else None,
        }
        print(f"C {name:42s} rot err {rows[name]['rot_err_deg_median']} deg, scale err {rows[name]['scale_err_pct_median']} %, "
              f"trans err {rows[name]['trans_err_px_median']} px, drift {rows[name]['drift_px_after_60_steps']} px "
              f"({rows[name]['drift_pct_of_path']} % of path)")
        if name.startswith("combined"):
            # save a dataset for replay: frames + ground truth
            d = os.path.join(ROOT, "logs", "datasets", "synth_combined_rot1_scale1_shift2")
            os.makedirs(d, exist_ok=True)
            np.stack(frames).tofile(os.path.join(d, "frames_960x540_gray_u8.raw"))
            json.dump({"motion": m, "steps": len(frames), "frame_ms": 33.33, "matrices_base_to_frame": [M.tolist() for M in Ms]},
                      open(os.path.join(d, "ground_truth.json"), "w"))
    results["C_relative_motion_and_drift_synthetic"] = rows


# ---------------------------------------------------------------- D: scale ambiguity
def part_D():
    px_per_step = 3.0    # translation measured in image pixels per step (tracking resolution, half)
    fps_steps = 30.0     # tracker steps per second (30 Hz)
    full_px = px_per_step * 2   # tracking is at half resolution: 1 half-res px = 2 full-res px
    rows = {}
    for h in (50, 100, 200):
        gsd_full = h * PIX_MM / F_MM        # m per full-resolution pixel
        gsd_half = 2 * gsd_full              # m per tracking-resolution pixel
        speed = px_per_step * gsd_half * fps_steps
        rows[f"AGL {h} m"] = {"gsd_m_per_halfres_px": round(gsd_half, 4), "speed_m_s_for_3px_per_step": round(speed, 2)}
    zoom = 1.01
    rows["zoom 1% per step"] = {"explained_by": "altitude change of -1%/step OR lens zoom; monocular image cannot tell which",
                                "altitude_change_per_s_if_altitude_only": f"{100*(1-1/zoom)*fps_steps:.1f} % per s"}
    print("D scale (same image shift at different altitude):", json.dumps(rows, indent=1))
    results["D_scale_ambiguity"] = rows


if __name__ == "__main__":
    parts = sys.argv[1:] or ["A", "B", "C", "D"]
    if "A" in parts: part_A()
    if "B" in parts: part_B()
    if "C" in parts: part_C()
    if "D" in parts: part_D()
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old.update({k: v for k, v in results.items() if k in ("A_texture", "B_tracking_accuracy_synthetic", "C_relative_motion_and_drift_synthetic", "D_scale_ambiguity")})
    old["profile_id"] = PROF["profile_id"]; old["label"] = results["label"]
    json.dump(old, open(OUT, "w"), indent=2)
    print("wrote", OUT)

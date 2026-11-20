"""
Module D evaluation on SYNTHETIC world and renders (labelled). Correct-place vs wrong-place pairs.
Requirement (Master Guide D): zero false accepts on the wrong-place test; correct-fix acceptance and error reported.
Usage: python3 -I scripts/vps_eval.py [--n 40]
"""
import argparse, json, math, os, sys, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np, cv2
import vnav_world as vw, vnav_vps as vp
from vnav_profile import load_profile

ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=40); a = ap.parse_args()
base = load_profile()
PROF = dict(base, lens=dict(base["lens"], focal_mm_nominal=6.0),
            intrinsics=dict(base.get("intrinsics", {}), fx_px=6.0 / base["config"]["pixel_pitch_mm_effective"]))
fpx = PROF["intrinsics"]["fx_px"]
K = np.array([[fpx, 0, 959.5], [0, fpx, 539.5], [0, 0, 1]])
W_IMG, H_IMG = 1920, 1080
R = 0.5; E0 = -750.0; N_TOP = 600.0
WORLD_PX = (3000, 2400)
world, _ = vw.make_world(size_px=WORLD_PX, r_m_per_px=R, seed=4)     # SYNTHETIC
rng = np.random.default_rng(7)
h_min, h_max, _ = vp.vps_band(PROF, R)
print(f"VPS band for this profile: {h_min:.0f} m to {h_max:.0f} m AGL (map {R} m/px)")

def rand_place(margin_m=150.0):
    E = rng.uniform(E0 + margin_m, E0 + WORLD_PX[0] * R - margin_m)
    N = rng.uniform(N_TOP - WORLD_PX[1] * R + margin_m, N_TOP - margin_m)
    return E, N

def render_at(E, N, agl, seed):
    img = vw.render_view(world, E0, N_TOP, R, K, (W_IMG, H_IMG), (E, N, agl), noise_sd=3.0, seed=seed,
                         gain=float(rng.uniform(0.9, 1.1)), brightness=float(rng.uniform(-10, 10)))
    return img

correct = []; wrong = []
t0 = time.time()
sm = vp.SiftMatcher()
for i in range(a.n):
    E, N = rand_place()
    agl = float(rng.uniform(h_min * 1.05, min(h_max, 300.0)))
    img = render_at(E, N, agl, seed=1000 + i)
    prior = (E + rng.normal(0, 15), N + rng.normal(0, 15))           # prior error 15 m (1 sigma)
    fx = vp.localize(img, i, agl, PROF, R, world, E0, N_TOP, prior, 15.0, matcher=sm)
    print(f"pair {i} correct: {fx.reason} inliers {fx.inliers}", flush=True)
    err = math.hypot(fx.E - E, fx.N - N) if fx.accepted else None
    correct.append({"reason": fx.reason, "inliers": fx.inliers, "err_m": err, "agl": agl})
    # wrong place: same frame, prior and window 300-600 m away (content different)
    Ew, Nw = rand_place()
    tries = 0
    while math.hypot(Ew - E, Nw - N) < 300 and tries < 1000:    # bounded: never loop forever
        Ew, Nw = rand_place(); tries += 1
    if tries >= 1000:
        continue
    fw = vp.localize(img, i, agl, PROF, R, world, E0, N_TOP, (Ew, Nw), 15.0, matcher=sm)
    wrong.append({"reason": fw.reason, "accepted": fw.accepted, "inliers": fw.inliers, "E": fw.E, "N": fw.N, "true_E": E, "true_N": N})

acc = [c for c in correct if c["reason"] == "accepted"]
errs = [c["err_m"] for c in acc]
false_acc = [w for w in wrong if w["accepted"]]
out = {"label": "SYNTHETIC world and renders, nominal-like camera profile (6 mm class), interim SIFT matcher",
       "n_pairs": a.n, "band_m_agl": [round(h_min, 1), round(h_max, 1)],
       "correct_accepted": len(acc), "correct_accept_share": round(len(acc) / a.n, 3),
       "correct_error_m_median": round(float(np.median(errs)), 2) if errs else None,
       "correct_error_m_p95": round(float(np.percentile(errs, 95)), 2) if errs else None,
       "correct_reasons": {r: sum(1 for c in correct if c["reason"] == r) for r in set(c["reason"] for c in correct)},
       "wrong_place_accepted": len(false_acc), "wrong_place_reasons": {r: sum(1 for w in wrong if w["reason"] == r) for r in set(w["reason"] for w in wrong)},
       "seconds": round(time.time() - t0, 1)}
print(json.dumps(out, indent=1))
os.makedirs(os.path.expanduser("~/vnav/logs"), exist_ok=True)
with open(os.path.expanduser("~/vnav/logs/vps_eval.json"), "w") as fh:
    json.dump(out, fh, indent=1)

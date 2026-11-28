#!/usr/bin/env python3
"""Real satellite imagery, two dates, simulated viewpoint (A3 real-imagery test).

Label: "real satellite imagery, two dates, simulated viewpoint".
Data: Copernicus Sentinel-2 L2A, tile 43RGM, Greater Noida AOI (fetched by tools/matchers/real/fetch_sentinel2.py from the
public Earth Search STAC; outside git). Query date: 2025-12-24 (S2C_43RGM_20251224_0_L2A, cloud 0.06 %).
Map date: 2026-05-15 (S2A_43RGM_20260515_1_L2A, cloud 0.03 %).

Per trial: the query is a nadir footprint of the DECEMBER scene at 10 m/px, at the camera footprint of the 2.8 mm profile
(640 x 400 px, f = 933.3 px) at AGL 3000 m or 6000 m, with the 1.5 deg boresight shift and lighting gain 0.9 / offset 5.
The map is the MAY scene, a window centred on a prior 60 m (1 sigma) from the truth, clipped to the AOI edge.
Truth = view centre (boresight-shifted). Wrong-place negatives: a MAY window whose extent does not overlap the query footprint.
Metrics per band and backend: accept rate (inliers >= 25), error median/p95/max, wrong fixes (accepted, error > 5 m),
false accepts on negatives, time per match (VPS CPU, ONNX Runtime; SIFT on OpenCV). Not a Jetson number.
"""
import argparse, json, math, os, sys, time
import cv2
import numpy as np

ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools", "matchers"))
from services.vps.backends import SiftBackend  # noqa: E402
from services.vps.onnx_aliked import AlikedLightGlueOnnx  # noqa: E402
from services.vps.onnx_xfeat import XfeatLighterGlueOnnx  # noqa: E402
import compare_matchers as cm  # noqa: E402

D = "/srv/victim/data/sentinel2"
Q_SCENE = "S2C_43RGM_20251224_0_L2A"
M_SCENE = "S2A_43RGM_20260515_1_L2A"
PIX_M = 10.0
F_PX = cm.F_PX
CAM = cm.CAM  # (400, 640)
BORE_DEG = cm.BORESIGHT


def load(scene):
    g = json.load(open(os.path.join(D, f"{scene}_grid.json")))
    arr = np.load(os.path.join(D, f"{scene}_gray.npy"))
    return g, arr


def footprint_px(agl):
    s = agl / F_PX / PIX_M                       # camera px -> AOI px
    return CAM[1] * s, CAM[0] * s                # width, height in AOI px


def crop_clipped(arr, col_c, row_c, half):
    rows, cols = arr.shape
    h = int(round(half))
    x0 = int(np.clip(round(col_c) - h, 0, cols - 2 * h))
    y0 = int(np.clip(round(row_c) - h, 0, rows - 2 * h))
    return arr[y0:y0 + 2 * h, x0:x0 + 2 * h], x0, y0


def score(backend, q, win, x0, y0, prior_col, prior_row, truth_col, truth_row):
    t0 = time.perf_counter()
    out = backend.match(q, win)
    ms = (time.perf_counter() - t0) * 1000.0
    row = {"ms": ms, "returned": out is not None, "accepted": False, "error_m": None}
    if out is not None:
        # getRectSubPix puts the query centre at index (w-1)/2 (not w/2): using w/2 gave a 0.5 px (5 m) bias in the control
        p = out.H @ np.array([(q.shape[1] - 1) / 2.0, (q.shape[0] - 1) / 2.0, 1.0])
        pu, pv = p[0] / p[2], p[1] / p[2]
        fc, fr = x0 + pu, y0 + pv
        row["inliers"] = out.inliers
        row["accepted"] = out.inliers >= cm.MIN_INLIERS
        row["error_m"] = math.hypot(fc - truth_col, fr - truth_row) * PIX_M
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--model-dir", default="/srv/victim/models/vnav-matchers")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "evidence", "algo_b_real_imagery.json"))
    a = ap.parse_args()

    gq, Q = load(Q_SCENE)
    gm, M = load(M_SCENE)
    assert gq["x_min"] == gm["x_min"] and gq["y_max"] == gm["y_max"] and Q.shape == M.shape, "scenes not co-registered"
    rng = np.random.default_rng(a.seed)
    shift_m = lambda agl: agl * math.tan(math.radians(BORE_DEG))
    backends = {"sift": SiftBackend(), "onnx_aliked_lightglue": AlikedLightGlueOnnx(a.model_dir),
                "onnx_xfeat_lighterglue": XfeatLighterGlueOnnx(a.model_dir)}
    res = {"label": "real satellite imagery, two dates, simulated viewpoint",
           "query_scene": {k: gq[k] for k in ["scene", "datetime", "cloud_cover"]},
           "map_scene": {k: gm[k] for k in ["scene", "datetime", "cloud_cover"]},
           "code_commit": cm.commit(), "seed": a.seed, "n_per_band": a.n, "prior_sigma_m": 60.0,
           "timing_label": "VPS CPU, ONNX Runtime (not the Jetson)", "bands": {}}
    for agl in [3000.0, 6000.0]:
        fw, fh = footprint_px(agl)
        sh = shift_m(agl) / PIX_M
        half = fw / 2.0 + 3 * 6.0 + 10.0                       # window half-size in px (3 sigma prior + margin)
        ok_c = (fw / 2 + 2, Q.shape[1] - fw / 2 - 2)
        ok_r = (fh / 2 + 2, Q.shape[0] - fh / 2 - 2)
        pos, neg = [], []
        for _ in range(a.n):
            tc = rng.uniform(*ok_c)
            tr = rng.uniform(*ok_r)
            view_c = tc + sh                                    # boresight: view centre shifted east
            pos.append((view_c, tr))
        for k in range(a.n):
            # wrong-place: a MAY window whose extent does not overlap the true footprint
            for _ in range(500):
                nc = rng.uniform(half, Q.shape[1] - half)
                nr = rng.uniform(half, Q.shape[0] - half)
                t_c, t_r = pos[k]
                if abs(nc - t_c) > half + fw / 2 or abs(nr - t_r) > half + fh / 2:
                    neg.append(((t_c, t_r), (nc, nr)))
                    break
        band = {"agl_m": agl, "footprint_px": [round(fw, 1), round(fh, 1)], "window_half_px": round(half, 1),
                "wrong_place_pairs_found": len(neg), "backends": {}}
        cases = []
        for (view_c, view_r) in pos:
            q = cv2.getRectSubPix(Q.astype(np.float32), (int(round(fw)), int(round(fh))), (view_c, view_r))
            q = np.clip(q * 0.9 + 5.0, 0, 255).astype(np.uint8)
            pc = view_c + rng.normal(0, 6.0)
            pr = view_r + rng.normal(0, 6.0)
            win, x0, y0 = crop_clipped(M, pc, pr, half)
            cases.append((q, win, x0, y0, pc, pr, view_c, view_r))
        negs = []
        for (t_c, t_r), (nc, nr) in neg:
            q = cv2.getRectSubPix(Q.astype(np.float32), (int(round(fw)), int(round(fh))), (t_c, t_r))
            q = np.clip(q * 0.9 + 5.0, 0, 255).astype(np.uint8)
            win, x0, y0 = crop_clipped(M, nc, nr, half)
            negs.append((q, win, x0, y0, nc, nr, t_c, t_r))
        for name, be in backends.items():
            be.match(cases[0][0], cases[0][1])                  # warm-up
            rows = [score(be, c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]) for c in cases]
            nrows = [score(be, c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]) for c in negs]
            acc = [r for r in rows if r["accepted"]]
            errs = [r["error_m"] for r in acc]
            band["backends"][name] = {
                "pairs": len(rows), "accepted": len(acc), "accept_rate": len(acc) / len(rows),
                "error_median_m": float(np.median(errs)) if errs else None,
                "error_p95_m": float(np.percentile(errs, 95)) if errs else None,
                "error_max_m": float(max(errs)) if errs else None,
                "wrong_fixes_gt_5m": sum(1 for e in errs if e > cm.WRONG_M),
                "wrong_fixes_gt_20m_two_map_px": sum(1 for e in errs if e > 2 * PIX_M),
                "wrong_place_pairs": len(nrows), "false_accepts": sum(1 for r in nrows if r["accepted"]),
                "median_ms": float(np.median([r["ms"] for r in rows])),
                "p95_ms": float(np.percentile([r["ms"] for r in rows], 95)),
            }
            print(f"AGL {agl:.0f} {name:22s} {json.dumps(band['backends'][name])}", flush=True)
        res["bands"][f"agl_{int(agl)}m"] = band
    # control: query and map from the SAME scene (December). Any error here is geometry/convention, not season.
    res["control_same_scene"] = {}
    for agl in [3000.0, 6000.0]:
        fw, fh = footprint_px(agl)
        half = fw / 2.0 + 3 * 6.0 + 10.0
        sift = SiftBackend()
        rows = []
        for _ in range(10):
            tc = rng.uniform(fw / 2 + 2, Q.shape[1] - fw / 2 - 2)
            tr = rng.uniform(fh / 2 + 2, Q.shape[0] - fh / 2 - 2)
            q = cv2.getRectSubPix(Q.astype(np.float32), (int(round(fw)), int(round(fh))), (tc, tr))
            q = np.clip(q, 0, 255).astype(np.uint8)
            win, x0, y0 = crop_clipped(Q, tc + rng.normal(0, 6), tr + rng.normal(0, 6), half)
            rows.append(score(sift, q, win, x0, y0, 0, 0, tc, tr))
        errs = [r["error_m"] for r in rows if r["accepted"]]
        res["control_same_scene"][f"agl_{int(agl)}m"] = {"accepted": len(errs), "of": len(rows),
            "error_median_m": float(np.median(errs)) if errs else None,
            "error_max_m": float(max(errs)) if errs else None}
        print("control", agl, res["control_same_scene"][f"agl_{int(agl)}m"], flush=True)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=2)
    print("wrote", a.out)


if __name__ == "__main__":
    main()

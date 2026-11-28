#!/usr/bin/env python3
"""A3 comparison: SIFT (CPU emergency fallback) vs ALIKED+LightGlue on ONNX Runtime, on the SAME honest-simulation frames.

Labels: SYNTHETIC world, HONEST SIMULATION (camera view: boresight 1.5 deg, lighting gain 0.9 offset 5, as sim/v2/live.py),
VPS machine (CPU), matcher only (no VIO, no filter), not a flight result.

Per frame: the query is the rendered view at the true position, scaled to map resolution (as services/vps/matcher.py does);
the window is the map crop around a prior (prior error sigma 10 m). Correct pairs: window from the true world, centred on the
prior (true position inside). Wrong-place pairs: window from an independent synthetic world (other seed), so the true place is
not in it and any accepted fix is a false accept.
Metrics: returned (homography found), accepted (inliers >= 25, the VPS gate), error vs the view-centre truth, wrong fixes
(accepted and error > 5 m), and wall time per match.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from services.vps.backends import SiftBackend  # noqa: E402
from services.vps.onnx_aliked import AlikedLightGlueOnnx  # noqa: E402
from sim.v2.world import World, render_view  # noqa: E402

F_PX = 933.3
MAP_R = 0.5
CAM = (400, 640)
GAIN, OFFSET, BORESIGHT = 0.9, 5.0, 1.5
MIN_INLIERS = 25
WRONG_M = 5.0


def commit() -> str:
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def score_pairs(backend, cases):
    rows = []
    for c in cases:
        q = c["query"]
        t0 = time.perf_counter()
        out = backend.match(q, c["window"])
        dt = (time.perf_counter() - t0) * 1000.0
        row = {"ms": dt, "returned": out is not None, "accepted": False, "error_m": None}
        if out is not None:
            H = out.H
            p = H @ np.array([q.shape[1] / 2.0, q.shape[0] / 2.0, 1.0])
            pu, pv = p[0] / p[2], p[1] / p[2]
            # crop pixel -> world: crop origin is such that the prior centre pixel is c["cx"], c["cy"]
            fe = c["prior_e"] + (pu - c["cx"]) * MAP_R
            fn = c["prior_n"] - (pv - c["cy"]) * MAP_R
            row["inliers"] = out.inliers
            row["accepted"] = out.inliers >= MIN_INLIERS
            row["error_m"] = math.hypot(fe - c["truth_e"], fn - c["truth_n"])
        rows.append(row)
    return rows


def summarise(rows, kind):
    n = len(rows)
    ret = [r for r in rows if r["returned"]]
    acc = [r for r in rows if r["accepted"]]
    errs = [r["error_m"] for r in acc]
    out = {"pairs": n, "returned": len(ret), "accepted": len(acc),
           "median_ms": statistics.median(r["ms"] for r in rows) if rows else None,
           "p95_ms": float(np.percentile([r["ms"] for r in rows], 95)) if rows else None}
    if kind == "correct":
        out["error_median_m"] = float(statistics.median(errs)) if errs else None
        out["error_p95_m"] = float(np.percentile(errs, 95)) if errs else None
        out["error_max_m"] = float(max(errs)) if errs else None
        out["wrong_fixes"] = sum(1 for e in errs if e > WRONG_M)
        out["accept_rate"] = len(acc) / n if n else None
    else:
        out["false_accepts"] = len(acc)
    return out


def window_contains(win, cx, cy, pe, pn, e, n, margin_m=0.0) -> bool:
    """True if ground point (e, n) lies inside the crop, which spans cx/cy pixels around the prior centre (pe, pn)."""
    left = pe - cx * MAP_R
    right = left + win.shape[1] * MAP_R
    top = pn + cy * MAP_R
    bottom = top - win.shape[0] * MAP_R
    return (left + margin_m <= e <= right - margin_m) and (bottom + margin_m <= n <= top - margin_m)


def build_cases(world: World, world_b: World, rng: np.random.Generator, agl: float, n: int, prior_sigma: float = 10.0):
    from sim.v2.world import render_view as rv  # noqa: F401
    half = min(max(3.0 * prior_sigma + 109.0, 60.0), 400.0)
    shift = agl * math.tan(math.radians(BORESIGHT))
    correct, wrong = [], []
    scale = (agl / F_PX) / MAP_R
    k = 0
    while len(correct) < n or len(wrong) < n:
        k += 1
        e_t = rng.uniform(-100 + 160, 400 - 160)
        n_t = rng.uniform(300 - 400 + 160, 300 - 160)
        view = render_view(world, e_t, n_t, agl, F_PX, size=CAM, boresight_deg=BORESIGHT,
                           lighting_gain=GAIN, lighting_offset=OFFSET)
        q = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if len(correct) < n:
            pe = e_t + rng.normal(0, prior_sigma)
            pn = n_t + rng.normal(0, prior_sigma)
            truth_e, truth_n = e_t + shift, n_t
            win, (cx, cy) = world.map_window(pe, pn, half)
            correct.append({"query": q, "window": win, "cx": cx, "cy": cy, "prior_e": pe, "prior_n": pn,
                            "truth_e": truth_e, "truth_n": truth_n})
        else:
            # wrong place: window cut from an INDEPENDENT synthetic world (other seed). The true place is not in that
            # world, so any accepted fix is a false accept by construction (no footprint-overlap subtleties).
            pe = e_t + rng.normal(0, prior_sigma)
            pn = n_t + rng.normal(0, prior_sigma)
            win, (cx, cy) = world_b.map_window(pe, pn, half)
            wrong.append({"query": q, "window": win, "cx": cx, "cy": cy, "prior_e": pe, "prior_n": pn,
                          "truth_e": e_t + shift, "truth_n": n_t})
    return correct, wrong


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="/srv/victim/models/vnav-matchers")
    ap.add_argument("--agl", type=float, nargs="+", default=[200.0, 400.0])
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "evidence", "algo_b_a3_matchers.json"))
    a = ap.parse_args()

    world = World(seed=a.seed)
    world_b = World(seed=a.seed + 1000)   # independent texture for wrong-place windows
    rng = np.random.default_rng(a.seed)
    backends = {"sift": SiftBackend(), "onnx_aliked_lightglue": AlikedLightGlueOnnx(a.model_dir)}
    result = {"code_commit": commit(), "seed": a.seed, "n_per_agl": a.n, "mode": "matcher only (no VIO)",
              "boresight_deg_in_render": BORESIGHT, "lighting": {"gain": GAIN, "offset": OFFSET},
              "wrong_fix_threshold_m": WRONG_M, "min_inliers": MIN_INLIERS,
              "labels": ["SYNTHETIC world", "HONEST SIMULATION", "VPS machine (CPU)", "not a flight result"],
              "bands": {}}
    for agl in a.agl:
        correct, wrong = build_cases(world, world_b, rng, agl, a.n)
        band = {}
        for name, be in backends.items():
            # warm-up: first call loads graphs and allocates
            be.match(correct[0]["query"], correct[0]["window"])
            rc = score_pairs(be, correct)
            rw = score_pairs(be, wrong)
            band[name] = {"correct": summarise(rc, "correct"), "wrong_place": summarise(rw, "wrong")}
            print(f"AGL {agl:.0f} m {name}: {json.dumps(band[name])}", flush=True)
        result["bands"][f"agl_{int(agl)}m"] = band
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(result, f, indent=2)
    print("wrote", a.out)


if __name__ == "__main__":
    main()

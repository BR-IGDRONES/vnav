#!/usr/bin/env python3
"""A3 part 2: hard-case conditions, SIFT vs ALIKED+LightGlue (ONNX Runtime), on the SAME frames for every backend.

Labels: SYNTHETIC world, HONEST SIMULATION, timing = "VPS CPU, ONNX Runtime" (does NOT predict the Jetson, which runs
TensorRT FP16 on the GPU), matcher only (no VIO, no filter), not a flight result.

Per condition (see tools/matchers/conditions.py): N correct pairs at AGL 300 m. Reported per condition: accuracy
(error median, p95, max over accepted fixes), acceptance rate (inliers >= 25), wrong fixes (accepted and error > 5 m),
and time per match. The clean condition also runs wrong-place pairs (window from an independent world) for false accepts.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools", "matchers"))

from services.vps.backends import SiftBackend  # noqa: E402
from services.vps.onnx_aliked import AlikedLightGlueOnnx  # noqa: E402
from services.vps.onnx_xfeat import XfeatLighterGlueOnnx  # noqa: E402
from sim.v2.world import World, render_view  # noqa: E402
import compare_matchers as cm  # noqa: E402
import conditions as cd  # noqa: E402

TIMING_LABEL = "VPS CPU, ONNX Runtime (not the Jetson: TensorRT FP16 on GPU)"


def make_frames(world, world_b, rng, agl: float, n: int, prior_sigma: float = 10.0):
    half = min(max(3.0 * prior_sigma + 109.0, 60.0), 400.0)
    shift = agl * np.tan(np.radians(cm.BORESIGHT))
    scale = (agl / cm.F_PX) / cm.MAP_R
    frames = []
    for _ in range(n):
        e_t = rng.uniform(-100 + 160, 400 - 160)
        n_t = rng.uniform(300 - 400 + 160, 300 - 160)
        kw = dict(size=cm.CAM, boresight_deg=cm.BORESIGHT, lighting_gain=cm.GAIN, lighting_offset=cm.OFFSET)
        view = render_view(world, e_t, n_t, agl, cm.F_PX, **kw)
        alt_view = render_view(world_b, e_t, n_t, agl, cm.F_PX, **kw)
        q = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        aq = cv2.resize(alt_view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        pe = e_t + rng.normal(0, prior_sigma)
        pn = n_t + rng.normal(0, prior_sigma)
        win, (cx, cy) = world.map_window(pe, pn, half)
        awin, _ = world_b.map_window(pe, pn, half)
        frames.append({"query": q, "window": win, "alt_query": aq, "alt_window": awin, "cx": cx, "cy": cy,
                       "prior_e": pe, "prior_n": pn, "truth_e": e_t + shift, "truth_n": n_t})
    return frames


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="/srv/victim/models/vnav-matchers")
    ap.add_argument("--agl", type=float, default=300.0)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "evidence", "algo_b_a3_conditions.json"))
    a = ap.parse_args()

    world = World(seed=a.seed)
    world_b = World(seed=a.seed + 1000)
    rng = np.random.default_rng(a.seed)
    frames = make_frames(world, world_b, rng, a.agl, a.n)
    backends = {"sift": SiftBackend(), "onnx_aliked_lightglue": AlikedLightGlueOnnx(a.model_dir),
                "onnx_xfeat_lighterglue": XfeatLighterGlueOnnx(a.model_dir)}
    for be in backends.values():
        be.match(frames[0]["query"], frames[0]["window"])   # warm-up

    res = {"code_commit": cm.commit(), "seed": a.seed, "agl_m": a.agl, "n_per_condition": a.n,
           "timing_label": TIMING_LABEL,
           "labels": ["SYNTHETIC world", "HONEST SIMULATION", "matcher only (no VIO)", "not a flight result"],
           "conditions": {}}
    for cond in cd.CONDITIONS:
        crng = np.random.default_rng(a.seed * 1000 + cd.CONDITIONS.index(cond))
        cases = [cd.degrade(cond, f, crng, f["alt_query"], f["alt_window"]) for f in frames]
        block = {}
        for name, be in backends.items():
            rows = cm.score_pairs(be, cases)
            block[name] = cm.summarise(rows, "correct")
            print(f"{cond:18s} {name:22s} acc={block[name]['accept_rate']:.2f} "
                  f"err_med={block[name]['error_median_m']} wrong={block[name]['wrong_fixes']} "
                  f"ms={block[name]['median_ms']:.0f}", flush=True)
        res["conditions"][cond] = block

    # wrong-place (false accept) on the clean condition only: window from the independent world
    wrong = []
    wrng = np.random.default_rng(a.seed + 99)
    for _ in range(a.n):
        e_t = wrng.uniform(-100 + 160, 400 - 160)
        n_t = wrng.uniform(300 - 400 + 160, 300 - 160)
        view = render_view(world, e_t, n_t, a.agl, cm.F_PX, size=cm.CAM, boresight_deg=cm.BORESIGHT,
                           lighting_gain=cm.GAIN, lighting_offset=cm.OFFSET)
        q = cv2.resize(view, None, fx=(a.agl / cm.F_PX) / cm.MAP_R, fy=(a.agl / cm.F_PX) / cm.MAP_R,
                       interpolation=cv2.INTER_AREA)
        pe, pn = e_t + wrng.normal(0, 10.0), n_t + wrng.normal(0, 10.0)
        win, (cx, cy) = world_b.map_window(pe, pn, min(max(3 * 10 + 109.0, 60.0), 400.0))
        wrong.append({"query": q, "window": win, "cx": cx, "cy": cy, "prior_e": pe, "prior_n": pn,
                      "truth_e": e_t, "truth_n": n_t})
    res["wrong_place_clean"] = {name: cm.summarise(cm.score_pairs(be, wrong), "wrong")
                                for name, be in backends.items()}

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=2)
    print("wrote", a.out)


if __name__ == "__main__":
    main()

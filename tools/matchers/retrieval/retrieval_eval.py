#!/usr/bin/env python3
"""A4: retrieval for startup (lost-start) and recovery, on the synthetic world. Export venv (torch for DINOv2).

Pipeline under test:
  1. map pyramid: tiles 86 m square (the query's central footprint) on a 25 m grid, at 3 resolution levels
     (0.5, 1, 2 m/px). Each tile -> 224x224 -> DINOv2 ViT-S/14 global descriptor (CLS, L2 normalised).
  2. query: the rendered view (sim/v2/world) at 300 m AGL, scaled to map resolution, centre 86 m square -> 224x224 -> DINOv2.
  3. top-N candidates by cosine similarity (levels merged; one candidate per grid cell, best level kept).
  4. re-rank: SIFT match of the query against the map window (278 m) around each candidate; the candidate with the most
     inliers that passes the VPS gate (inliers >= 25) gives the fix (same geometry as services/vps/matcher.py).
Scenarios: lost_start (300 m AGL, no prior at all) and recovery_agl400 (same retrieval after the band changes to 400 m AGL,
a different query scale; no prior is used by retrieval in either case, so the two differ only in query scale).
Labels: SYNTHETIC world, HONEST SIMULATION, VPS machine (CPU), matcher/retrieval only, not a flight result.
Retrieval recall counts a candidate within 25 m of the truth. Wrong fix = accepted with error > 5 m.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

import cv2
import numpy as np

ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools", "matchers"))

from services.vps.backends import SiftBackend  # noqa: E402
from sim.v2.world import World, render_view  # noqa: E402
import compare_matchers as cm  # noqa: E402

TILE_M = 86.0
TILE_HALF = TILE_M / 2.0
GRID_M = 25.0
LEVELS = [0, 1, 2]


ONNX_PATH = "/srv/victim/models/vnav-matchers/dinov2_vits14_224.onnx"   # exported by export_dinov2.py (parity: verify_dinov2.py)


def dino():
    """ONNX Runtime session (the runtime path, also used on the Jetson)."""
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = int(os.environ.get("VNAV_ORT_THREADS", "3"))
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    return ort.InferenceSession(ONNX_PATH, opts, providers=["CPUExecutionProvider"])


def embed(sess, img_u8: np.ndarray) -> np.ndarray:
    g = cv2.resize(img_u8, (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    x = np.repeat(g[:, :, None], 3, axis=2)
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    t = np.ascontiguousarray(x.transpose(2, 0, 1)[None].astype(np.float32))
    e = sess.run(None, {"image": t})[0][0]
    return e / (np.linalg.norm(e) + 1e-12)


def tile_at(world: World, e: float, n: float, level: int) -> np.ndarray:
    crop, _ = world.map_window(e, n, TILE_HALF)           # 172 px square at 0.5 m/px
    if level == 0:
        return crop
    f = 2 ** level
    return cv2.resize(crop, (crop.shape[1] // f, crop.shape[0] // f), interpolation=cv2.INTER_AREA)


def build_db(world: World, model):
    es = np.arange(-50.0, 350.0 + 1e-6, GRID_M)
    ns = np.arange(-50.0, 250.0 + 1e-6, GRID_M)
    emb, meta = [], []
    for e in es:
        for n in ns:
            for lv in LEVELS:
                emb.append(embed(model, tile_at(world, float(e), float(n), lv)))
                meta.append((float(e), float(n), lv))
    return np.stack(emb), meta


def query_tile(view_map_res: np.ndarray) -> np.ndarray:
    h, w = view_map_res.shape[:2]
    s = int(round(TILE_M / 0.5))                           # 172 px
    y0, x0 = (h - s) // 2, (w - s) // 2
    return view_map_res[y0:y0 + s, x0:x0 + s]


def retrieve(q_emb, db_emb, meta, top_n: int):
    sims = db_emb @ q_emb
    order = np.argsort(-sims)
    seen, out = set(), []
    for i in order:
        e, n, lv = meta[i]
        key = (e, n)
        if key in seen:
            continue
        seen.add(key)
        out.append((e, n, lv, float(sims[i])))
        if len(out) >= top_n:
            break
    return out


def rerank(sift, world, q_map: np.ndarray, cands):
    best = None
    for e, n, lv, _ in cands:
        win, (cx, cy) = world.map_window(e, n, 139.0)
        out = sift.match(q_map, win)
        if out is None or out.inliers < cm.MIN_INLIERS:
            continue
        if best is None or out.inliers > best["inl"]:
            best = {"inl": out.inliers, "H": out.H, "cx": cx, "cy": cy, "prior_e": e, "prior_n": n}
    return best


def run(args):
    world = World(seed=args.seed)
    model = dino()
    t0 = time.perf_counter()
    db_emb, meta = build_db(world, model)
    db_s = time.perf_counter() - t0
    print(f"db: {len(meta)} tiles ({len(meta)//len(LEVELS)} positions x {len(LEVELS)} levels) in {db_s:.1f} s", flush=True)
    sift = SiftBackend()
    rng = np.random.default_rng(args.seed)
    res = {"labels": ["SYNTHETIC world", "HONEST SIMULATION", "VPS machine (CPU)", "retrieval + re-rank, not a flight result"],
           "code_commit": cm.commit(), "seed": args.seed, "n_per_scenario": args.n, "top_n": args.top_n,
           "db_tiles": len(meta), "db_build_s": db_s, "scenarios": {}}
    world_b = World(seed=args.seed + 1000)      # independent texture: the true place is NOT in this world (negatives)
    for scen, agl, src in [("lost_start", 300.0, world), ("recovery_agl400", 400.0, world),
                           ("wrong_place_negatives", 300.0, world_b)]:
        scale = (agl / cm.F_PX) / cm.MAP_R
        shift = agl * math.tan(math.radians(cm.BORESIGHT))
        rows = []
        for _ in range(args.n):
            e_t = rng.uniform(-50.0, 250.0)
            n_t = rng.uniform(-30.0, 230.0)
            view = render_view(src, e_t, n_t, agl, cm.F_PX, size=cm.CAM, boresight_deg=cm.BORESIGHT,
                               lighting_gain=cm.GAIN, lighting_offset=cm.OFFSET)
            q_map = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            truth_e, truth_n = e_t + shift, n_t
            tq = time.perf_counter()
            qe = embed(model, query_tile(q_map))
            cands = retrieve(qe, db_emb, meta, args.top_n)
            top1 = math.hypot(cands[0][0] - truth_e, cands[0][1] - truth_n) <= 25.0
            topn = any(math.hypot(c[0] - truth_e, c[1] - truth_n) <= 25.0 for c in cands)
            best = rerank(sift, world, q_map, cands)
            dt = (time.perf_counter() - tq) * 1000.0
            row = {"top1_recall": top1, "topN_recall": topn, "ms": dt, "accepted": best is not None, "error_m": None}
            if best is not None:
                p = best["H"] @ np.array([q_map.shape[1] / 2.0, q_map.shape[0] / 2.0, 1.0])
                pu, pv = p[0] / p[2], p[1] / p[2]
                fe = best["prior_e"] + (pu - best["cx"]) * cm.MAP_R
                fn = best["prior_n"] - (pv - best["cy"]) * cm.MAP_R
                row["error_m"] = math.hypot(fe - truth_e, fn - truth_n)
            rows.append(row)
        acc = [r for r in rows if r["accepted"]]
        errs = [r["error_m"] for r in acc]
        res["scenarios"][scen] = {
            "agl_m": agl, "queries": len(rows),
            "top1_recall": sum(r["top1_recall"] for r in rows) / len(rows),
            f"top{args.top_n}_recall": sum(r["topN_recall"] for r in rows) / len(rows),
            "accepted": len(acc), "accept_rate": len(acc) / len(rows),
            "error_median_m": float(np.median(errs)) if errs else None,
            "error_p95_m": float(np.percentile(errs, 95)) if errs else None,
            "wrong_fixes": sum(1 for e in errs if e > cm.WRONG_M),
            "median_ms_per_query": float(np.median([r["ms"] for r in rows])),
            "false_accepts": len(acc) if scen == "wrong_place_negatives" else None,
        }
        print(scen, json.dumps(res["scenarios"][scen]), flush=True)
    out = os.path.join(ROOT, "docs", "evidence", "algo_b_a4_retrieval_onnx.json")
    with open(out, "w") as f:
        json.dump(res, f, indent=2)
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--top-n", type=int, default=10)
    run(ap.parse_args())

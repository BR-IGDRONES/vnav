"""Truth-based pass criteria (Session 2's finding, 28 Nov 2026: a run was reported PASS while 724 m off route with a 1,119 m
estimate error, because every pass criterion was a flight event and none compared the estimate with the truth).

Rows (one per tick): t_s, truth_e, truth_n, agl, east_m, north_m, pl_m, published (GPS_INPUT sent for this tick), phase.
Criteria (SIMULATION ONLY: the truth is the simulator's, never available in flight):
  C1 max horizontal estimate error vs truth over airborne ticks (agl > AIRBORNE_AGL_M) <= ERR_MAX_M
  C2 max true deviation from the route (distance from truth to the route polyline) over airborne ticks <= DEV_MAX_M
  C3 protection-level violations: published ticks where the error is larger than pl_m. Must be zero.
Also reported (not a criterion): published ticks where the error is larger than the 50 m alert limit (AL_M).
Values: ERR_MAX_M 25 m (about 5 map pixels at 5 m; the VPS fix accuracy is about 2 m in SITL, so 25 m is loose for a
good run and strict against a 1 km failure); DEV_MAX_M 25 m (the route legs are 200 and 300 m; a 25 m corridor is the
tolerance of a vehicle that flies the route); violations zero (the protection level must bound the error).
"""
from __future__ import annotations

import math

ERR_MAX_M = 25.0
DEV_MAX_M = 25.0
PL_VIOLATIONS_MAX = 0
AL_M = 50.0
AIRBORNE_AGL_M = 1.0
ROUTE = [(0.0, 0.0), (300.0, 0.0), (300.0, 200.0), (0.0, 200.0), (0.0, 0.0)]


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + u * dx), py - (ay + u * dy))


def route_distance(e: float, n: float, route=ROUTE) -> float:
    return min(_seg_dist((e, n), route[i], route[i + 1]) for i in range(len(route) - 1))


def evaluate(rows, route=ROUTE, err_max=ERR_MAX_M, dev_max=DEV_MAX_M, pl_max=PL_VIOLATIONS_MAX) -> dict:
    air = [r for r in rows if r.get("agl") is not None and r["agl"] > AIRBORNE_AGL_M
           and r.get("truth_e") is not None and r.get("east_m") is not None]
    err = [(math.hypot(r["east_m"] - r["truth_e"], r["north_m"] - r["truth_n"]), r) for r in air]
    max_err = max((e for e, _ in err), default=None)
    max_dev = max((route_distance(r["truth_e"], r["truth_n"], route) for r in air), default=None)
    pub = [(e, r) for e, r in err if r.get("published") and r.get("pl_m") is not None]
    pl_viol = sum(1 for e, r in pub if e > r["pl_m"])
    al_breach = sum(1 for e, r in pub if e > AL_M)
    out = {"airborne_ticks": len(air), "max_err_m": None if max_err is None else round(max_err, 2),
           "max_route_dev_m": None if max_dev is None else round(max_dev, 2),
           "pl_violations": pl_viol, "published_ticks": len(pub), "al_breach_published_ticks": al_breach,
           "limits": {"err_max_m": err_max, "dev_max_m": dev_max, "pl_violations_max": pl_max}}
    out["c1_err_ok"] = max_err is not None and max_err <= err_max
    out["c2_dev_ok"] = max_dev is not None and max_dev <= dev_max
    out["c3_pl_ok"] = pl_viol <= pl_max
    out["truth_passed"] = bool(out["c1_err_ok"] and out["c2_dev_ok"] and out["c3_pl_ok"])
    return out


def rows_from_live(path: str) -> list[dict]:
    """inputs_outputs.jsonl written by sim/v2/live.py (and Session 2's copy of it)."""
    import json
    rows = []
    for line in open(path):
        r = json.loads(line)
        if r.get("phase") != "flight":
            continue
        rows.append({"t_s": r["t_s"], "truth_e": r["truth_e"], "truth_n": r["truth_n"], "agl": r["agl"],
                     "east_m": r["east_m"], "north_m": r["north_m"], "pl_m": r["pl_m"],
                     "published": bool(r["gps_input"]), "phase": r["phase"]})
    return rows


def rows_from_split(out_dir: str) -> list[dict]:
    """Split flight: truth from <out>/truth.jsonl (written by sim_bridge, VNAV_TRUTH_FILE), estimate and protection level from the
    recorder's FusedState messages (<out>/flights/*/part*.jsonl). A tick is 'published' when the fusion produced a GPS_INPUT
    payload for it (FusedState.gps present); the flight-link count of sent messages is reported separately by the director."""
    import bisect
    import glob
    import json
    import os
    truth = []
    with open(os.path.join(out_dir, "truth.jsonl")) as f:
        for line in f:
            t = json.loads(line)
            truth.append((float(t["t_s"]), float(t["e"]), float(t["n"]), float(t["agl"])))
    truth.sort()
    ts = [t[0] for t in truth]
    rows = []
    for p in sorted(glob.glob(os.path.join(out_dir, "flights", "*", "part*.jsonl"))):
        for line in open(p):
            r = json.loads(line)
            if r.get("type") != "FusedState" or r.get("east_m") is None:
                continue
            i = bisect.bisect_left(ts, float(r["t_s"]))
            cands = [j for j in (i - 1, i) if 0 <= j < len(ts)]
            if not cands:
                continue
            j = min(cands, key=lambda k: abs(ts[k] - float(r["t_s"])))
            if abs(ts[j] - float(r["t_s"])) > 0.25:
                continue
            _, te, tn, agl = truth[j]
            rows.append({"t_s": float(r["t_s"]), "truth_e": te, "truth_n": tn, "agl": agl, "east_m": r["east_m"],
                         "north_m": r["north_m"], "pl_m": r["pl_m"], "published": r.get("gps") is not None, "phase": "flight"})
    rows.sort(key=lambda x: x["t_s"])
    return rows

#!/usr/bin/env python3
"""Pairing and validity analysis for an instrumented A5 flight (Session 2). Offline, read-only.

Reads <run>/inputs_outputs.jsonl (harness rows, one per tick) and <run>/pairing.jsonl (wrapper log, one per tick).
Reports:
  * fraction of ticks by status (valid / zero / invalid) and by invalid reason;
  * scale on VALID ticks only (pooled vector least squares, measured on true, cruise AGL >= 25 m);
  * pairing check: for each tick, the frame poses in the wrapper log against the harness truth of the same tick
    (a mismatch means the frames used for a displacement are not the frames the harness scored it against).
"""
import json
import sys

import numpy as np


def load(run):
    rows = [json.loads(line) for line in open(f"{run}/inputs_outputs.jsonl")]
    pairs = [json.loads(line) for line in open(f"{run}/pairing.jsonl")]
    return rows, pairs


def main(run):
    rows, pairs = load(run)
    st = {}
    reasons = {}
    for p in pairs:
        st[p["status"]] = st.get(p["status"], 0) + 1
        if p["status"] == "invalid":
            reasons[p["reason"]] = reasons.get(p["reason"], 0) + 1
    total = len(pairs)
    print(f"run: {run}")
    print(f"ticks logged: {total} (harness rows {len(rows)})")
    for k in ("valid", "zero", "invalid"):
        print(f"  {k:8s} {st.get(k, 0):5d}  ({100.0 * st.get(k, 0) / max(total, 1):5.1f} %)")
    for k, v in sorted(reasons.items(), key=lambda kv: -kv[1]):
        print(f"    invalid reason {k:18s} {v:5d}")

    # pairing check: each pair's frames carry their own truth; the harness rows are matched by truth position
    fl = [r for r in rows if r.get("phase") == "flight"]
    T = np.array([[r["truth_e"], r["truth_n"]] for r in fl]) if fl else np.zeros((0, 2))
    matched = 0
    unmatched = 0
    j = 0
    for p in pairs:
        c = p.get("cur")
        if c is None or len(T) == 0:
            continue
        d = np.hypot(T[j:, 0] - c["e"], T[j:, 1] - c["n"])
        k = int(np.argmin(d))
        if d[k] < 1e-6:
            matched += 1
            j = j + k + 1
        else:
            unmatched += 1
    print(f"pairing check: {matched} pairs matched to a harness row by truth position, {unmatched} unmatched of {len(pairs)}")

    # scale on VALID ticks only, cruise. Truth step taken from the pair's own logged frame poses (no index alignment).
    E = []
    for p in pairs:
        if p["status"] != "valid" or p.get("prev") is None or p.get("cur") is None:
            continue
        a, b = p["prev"], p["cur"]
        if b["agl"] < 25:
            continue
        dT = np.array([b["e"] - a["e"], b["n"] - a["n"]])
        dV = np.array([p["de_m"], p["dn_m"]])
        E.append((dT, dV))
    if E:
        dT = np.array([e[0] for e in E])
        dV = np.array([e[1] for e in E])
        pooled = float(np.dot(dT.ravel(), dV.ravel()) / np.dot(dT.ravel(), dT.ravel()))
        big = np.linalg.norm(dT, axis=1) > 0.1
        med = float(np.median(np.linalg.norm(dV[big], axis=1) / np.linalg.norm(dT[big], axis=1))) if big.any() else float("nan")
        print(f"valid cruise ticks: {len(E)}; pooled vector scale {pooled:.3f}; median |m|/|t| (steps > 0.1 m, {big.sum()} ticks) {med:.3f}")
    else:
        print("no valid cruise ticks")

    # zero-motion ticks: are the frames identical, or did the tracker return exactly zero?
    zero = [p for p in pairs if p["status"] == "zero"]
    ident = sum(1 for p in zero if p.get("identical_frames"))
    print(f"zero ticks: {len(zero)}; of which identical frames: {ident}")


def outages(run):
    """VIO outages in cruise: runs of consecutive ticks with a non-valid status (invalid, or the VIO returned nothing).
    Duration from the logged tick times; cause from the logged reason of the first tick of the run."""
    pairs = [json.loads(line) for line in open(f"{run}/pairing.jsonl")]
    runs = []
    cur = None
    for p in pairs:
        b = p.get("cur")
        if b is None:
            continue
        bad = p["status"] == "invalid"
        if bad and cur is None:
            cur = {"t0": b["t"], "t1": b["t"], "cause": p.get("reason"), "n": 1}
        elif bad:
            cur["t1"] = b["t"]
            cur["n"] += 1
        elif cur is not None:
            runs.append(cur)
            cur = None
    if cur is not None:
        runs.append(cur)
    dur = [r["t1"] - r["t0"] for r in runs]
    causes = {}
    for r in runs:
        causes[r["cause"]] = causes.get(r["cause"], 0) + 1
    print(f"outages in logged ticks: {len(runs)}; duration median {np.median(dur) if dur else 0:.2f} s, "
          f"max {max(dur) if dur else 0:.2f} s; over 2 s: {sum(d > 2 for d in dur)}, over 4 s: {sum(d > 4 for d in dur)}")
    print(f"  causes (per outage, first tick): {causes}")
    return runs


if __name__ == "__main__":
    main(sys.argv[1])
    print("outage analysis:")
    outages(sys.argv[1])

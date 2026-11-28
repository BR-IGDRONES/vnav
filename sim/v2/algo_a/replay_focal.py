"""Offline replay of the A9 focal calibrator on a recorded A9 flight (Session 2, algo-a). Read-only.

Keyframes are rebuilt from the logged rows with the same rule as the wrapper (AGL >= 60 m, 35 m from the last keyframe,
estimate taken from the previous tick). The match displacement is cand minus the keyframe estimate (cand = kf + match),
and the reference distance is the truth displacement (labelled). Each decision is fed to FocalCalibrator and its reason,
spread and pair count are printed.
"""
import json
import math
import sys
from collections import Counter

sys.path[:0] = ["/srv/victim/vnav2-algo-a"]
from services.vio.focal_calib import FocalCalibrator  # noqa: E402

F_TRUE = 933.3
F_USE = F_TRUE * 0.87


def rebuild_keyframes(rows):
    kfs = []
    for i in range(1, len(rows)):
        r, p = rows[i], rows[i - 1]
        if r.get("phase") != "flight" or r.get("agl") is None or r["agl"] < 60.0:
            continue
        if not kfs or math.hypot(p["east_m"] - kfs[-1]["e"], p["north_m"] - kfs[-1]["n"]) >= 35.0:
            kfs.append({"idx": len(kfs), "e": p["east_m"], "n": p["north_m"],
                        "te": r["truth_e"], "tn": r["truth_n"], "t": r["t_s"]})
    return kfs


def main(run):
    rows = [json.loads(line) for line in open(f"{run}/inputs_outputs.jsonl")]
    kfs = rebuild_keyframes(rows)
    log = [json.loads(line) for line in open(f"{run}/memory_log.jsonl")]
    logged_idx = sorted(set(m["kf"] for m in log))
    print("rebuilt keyframes", len(kfs), "logged keyframe indices used", logged_idx)
    assert all(i < len(kfs) for i in logged_idx), "keyframe rebuild does not match the log"
    cal = FocalCalibrator(F_USE)
    reasons = Counter()
    trace = []
    for m in log:
        if not m["accepted"]:
            continue
        kf = kfs[m["kf"]]
        d_meas = math.hypot(m["cand_e"] - kf["e"], m["cand_n"] - kf["n"])
        d_true = math.hypot(m["truth_e"] - kf["te"], m["truth_n"] - kf["tn"])
        agl = m["t_s"]  # placeholder replaced below
        trace.append((m, kf, d_meas, d_true))
    # AGL of each decision from the rows (same time)
    t_agl = {round(r["t_s"], 3): r["agl"] for r in rows if r.get("agl") is not None}
    for m, kf, d_meas, d_true in trace:
        agl = t_agl.get(round(m["t_s"], 3))
        if agl is None or d_meas <= 0:
            continue
        cal.add_pair(d_meas * F_USE / agl, agl, d_true)
        r = cal.estimate()
        reasons[r["reason"]] += 1
        print("t %7.2f kf %2d agl %6.1f d_true %6.1f d_meas %6.1f pairs %3d status %-8s reason %-16s rel_spread %s f %s"
              % (m["t_s"], kf["idx"], agl, d_true, d_meas, r["n"], r["status"], r["reason"],
                 None if r.get("rel_spread") is None else round(r["rel_spread"], 4), round(r["f_px"], 1)))
    print("reasons per decision:", dict(reasons))
    print("final estimate:", cal.estimate())


if __name__ == "__main__":
    main(sys.argv[1])

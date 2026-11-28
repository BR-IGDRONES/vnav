"""Offline replay of the A1 boresight monitor on a recorded flight (Session 2, algo-a). Read-only.

Innovation for each VPS fix in the VPS band: fix east minus the PREDICTED east, where the prediction is the previous tick's
estimate plus that tick's logged VIO displacement (taken before the fix is applied). The implied boresight is atan2 of the
innovation minus the calibration intercept over AGL, and the alarm uses a window of the last N fixes with the tolerance
max(calibration half-width, 3 standard errors of the window mean).
"""
import json
import math
import statistics
import sys

sys.path[:0] = ["/srv/victim/vnav2-algo-a"]
from services.vio.boresight_monitor import BoresightMonitor  # noqa: E402


def innovations(run):
    rows = [json.loads(line) for line in open(f"{run}/inputs_outputs.jsonl")]
    out = []
    for i in range(1, len(rows)):
        r, p = rows[i], rows[i - 1]
        if r.get("phase") != "flight" or not r.get("fix") or r.get("agl", 0) < 145.8:
            continue
        pred_e = p["east_m"] + r["vio"][0]
        out.append((r["t_s"], r["agl"], r["fix"][0] - pred_e))
    return out


def replay(run, b0, half, icpt, window=30, min_fixes=10):
    mon = BoresightMonitor(b0, half, icpt, window=window, min_fixes=min_fixes)
    res = []
    for t, agl, inn in innovations(run):
        st = mon.add_fix(agl, inn)
        res.append((t, st, mon.mean_deg(), getattr(mon, "w_eff", None)))
    return res


if __name__ == "__main__":
    run = sys.argv[1]
    cal = json.load(open("/srv/victim/algo_a_runs/a1_calibration_result.json"))
    res = replay(run, cal["boresight_deg"], cal["half_width_deg"], cal["intercept_m"])
    statuses = [s for _, s, _, _ in res]
    print("fixes", len(res), {k: statuses.count(k) for k in set(statuses)})
    means = [m for _, s, m, _ in res if m is not None and s != "WAITING"]
    if means:
        print("window mean implied boresight: median %.3f, min %.3f, max %.3f deg; median tolerance %.3f deg"
              % (statistics.median(means), min(means), max(means), statistics.median(w for _, s, _, w in res if w)))

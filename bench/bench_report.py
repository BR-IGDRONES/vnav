"""Benchmark metrics for one suite prefix (SITL, SYNTHETIC, HONEST SIMULATION). Usage: bench_report.py <prefix>
Reads logs/closed_loop/<prefix>_*/ (summary.json, ticks.jsonl, vps.jsonl, events.json, sysmon.csv) and writes
bench/results/<prefix>.json and <prefix>.md. Definitions (fixed, see docs/results_summary.md):
  wrong fix     : accepted VPS fix whose error to truth is > 5 m (the requirement is zero)
  NEES          : d^T P^-1 d on the route phase (2-D, full filter covariance); calibrated if the 95 % ellipse holds
  coverage      : share of route ticks with NEES <= 5.991 (target >= 90 %; below = over-confident)
  EKF failsafe  : statustext 'EKF Failsafe' in events.json
  CPU / memory  : sysmon.csv during the run (mean system CPU %, peak RAM used MB)"""
import glob, json, os, re, sys
import statistics as st

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CHI2 = 5.991
prefix = sys.argv[1]
runs = sorted(glob.glob(os.path.join(ROOT, "logs", "closed_loop", prefix + "_*")))
out_rows, out = [], {"prefix": prefix, "labels": ["SITL", "SYNTHETIC world", "HONEST SIMULATION", "VIO ERROR MODEL (not image VIO)"], "cases": {}}

def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else float("nan")

for run in runs:
    name = os.path.basename(run)
    sp = os.path.join(run, "summary.json")
    if not os.path.exists(sp):
        out["cases"][name] = {"status": "missing summary"}; continue
    S = json.load(open(sp))
    T = [json.loads(l) for l in open(os.path.join(run, "ticks.jsonl"))]
    V = [json.loads(l) for l in open(os.path.join(run, "vps.jsonl"))]
    ev = json.load(open(os.path.join(run, "events.json")))
    route = [r for r in T if r.get("phase") == "route" and r.get("pf_E") is not None and r.get("cov")]
    perr = [r["pf_err"] for r in route if r.get("pf_err") is not None]
    nees = []
    for r in route:
        cee, cen, cnn = r["cov"]; det = cee * cnn - cen * cen
        dE, dN = r["pf_E"] - r["truth_E"], r["pf_N"] - r["truth_N"]
        nees.append(float("inf") if det <= 0 else (cnn * dE * dE - 2 * cen * dE * dN + cee * dN * dN) / det)
    acc = [v for v in V if v.get("accepted")]
    wrong = [v for v in acc if v.get("err_m") is not None and v["err_m"] > 5.0]
    failsafe = sum(1 for e in ev if e.get("type") == "statustext" and "EKF Failsafe" in e.get("text", ""))
    # tegrastats: total CPU (mean over cores per sample) and peak RAM
    cpu_samples, ram_peak = [], 0.0
    sp2 = os.path.join(run, "sysmon.csv")
    if os.path.exists(sp2):
        rows = [l.strip().split(",") for l in open(sp2)][1:]
        cpu_samples = [float(r[1]) for r in rows if len(r) == 3]
        ram_peak = max((float(r[2]) for r in rows if len(r) == 3), default=0.0)
    case = {
        "stop_reason": S.get("stop_reason"), "route_ticks": S.get("route_ticks"),
        "filter_err_m": {"median": round(st.median(perr), 3), "p95": round(pct(perr, 95), 3), "max": round(max(perr), 3)} if perr else None,
        "ekf_err_m": S.get("ekf_err_m"),
        "nees_median": round(st.median(nees), 3) if nees else None,
        "coverage_95_pct": round(100 * sum(1 for n in nees if n <= CHI2) / len(nees), 1) if nees else None,
        "vps_attempts": S.get("vps_attempts"), "vps_accepted": len(acc), "wrong_fixes": len(wrong),
        "wrong_fix_max_err_m": round(max((v["err_m"] for v in wrong), default=0.0), 2),
        "ekf_failsafe_count": failsafe,
        "frame_to_send_ms": S.get("frame_to_send_ms"), "pipeline_only_ms": S.get("pipeline_only_ms"),
        "cpu_total_pct_mean": round(st.mean(cpu_samples), 1) if cpu_samples else None,
        "ram_peak_mb": ram_peak or None,
        "honest": S.get("honest"), "decoy": S.get("decoy"),
    }
    out["cases"][name] = case

# aggregates over the three honest nominal and three 50 % removal repeats (mean and spread, rule R-1)
def group(prefix_part):
    cs = [c for n, c in out["cases"].items() if prefix_part in n and c.get("filter_err_m")]
    if not cs: return None
    return {"n": len(cs),
            "filter_median_m": round(st.mean(c["filter_err_m"]["median"] for c in cs), 3),
            "filter_p95_m": round(st.mean(c["filter_err_m"]["p95"] for c in cs), 3),
            "ekf_median_m": round(st.mean(c["ekf_err_m"]["median"] for c in cs), 3),
            "ekf_p95_m": round(st.mean(c["ekf_err_m"]["p95"] for c in cs), 3),
            "coverage_min_pct": min(c["coverage_95_pct"] for c in cs),
            "nees_median_mean": round(st.mean(c["nees_median"] for c in cs), 3),
            "wrong_fixes_total": sum(c["wrong_fixes"] for c in cs),
            "ekf_failsafe_total": sum(c["ekf_failsafe_count"] for c in cs),
            "f2s_p99_ms_max": max(c["frame_to_send_ms"]["p99"] for c in cs if c.get("frame_to_send_ms"))}
out["groups"] = {"nominal": group("_nominal_"), "drop50": group("_drop50_")}
os.makedirs(os.path.join(ROOT, "bench", "results"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "bench", "results", prefix + ".json"), "w"), indent=1)
lines = [f"# Benchmark {prefix}", "", "SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (not image VIO).", "",
         "| case | stop | filter med/p95/max m | EKF med/p95 m | coverage % | NEES med | VPS acc/att | wrong | failsafe | f2s p99 ms | CPU % | RAM MB |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for n, c in out["cases"].items():
    if not c.get("filter_err_m"):
        lines.append(f"| {n} | {c.get('status', c.get('stop_reason'))} | | | | | | | | | | |"); continue
    f = c["filter_err_m"]; e = c["ekf_err_m"] or {}
    f2 = (c["frame_to_send_ms"] or {}).get("p99")
    lines.append(f"| {n} | {c['stop_reason']} | {f['median']}/{f['p95']}/{f['max']} | {e.get('median')}/{e.get('p95')} | {c['coverage_95_pct']} | {c['nees_median']} | {c['vps_accepted']}/{c['vps_attempts']} | {c['wrong_fixes']} | {c['ekf_failsafe_count']} | {f2} | {c['cpu_total_pct_mean']} | {c['ram_peak_mb']} |")
open(os.path.join(ROOT, "bench", "results", prefix + ".md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
print(json.dumps(out["groups"], indent=1))

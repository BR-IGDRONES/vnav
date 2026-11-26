"""Build the before-vs-after matrix table from evidence folders (read-only).
Usage: python3 -I scripts/build_matrix_table.py [case ...]   (default: all cases listed in CASES)
Pass rule (operator decision, 26 Nov 2026):
  full-length (route_ticks > 1000): coverage 90-99 %, mean NEES 1.5-3  -> PASS
  short routes: coverage 90-100 %, mean NEES 1.3-1.7                 -> PASS (conservative)
  anything else                                                        -> FAIL (reason given)
SYNTHETIC / VIO ERROR MODEL evidence only. Not a flight result."""
import json, os, subprocess, sys, statistics as st
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CL = os.path.join(ROOT, "logs", "closed_loop")
CASES = [
    "m_h0.5_s1.5", "m_h1.0_s1.5", "m_h2.0_s1.5", "m_h1.0_s0.5", "m_h1.0_s3.0",
    "v3_nominal", "v3_drop25", "v3_drop50", "v3_drop75",
    "v5_h0.5_s1.5", "v5_h1.0_s1.5",
    "v7_h0.5_s1.5", "v7_h1.0_s1.5", "v7_h2.0_s1.5", "v7_h1.0_s0.5", "v7_h1.0_s3.0", "v7_nominal",
    "v7_drop25", "v7_drop50", "v7_drop75",
]
def version(c):
    return "v7" if c.startswith("v7") else "v5" if c.startswith("v5") else "v3" if c.startswith("v3") else "v3-short"

def coverage(run):
    out = subprocess.run([os.path.join(ROOT, ".venv/bin/python"), "-I", os.path.join(ROOT, "scripts/coverage_metric.py"), run],
                         capture_output=True, text=True).stdout
    rows = [l for l in out.splitlines() if l.startswith("|") and "full 2x2" in l or (l.startswith("|") and "isotropic" in l)]
    if not rows: return None
    cells = [c.strip() for c in rows[-1].strip("|").split("|")]
    return {"cov": float(cells[3]), "med": float(cells[4]), "mean": float(cells[5]), "src": cells[1]}

def pf_sigma_median(run):
    vals = []
    try:
        for l in open(os.path.join(run, "ticks.jsonl")):
            d = json.loads(l)
            if d.get("truth_U", 0) > 50 and d.get("pf_sigma") is not None:
                vals.append(d["pf_sigma"])
    except OSError:
        return None
    return round(st.median(vals), 3) if vals else None

def stalls(run):
    """(stall events with main loop silent > 300 ms, gc pauses > 50 ms) from stall_log.jsonl."""
    try:
        ev = [json.loads(l) for l in open(os.path.join(run, "stall_log.jsonl")) if l.strip()]
    except OSError:
        return None, None
    return sum(1 for e in ev if e.get("event") == "stall"), sum(1 for e in ev if e.get("event") == "gc")

def verdict(full, cov, mean):
    if cov is None:
        return "NO DATA"
    if full:
        ok = 90 <= cov <= 99 and 1.5 <= mean <= 3
        why = "" if ok else ("over-confident (coverage < 90)" if cov < 90 else "too wide (coverage > 99)" if cov > 99 else "mean NEES outside 1.5-3")
        return ("PASS" if ok else "FAIL: " + why)
    ok = 90 <= cov <= 100 and 1.3 <= mean <= 1.7
    why = "" if ok else ("over-confident (coverage < 90)" if cov < 90 else "too wide (mean NEES < 1.3)" if mean < 1.3 else "mean NEES > 1.7")
    return ("PASS (conservative)" if ok else "FAIL: " + why)

def row(c):
    run = os.path.join(CL, c)
    if not os.path.isdir(run) or not os.path.exists(os.path.join(run, "summary.json")):
        return None
    s = json.load(open(os.path.join(run, "summary.json")))
    cv = coverage(run)
    full = s.get("route_ticks", 0) > 1000
    pe, ke = s.get("pf_err_m") or {}, s.get("ekf_err_m") or {}
    fs = s.get("frame_to_send_ms") or {}
    po = s.get("pipeline_only_ms") or {}
    rn = s.get("render_ms") or {}
    return {
        "case": c, "version": version(c), "route": "full" if full else "short",
        "stop": s.get("stop_reason"), "route_ticks": s.get("route_ticks"),
        "cov": cv and cv["cov"], "nees_med": cv and cv["med"], "nees_mean": cv and cv["mean"],
        "pf_med": pe.get("median"), "pf_p95": pe.get("p95"), "pf_max": pe.get("max"),
        "ekf_med": ekf if (ekf := ke.get("median")) is not None else None, "ekf_p95": ke.get("p95"), "ekf_max": ke.get("max"),
        "vps": f"{s.get('vps_accepted')}/{s.get('vps_attempts')}",
        "po_med": po.get("median"), "po_p99": po.get("p99"), "po_max": po.get("max"),
        "render_med": rn.get("median"), "f2s_p99": fs.get("p99"), "f2s_max": fs.get("max"),
        "over250_render": s.get("sends_above_250ms_with_render"), "over250_pipe": s.get("sends_above_250ms_pipeline_only"),
        "stalls": stalls(run)[0], "gc_pauses": stalls(run)[1], "pf_sigma_med": pf_sigma_median(run),
        "verdict": verdict(full, cv and cv["cov"], cv and cv["mean"]) if cv else "NO DATA",
    }

def fmt(v, nd=2):
    if v is None: return "–"
    return f"{v:.{nd}f}" if isinstance(v, float) else str(v)

if __name__ == "__main__":
    cases = sys.argv[1:] or CASES
    rows = [r for r in (row(c) for c in cases) if r]
    print("| case | ver | route | stop | cov % (95%) | NEES med | NEES mean | filter err med/p95/max (m) | EKF err med/p95/max (m) | VPS acc/att | pipeline med/p99/max (ms) | render med (ms) | frame-to-send p99/max (ms) | >250 ms render / pipeline | stalls / gc pauses | posterior sigma, route median (m) | verdict |")
    print("|" + "---|" * 17)
    for r in rows:
        print(f"| {r['case']} | {r['version']} | {r['route']} ({r['route_ticks']}) | {r['stop']} | {fmt(r['cov'],1)} | {fmt(r['nees_med'])} | {fmt(r['nees_mean'])} | "
              f"{fmt(r['pf_med'])}/{fmt(r['pf_p95'])}/{fmt(r['pf_max'])} | {fmt(r['ekf_med'])}/{fmt(r['ekf_p95'])}/{fmt(r['ekf_max'])} | {r['vps']} | "
              f"{fmt(r['po_med'],1)}/{fmt(r['po_p99'],1)}/{fmt(r['po_max'],1)} | {fmt(r['render_med'],1)} | {fmt(r['f2s_p99'],1)}/{fmt(r['f2s_max'],1)} | "
              f"{fmt(r['over250_render'],0)} / {fmt(r['over250_pipe'],0)} | {fmt(r['stalls'],0)} / {fmt(r['gc_pauses'],0)} | {fmt(r['pf_sigma_med'],3)} | {r['verdict']} |")

"""Gate metrics from one split run folder (Session 1). Reads the recorder output and the director result, writes
gate_metrics.json. Latency is measured on the host's monotonic clock: fused-state publish (fusion) to GPS_INPUT send
(fc_bridge), per GPS_INPUT. Labels: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (or the named source)."""
from __future__ import annotations

import glob
import json
import os
import statistics
import sys


def pct(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, int(round(p / 100.0 * (len(xs) - 1)))))
    return xs[k]


def load(out):
    recs = []
    for path in sorted(glob.glob(os.path.join(out, "flights", "*", "part*.jsonl"))):
        with open(path) as f:
            recs += [json.loads(line) for line in f]
    return recs


def main(out):
    recs = load(out)
    res = {"run": os.path.basename(out.rstrip("/")), "labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION",
                                                              "VIO ERROR MODEL (vio_model)", "not a flight result"]}
    gps = [r for r in recs if r.get("type") == "GpsSent"]
    lat = [(r["send_ns"] - r["src_ns"]) / 1e6 for r in gps if r.get("src_ns") and r.get("send_ns")]
    lat = [x for x in lat if 0 <= x < 5000]
    res["gps_sent"] = len(gps)
    res["latency_fused_to_gps_ms"] = {"n": len(lat), "median": round(statistics.median(lat), 2) if lat else None,
                                      "p99": round(pct(lat, 99), 2) if lat else None,
                                      "max": round(max(lat), 2) if lat else None}
    vps = [r for r in recs if r.get("type") == "VpsFix"]
    res["vps"] = {"attempts": len(vps), "accepted": sum(1 for v in vps if v.get("accepted")),
                  "reasons": {k: sum(1 for v in vps if v.get("reason") == k) for k in
                              sorted({v.get("reason") for v in vps})}}
    bit = [r for r in recs if r.get("type") == "BitState"]
    res["bit"] = {"messages": len(bit), "go_first": next((b["header"]["t_publish_ns"] for b in bit if b.get("go")), None),
                  "go_at_end": bit[-1]["go"] if bit else None,
                  "failed_at_end": [(f["name"], f["reason"]) for f in bit[-1].get("failed", [])] if bit else None}
    fused = [r for r in recs if r.get("type") == "FusedState"]
    res["fused"] = {"n": len(fused), "ladder_counts": {k: sum(1 for x in fused if x.get("ladder") == k)
                                                    for k in sorted({x.get("ladder") for x in fused if x.get("ladder")})}}
    dpath = os.path.join(out, "director.json")
    if os.path.exists(dpath):
        d = json.load(open(dpath))
        res["director"] = {k: d.get(k) for k in ("passed", "armed", "route_complete", "disarm_s", "ekf_failsafe_messages",
                                                  "max_agl_m", "stream_stop_s", "land_latency_after_stop_s", "error")}
    fpath = os.path.join(out, "faults.json")
    if os.path.exists(fpath):
        res["faults"] = json.load(open(fpath))
    with open(os.path.join(out, "gate_metrics.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1)[:3000])


if __name__ == "__main__":
    main(sys.argv[1])

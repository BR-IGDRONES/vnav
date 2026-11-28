#!/usr/bin/env python3
"""UNTESTED (Jetson only). 30-minute (default) soak logger: thermal zones, CPU/GPU load from tegrastats, memory, and the
matcher's per-call time if --matcher is given (ONNX/TensorRT). Writes one JSON line per sample to soak.jsonl.
Usage: soak_thermal.py --minutes 30 --every 5 --out soak.jsonl"""
import argparse, glob, json, os, subprocess, time

def thermal():
    out = {}
    for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        try:
            out[os.path.basename(z) + ":" + open(z + "/type").read().strip()] = int(open(z + "/temp").read()) / 1000.0
        except OSError:
            pass
    return out

def tegrastats_once():
    try:
        p = subprocess.run(["timeout", "3", "tegrastats", "--interval", "1000"], capture_output=True, text=True)
        line = (p.stdout or "").strip().splitlines()
        return line[0] if line else ""
    except OSError:
        return ""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--every", type=float, default=5.0)
    ap.add_argument("--out", default="soak.jsonl")
    a = ap.parse_args()
    t0 = time.monotonic()
    with open(a.out, "w") as f:
        while time.monotonic() - t0 < a.minutes * 60:
            rec = {"t_s": round(time.monotonic() - t0, 1), "wall": time.time(), "thermal_c": thermal(),
                   "tegrastats": tegrastats_once(), "labels": ["UNTESTED", "Jetson soak"]}
            f.write(json.dumps(rec) + "\n"); f.flush()
            time.sleep(a.every)

if __name__ == "__main__":
    main()

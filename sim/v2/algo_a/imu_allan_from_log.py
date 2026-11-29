"""Allan variance from a static bench log -> IMU noise parameters (Session 2, algo-a). Offline, read-only.

Input CSV (header 't_s,gx,gy,gz,ax,ay,az'): raw IMU samples, gyro in rad/s, accelerometer in m/s^2, static, uniform rate.
Extract it from a Cube Orange dataflash .BIN (IMU message) with docs/imu_allan_guide.md section 2.
Output (<out_dir>): allan_gyro.csv, allan_accel.csv (tau_s, adev), noise_params.json (N, K, B per axis and mean).
Usage: imu_allan_from_log.py <log.csv> <rate_hz> <out_dir>
"""
import csv
import json
import os
import sys

import numpy as np

sys.path[:0] = ["/srv/victim/vnav2-algo-a"]
from services.vio.imu_noise_model import allan_deviation, derive_params  # noqa: E402


def main(log, rate, out):
    rows = [r for r in csv.DictReader(open(log))]
    cols = {k: np.array([float(r[k]) for r in rows]) for k in ("gx", "gy", "gz", "ax", "ay", "az")}
    dur = len(rows) / rate
    taus = [t for t in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if t <= dur / 3.0]
    if len(taus) < 6:
        raise SystemExit(f"log too short for a reliable Allan curve: {dur:.0f} s (need >= 3x the longest tau)")
    res = {"rate_hz": rate, "duration_s": dur, "taus_s": taus, "axes": {}}
    os.makedirs(out, exist_ok=True)
    for kind, axes in (("gyro", ("gx", "gy", "gz")), ("accel", ("ax", "ay", "az"))):
        curves = {}
        for a in axes:
            adev = allan_deviation(cols[a], rate, taus)
            curves[a] = adev
            res["axes"][a] = derive_params(adev)
        with open(f"{out}/allan_{kind}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["tau_s"] + list(axes))
            for t in taus:
                w.writerow([t] + [curves[a].get(float(t), "") for a in axes])
        for key in ("N", "K", "B"):
            vals = [res["axes"][a][key] for a in axes if res["axes"][a][key] is not None]
            res.setdefault("mean", {}).setdefault(kind, {})[key] = float(np.mean(vals)) if vals else None
    json.dump(res, open(f"{out}/noise_params.json", "w"), indent=1)
    print(json.dumps(res["mean"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), sys.argv[3])

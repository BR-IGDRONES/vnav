"""Cube Orange dataflash .BIN -> raw IMU CSV for the Allan analysis (Session 2, algo-a). Offline, read-only.

Reads the IMU message (IMU instance chosen with --instance, default 0): TimeUS, GyrX/Y/Z (rad/s), AccX/Y/Z (m/s^2).
Writes t_s,gx,gy,gz,ax,ay,az and prints the sample rate and duration, so the rate can be checked before analysis.
Usage: imu_bin_to_csv.py <log.BIN> <out.csv> [--instance 0]
"""
import sys

import numpy as np
from pymavlink import DFReader


def main(binpath, out, instance=0):
    log = DFReader.DFReader_binary(binpath, zero_time_base=False)
    t = []
    data = []
    while True:
        msg = log.recv_match(type=["IMU"], blocking=False)
        if msg is None:
            break
        if int(getattr(msg, "I", 0)) != instance:
            continue
        t.append(msg.TimeUS * 1e-6)
        data.append((msg.GyrX, msg.GyrY, msg.GyrZ, msg.AccX, msg.AccY, msg.AccZ))
    if len(t) < 10:
        raise SystemExit(f"no IMU messages for instance {instance} in {binpath}")
    t = np.array(t)
    d = np.array(data)
    dt = np.diff(t)
    rate = 1.0 / np.median(dt)
    with open(out, "w") as fh:
        fh.write("t_s,gx,gy,gz,ax,ay,az\n")
        for i in range(len(t)):
            fh.write(f"{t[i]:.6f},{d[i,0]:.9f},{d[i,1]:.9f},{d[i,2]:.9f},{d[i,3]:.9f},{d[i,4]:.9f},{d[i,5]:.9f}\n")
    print(f"samples {len(t)}, median rate {rate:.1f} Hz, duration {t[-1]-t[0]:.0f} s, gaps > 2x median: {int(np.sum(dt > 2/rate))}")


if __name__ == "__main__":
    inst = int(sys.argv[sys.argv.index("--instance") + 1]) if "--instance" in sys.argv else 0
    main(sys.argv[1], sys.argv[2], inst)

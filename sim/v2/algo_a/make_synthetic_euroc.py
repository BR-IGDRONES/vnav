"""SYNTHETIC recording in the EuRoC/ASL layout, generated from the simulator (Session 2, algo-a). Not a field recording.

Source: a simulator flight's logged truth (inputs_outputs.jsonl rows: truth_e, truth_n, agl at 10 Hz) and the simulator's
renderer (nadir frames, 640 x 400, 20 Hz). Layout written to <out>/:
  cam0/data.csv           '#timestamp [ns],filename' (one row per frame); cam0/data/<timestamp_ns>.png (8-bit gray)
  imu0/data.csv           '#timestamp [ns],w_RS_S_x..z [rad/s],a_RS_S_x..z [m/s^2]' at 200 Hz
  gt.csv                  '#timestamp [ns],e_m,n_m,u_m' (ENU truth, 10 Hz)
  calib/                  estimator_config.yaml, kalibr_imucam_chain.yaml, kalibr_imu_chain.yaml (copies of the bridge config)
Conventions (SYNTHETIC, stated): the IMU body axes are ENU with zero attitude (no rotation, no yaw change); specific force
f = a + (0, 0, g); gyro = 0. Accelerations are finite differences of the truth path. No IMU noise is added.
"""
import csv
import json
import os
import shutil
import sys

import cv2
import numpy as np

sys.path[:0] = ["/srv/victim/vnav2-algo-a", "/srv/victim/vnav2-algo-a/sim/v2/algo_a", "/srv/victim/vnav2-algo-a/libs"]
from sim.v2 import live  # noqa: E402
from sim.v2.world import World, render_view  # noqa: E402
from attitude_render import render_attitude_crop  # noqa: E402

G = 9.81
CFG = "/srv/victim/vnav2-algo-a/sim/v2/algo_a/ov_config"


def truth_track(run):
    rows = [json.loads(x) for x in open(f"{run}/inputs_outputs.jsonl")]
    fl = [r for r in rows if r.get("phase") == "flight" and r.get("agl") is not None]
    start = next(r["t_s"] for r in fl if r["agl"] >= 100.0)
    return start, [r for r in fl if start <= r["t_s"] <= start + 30.0]


def main(run, out, seed=7, still_s=0.0):
    start, seg = truth_track(run)
    t = np.array([r["t_s"] for r in seg])
    te = np.array([r["truth_e"] for r in seg])
    tn = np.array([r["truth_n"] for r in seg])
    tu = np.array([r["agl"] for r in seg])
    if still_s > 0:
        # stationary lead-in at the first truth point (pre-motion, for the static initialiser)
        t_pre = np.arange(t[0] - still_s, t[0], 0.1)
        t = np.concatenate([t_pre, t])
        te = np.concatenate([np.full(len(t_pre), te[0]), te])
        tn = np.concatenate([np.full(len(t_pre), tn[0]), tn])
        tu = np.concatenate([np.full(len(t_pre), tu[0]), tu])
    t1 = t[-1]
    os.makedirs(f"{out}/cam0/data", exist_ok=True)
    os.makedirs(f"{out}/imu0", exist_ok=True)
    os.makedirs(f"{out}/calib", exist_ok=True)
    # ground truth, 10 Hz
    with open(f"{out}/gt.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["#timestamp [ns]", "e_m", "n_m", "u_m"])
        for i in range(len(t)):
            w.writerow([int(round(t[i] * 1e9)), f"{te[i]:.6f}", f"{tn[i]:.6f}", f"{tu[i]:.6f}"])
    # IMU at 200 Hz from the truth path (level, no rotation)
    ti = np.arange(t[0], t1, 0.005)
    dt = 0.1
    ve = np.gradient(te, dt)
    vn = np.gradient(tn, dt)
    vu = np.gradient(tu, dt)
    ae = np.gradient(ve, dt)
    an = np.gradient(vn, dt)
    au = np.gradient(vu, dt)
    with open(f"{out}/imu0/data.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["#timestamp [ns]", "w_RS_S_x [rad s^-1]", "w_RS_S_y [rad s^-1]", "w_RS_S_z [rad s^-1]",
                    "a_RS_S_x [m s^-2]", "a_RS_S_y [m s^-2]", "a_RS_S_z [m s^-2]"])
        A = np.column_stack([np.interp(ti, t, ae), np.interp(ti, t, an), np.interp(ti, t, au) + G])
        for k in range(len(ti)):
            w.writerow([int(round(ti[k] * 1e9)), 0.0, 0.0, 0.0, f"{A[k,0]:.9f}", f"{A[k,1]:.9f}", f"{A[k,2]:.9f}"])
    # frames at 20 Hz from the simulator renderer
    world = World(seed=seed)
    tf = np.arange(t[0], t1, 0.05)
    E = np.interp(tf, t, te)
    N = np.interp(tf, t, tn)
    U = np.interp(tf, t, tu)
    with open(f"{out}/cam0/data.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["#timestamp [ns]", "filename"])
        for k in range(len(tf)):
            big = render_view(world, E[k], N[k], U[k], live.F_PX, size=(800, 1280), lighting_gain=0.9,
                              lighting_offset=5.0, boresight_deg=1.5)
            img = np.ascontiguousarray(render_attitude_crop(big, np.eye(3), live.F_PX, live.CAM), dtype=np.uint8)
            ns = int(round(tf[k] * 1e9))
            cv2.imwrite(f"{out}/cam0/data/{ns}.png", img)
            w.writerow([ns, f"{ns}.png"])
    for f in ("kalibr_imucam_chain.yaml", "kalibr_imu_chain.yaml", "estimator_config.yaml"):
        shutil.copy(f"{CFG}/{f}", f"{out}/calib/{f}")
    meta = {"kind": "SYNTHETIC", "source_run": run, "window_start_s": float(start), "still_lead_in_s": still_s, "duration_s": float(t1 - t[0]),
            "frames": int(len(tf)), "imu_hz": 200, "frame_hz": 20, "gt_hz": 10,
            "conventions": "IMU body = ENU, zero attitude, gyro 0, no IMU noise; truth from the simulator flight"}
    json.dump(meta, open(f"{out}/synthetic_meta.json", "w"), indent=1)
    print("wrote", meta)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], still_s=float(sys.argv[3]) if len(sys.argv) > 3 else 0.0)

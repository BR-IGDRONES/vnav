"""Offline VIO replay (Session 2, algo-a): feeds a recording in the EuRoC/ASL layout through the OpenVINS bridge.

Usage:
  vio_replay.py <recording_dir> [--calib <estimator_config.yaml>] [--bridge <ov_bridge binary>] [--out <dir>]
Inputs (<recording_dir>): cam0/data.csv + cam0/data/*.png, imu0/data.csv (>= 200 Hz), gt.csv (ENU truth, '#timestamp [ns],e_m,n_m,u_m').
Outputs (<out>, default <recording_dir>/replay/): trajectory.csv (time, OV position, initialised, features),
  report.json (initialisation time, feature counts, alignment, drift per distance, heading drift).
The bridge must be the diagnostic build (OV_FEATCOUNT) to report feature counts; otherwise they are reported as unknown.
Frames are read as 8-bit gray. The calibration YAML must match the recording's camera (intrinsics, resolution).
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys

import numpy as np

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))]
from vio_replay_metrics import align_2d, drift_report  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def read_imu(path):
    rows = []
    with open(path) as fh:
        for r in csv.reader(fh):
            if not r or r[0].startswith("#"):
                continue
            rows.append((int(r[0]) * 1e-9, [float(x) for x in r[1:4]], [float(x) for x in r[4:7]]))
    return rows


def read_frames(path):
    out = []
    with open(path) as fh:
        for r in csv.reader(fh):
            if not r or r[0].startswith("#"):
                continue
            out.append((int(r[0]) * 1e-9, r[1]))
    return out


def read_gt(path):
    rows = []
    with open(path) as fh:
        for r in csv.reader(fh):
            if not r or r[0].startswith("#"):
                continue
            rows.append((int(r[0]) * 1e-9, float(r[1]), float(r[2])))
    return np.array(rows)


def run_bridge(rec, bridge, calib, log_path, depth=False):
    import cv2
    frames = read_frames(f"{rec}/cam0/data.csv")
    imu = read_imu(f"{rec}/imu0/data.csv")
    h, w = cv2.imread(f"{rec}/cam0/data/{frames[0][1]}", cv2.IMREAD_GRAYSCALE).shape
    log = open(log_path, "w")
    args = [bridge, calib, str(w), str(h)] + (["depth"] if depth else [])
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
    traj = []
    depths = []
    k = 0
    try:
        for t, name in frames:
            batch = []
            while k < len(imu) and imu[k][0] <= t:
                tt, g, a = imu[k]
                batch.append(f"I {tt:.6f} {g[0]:.9f} {g[1]:.9f} {g[2]:.9f} {a[0]:.9f} {a[1]:.9f} {a[2]:.9f}\n")
                k += 1
            if batch:
                p.stdin.write("".join(batch).encode())
            img = cv2.imread(f"{rec}/cam0/data/{name}", cv2.IMREAD_GRAYSCALE)
            data = np.ascontiguousarray(img, dtype=np.uint8).tobytes()
            p.stdin.write(f"C {t:.6f} {len(data)}\n".encode() + data)
            p.stdin.flush()
            line = p.stdout.readline().decode().split()
            if not line or line[0] != "P":
                raise RuntimeError(f"bridge reply missing at t={t}: {line}")
            init = int(line[9])
            nfeat = int(line[10]) if len(line) > 10 else -1
            traj.append((t, float(line[2]), float(line[3]), float(line[4]), init, nfeat))
            if depth:
                head = p.stdout.readline().decode().split()
                if not head or head[0] != "D":
                    raise RuntimeError(f"depth block missing at t={t}: {head}")
                for _ in range(int(head[1])):
                    fid, x, y, z = p.stdout.readline().decode().split()
                    depths.append((t, int(fid), float(x), float(y), float(z)))
        p.stdin.write(b"Q\n")
        p.stdin.flush()
        p.wait(timeout=60)
        if p.poll() not in (None, 0):
            raise RuntimeError(f"bridge exited with status {p.returncode}; see {log_path}")
    finally:
        if p.poll() is None:
            p.kill()
        log.close()
    return traj, depths


def analyse(traj, gt):
    tr = np.array([(t, x, y, z, i, n) for t, x, y, z, i, n in traj])
    t0 = tr[0, 0]
    init_idx = np.nonzero(tr[:, 4] > 0.5)[0]
    rep = {"frames": int(len(tr)), "frame_t0_s": float(t0)}
    nf = tr[:, 5]
    rep["features"] = {"known": bool(np.any(nf >= 0)), "median": float(np.median(nf)) if np.any(nf >= 0) else None,
                       "min": float(nf.min()), "max": float(nf.max())}
    if len(init_idx) == 0:
        rep["initialised"] = False
        rep["init_time_s"] = None
        rep["alignment"] = None
        rep["note"] = "NOT INITIALISED: no pose with initialised=1; no trajectory metrics"
        return rep
    rep["initialised"] = True
    rep["init_time_s"] = float(tr[init_idx[0], 0] - t0)
    post = tr[init_idx[0]:]
    gt_t = gt[:, 0]
    gx = np.interp(post[:, 0], gt_t, gt[:, 1])
    gy = np.interp(post[:, 0], gt_t, gt[:, 2])
    gt_xy = np.column_stack([gx, gy])
    est_xy = post[:, 1:3]
    R, tvec, yaw = align_2d(est_xy, gt_xy)
    resid = np.linalg.norm(est_xy @ R.T + tvec - gt_xy, axis=1)
    rep["alignment"] = {"yaw_deg": math.degrees(yaw), "rms_residual_m": float(np.sqrt(np.mean(resid ** 2))),
                        "samples": int(len(post))}
    rep["drift"] = drift_report(est_xy, gt_xy)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recording")
    ap.add_argument("--calib", default=os.path.join(HERE, "ov_config", "estimator_config.yaml"))
    ap.add_argument("--bridge", default=os.path.join(HERE, "ov_bridge", "ov_bridge_diag"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--depth", action="store_true", help="also output the SLAM feature depths (body frame) to depths.csv")
    a = ap.parse_args()
    out = a.out or os.path.join(a.recording, "replay")
    os.makedirs(out, exist_ok=True)
    traj, depths = run_bridge(a.recording, a.bridge, a.calib, os.path.join(out, "bridge_stderr.log"), depth=a.depth)
    if a.depth:
        with open(os.path.join(out, "depths.csv"), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["t_s", "feature_id", "x_body_m", "y_body_m", "z_body_m"])
            for row in depths:
                w.writerow(row)
    with open(os.path.join(out, "trajectory.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t_s", "x_ov_m", "y_ov_m", "z_ov_m", "initialised", "features"])
        for row in traj:
            w.writerow(row)
    gt = read_gt(f"{a.recording}/gt.csv")
    rep = analyse(traj, gt)
    meta = os.path.join(a.recording, "synthetic_meta.json")
    rep["recording_kind"] = json.load(open(meta))["kind"] if os.path.exists(meta) else "FIELD (no synthetic_meta.json)"
    json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()

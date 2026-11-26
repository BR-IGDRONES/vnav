"""Offline VPS on real drone footage (prototype, 26 Nov 2026). Tested on SYNTHETIC DJI-shaped data only.

Inputs
  --video   the downward video (any format OpenCV reads, H.264 mp4 typical)
  --srt     the DJI-style .SRT log: latitude, longitude, rel_alt and (if present) gb_yaw per frame
  --map     a map package made with scripts/make_dji_synthetic.py or src/vnav_map.build_package
            (for real use: a package built from LICENSED imagery, see docs/imagery_sources_india.md)
  --focal-px  the camera focal length in pixels at the video resolution (from the camera's calibration;
            NOT guessed: pass it explicitly)
Method (stated assumptions)
  * the camera looks straight down (gimbal pitch -90); the frame is rotated by the logged yaw to north-up
    (sign set by --yaw-sign; checked on the synthetic data);
  * the position prior is the logged GPS with --prior-sigma-m (test mode: VPS is judged against the GPS it
    was given as a prior, so the prior is labelled; a GPS-denied test needs --prior-from-gps off and a start fix);
  * one VPS attempt per --step-s seconds; the localisation is vnav_vps.localize (SIFT + RANSAC, same code as the
    simulation).
Outputs (in --out): fixes.csv (per attempt) and summary.json (match rate, error vs logged GPS, labels).
"""
import argparse, bisect, csv, json, math, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import cv2
import numpy as np
import vnav_map
import vnav_vps as vp

_BLOCK = re.compile(r"(\d{2}):(\d{2}):(\d{2}),(\d{3}) -->")


def parse_srt(path):
    """Returns sorted list of dicts: t (s), lat, lon, rel_alt, yaw (deg or None)."""
    text = open(path, encoding="utf-8", errors="replace").read()
    rows = []
    for block in re.split(r"\n\s*\n", text.strip()):
        m = _BLOCK.search(block)
        if not m:
            continue
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000.0
        def val(name):
            mm = re.search(name + r":\s*(-?\d+\.?\d*)", block)
            return float(mm.group(1)) if mm else None
        lat, lon = val("latitude"), val("longitude")
        if lat is None or lon is None:
            continue
        rows.append({"t": t, "lat": lat, "lon": lon, "rel_alt": val("rel_alt"), "yaw": val("gb_yaw")})
    rows.sort(key=lambda r: r["t"])
    return rows


def interp_at(rows, t):
    ts = [r["t"] for r in rows]
    i = bisect.bisect_left(ts, t)
    if i <= 0:
        return rows[0]
    if i >= len(rows):
        return rows[-1]
    a, b = rows[i - 1], rows[i]
    w = (t - a["t"]) / max(1e-9, b["t"] - a["t"])
    out = {"t": t}
    for k in ("lat", "lon", "rel_alt"):
        out[k] = a[k] + w * (b[k] - a[k]) if a[k] is not None and b[k] is not None else None
    out["yaw"] = a["yaw"] if w < 0.5 else b["yaw"]
    return out


def rotate_north_up(gray, yaw_deg, sign):
    h, w = gray.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), sign * yaw_deg, 1.0)
    return cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--srt", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--focal-px", type=float, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--step-s", type=float, default=2.0)
    ap.add_argument("--prior-sigma-m", type=float, default=15.0)
    ap.add_argument("--yaw-sign", type=float, default=1.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    meta, mapframe = vnav_map.load_package(a.map)
    raster = vnav_map.load_raster(a.map, meta)
    map_r = float(meta["metres_per_px"])
    E0, N_top = float(meta["E0_m"]), float(meta["N_top_m"])
    rows = parse_srt(a.srt)
    if not rows:
        raise SystemExit("no GPS rows in the SRT file")
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit("cannot open the video")
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    prof = {"intrinsics": {"fx_px": a.focal_px}, "config": {"width": W, "height": H}}
    matcher = vp.SiftMatcher()
    fixes = []
    t = rows[0]["t"]
    t_end = rows[-1]["t"]
    while t <= t_end:
        cap.set(cv2.CAP_PROP_POS_MSEC, (t - rows[0]["t"]) * 1000.0)
        ok, bgr = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        g = interp_at(rows, t)
        E_gps, N_gps, _ = mapframe.enu.from_geodetic(g["lat"], g["lon"], 0.0)
        agl = g["rel_alt"] if g["rel_alt"] else 150.0
        if g["yaw"] is not None:
            gray = rotate_north_up(gray, g["yaw"], a.yaw_sign)
        t_ns = int(t * 1e9)
        fix = vp.localize(gray, t_ns, agl, prof, map_r, raster, E0, N_top, (E_gps, N_gps),
                          a.prior_sigma_m, matcher=matcher)
        err = math.hypot(fix.E - E_gps, fix.N - N_gps) if fix.accepted else float("nan")
        fixes.append({"t_s": round(t, 2), "agl_m": round(agl, 1), "yaw_deg": g["yaw"], "accepted": fix.accepted,
                      "reason": fix.reason, "inliers": fix.inliers, "E_fix": round(fix.E, 2) if fix.accepted else "",
                      "N_fix": round(fix.N, 2) if fix.accepted else "", "E_gps": round(E_gps, 2),
                      "N_gps": round(N_gps, 2), "err_vs_gps_m": round(err, 2) if fix.accepted else ""})
        t += a.step_s
    cap.release()
    with open(os.path.join(a.out, "fixes.csv"), "w", newline="") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(fixes[0].keys()))
        wtr.writeheader(); wtr.writerows(fixes)
    acc = [f for f in fixes if f["accepted"]]
    errs = sorted(float(f["err_vs_gps_m"]) for f in acc)
    summary = {
        "attempts": len(fixes), "accepted": len(acc),
        "match_rate": round(len(acc) / max(1, len(fixes)), 3),
        "reasons": {r: sum(1 for f in fixes if f["reason"] == r) for r in set(f["reason"] for f in fixes)},
        "error_vs_logged_gps_m": {"median": round(errs[len(errs) // 2], 2) if errs else None,
                                  "p95": round(errs[int(0.95 * (len(errs) - 1))], 2) if errs else None,
                                  "max": round(errs[-1], 2) if errs else None},
        "labels": ["PROTOTYPE", "tested on SYNTHETIC DJI-shaped data only (no real footage yet)",
                   "error is against the logged GPS (test mode prior)", f"focal {a.focal_px} px (input, not verified)"],
        "map_package": a.map, "map_metres_per_px": map_r, "video_px": [W, H],
        "yaw_sign": a.yaw_sign, "prior_sigma_m": a.prior_sigma_m,
    }
    with open(os.path.join(a.out, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

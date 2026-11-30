"""
Camera calibration tooling (camera-agnostic). Nothing here is hardcoded to the IMX477 or the 35 mm lens:
image size, board and model come from arguments or from the active profile.

Board  : ChArUco, 7 x 5 squares, 50 mm squares, 37 mm markers, DICT_4X4_50 (see BOARD_SPEC).
Detect : cv2.aruco.CharucoDetector (sub-pixel corners).
Fit    : cv2.calibrateCamera with the standard model (k1,k2,p1,p2,k3) or the rational model (k1..k6).
Check  : held-out views (reprojection with fixed intrinsics), straight-line residuals, corner coverage.
Output : versioned YAML. Envelope: turns a calibration into a camera profile (Master Guide Module H).
"""
import datetime as dt
import json
import math
import os

import cv2
import numpy as np
import yaml

BOARD_SPEC = {"squares_x": 7, "squares_y": 5, "square_mm": 50.0, "marker_mm": 37.0, "dictionary": "DICT_4X4_50"}


def make_board():
    ad = cv2.aruco
    d = ad.getPredefinedDictionary(getattr(ad, BOARD_SPEC["dictionary"]))
    return ad.CharucoBoard((BOARD_SPEC["squares_x"], BOARD_SPEC["squares_y"]),
                           BOARD_SPEC["square_mm"] / 1000.0, BOARD_SPEC["marker_mm"] / 1000.0, d)


def load_calibration_session(session_dir: str):
    """Load and validate a captured calibration session without modifying it.

    Raises ValueError with the offending metadata/image path for incomplete or
    corrupt sessions instead of passing a None image into OpenCV calibration.
    """
    index_path = os.path.join(session_dir, "index.json")
    try:
        with open(index_path, encoding="utf-8") as fh:
            index = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read calibration index {index_path}: {exc}") from exc
    meta = index.get("meta") if isinstance(index, dict) else None
    frames = index.get("frames") if isinstance(index, dict) else None
    if not isinstance(meta, dict) or not isinstance(frames, list) or not frames:
        raise ValueError("calibration index must contain a meta object and non-empty frames list")
    expected = meta.get("size")
    if not isinstance(expected, list) or len(expected) != 2 or not all(isinstance(x, int) and x > 0 for x in expected):
        raise ValueError("calibration index meta.size must be [width, height] positive integers")
    images = []
    for n, row in enumerate(frames):
        name = row.get("file") if isinstance(row, dict) else None
        if not isinstance(name, str) or not name or os.path.isabs(name) or ".." in name.split(os.sep):
            raise ValueError(f"invalid relative image path at frames[{n}]")
        path = os.path.join(session_dir, name)
        image = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError(f"missing or undecodable calibration image: {path}")
        if image.dtype != np.uint8 or image.shape != (expected[1], expected[0]):
            raise ValueError(f"calibration image shape/dtype mismatch: {path}; got {image.shape}/{image.dtype}, expected {(expected[1], expected[0])}/uint8")
        for key in ("pts_ns", "seq"):
            if key in row and (not isinstance(row[key], int) or row[key] < 0):
                raise ValueError(f"invalid {key} in frames[{n}]")
        images.append(image)
    if "frames_kept" in meta and meta["frames_kept"] != len(images):
        raise ValueError(f"frames_kept={meta['frames_kept']} but index lists {len(images)} images")
    return meta, images


def render_board_png(path, dpi=300, margin_mm=10.0):
    """Printable board PNG at exact physical scale. Metadata: dpi. Returns pixel size.
    Print at 100 % (no 'fit to page'). Check the scale with a ruler before use."""
    board = make_board()
    w_mm = BOARD_SPEC["squares_x"] * BOARD_SPEC["square_mm"] + 2 * margin_mm
    h_mm = BOARD_SPEC["squares_y"] * BOARD_SPEC["square_mm"] + 2 * margin_mm
    px_per_mm = dpi / 25.4
    w_px, h_px = int(round(w_mm * px_per_mm)), int(round(h_mm * px_per_mm))
    board_px = (int(round(BOARD_SPEC["squares_x"] * BOARD_SPEC["square_mm"] * px_per_mm)),
                int(round(BOARD_SPEC["squares_y"] * BOARD_SPEC["square_mm"] * px_per_mm)))
    img = board.generateImage(board_px, marginSize=0, borderBits=1)
    canvas = np.full((h_px, w_px), 255, np.uint8)
    x0 = int(round(margin_mm * px_per_mm)); y0 = int(round(margin_mm * px_per_mm))
    canvas[y0:y0 + img.shape[0], x0:x0 + img.shape[1]] = img
    cv2.imwrite(path, canvas)
    return {"width_px": w_px, "height_px": h_px, "dpi": dpi, "board_width_mm": BOARD_SPEC["squares_x"] * BOARD_SPEC["square_mm"]}


def detect(gray, board=None):
    """Returns (object_points Nx3, image_points Nx2, ids) or None if fewer than 6 corners."""
    board = board or make_board()
    det = cv2.aruco.CharucoDetector(board)
    cc, ci, _, _ = det.detectBoard(gray)
    if ci is None or len(ci) < 6:
        return None
    ids = ci.reshape(-1)
    obj = board.getChessboardCorners()[ids].astype(np.float32)
    img = cc.reshape(-1, 2).astype(np.float32)
    return obj, img, ids


def calibrate(views, image_size, rational=False):
    """views: list of (obj Nx3, img Nx2). Returns dict with K, D, rms, per-view errors."""
    flags = cv2.CALIB_RATIONAL_MODEL if rational else 0
    obj = [o for o, _ in views]; img = [i for _, i in views]
    rms, K, D, rvecs, tvecs = cv2.calibrateCamera(obj, img, image_size, None, None, flags=flags)
    per_view = []
    for o, i, rv, tv in zip(obj, img, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, rv, tv, K, D)
        per_view.append(float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - i) ** 2, axis=1)))))
    return {"K": K, "D": D.reshape(-1), "rms": float(rms), "per_view_rms": per_view, "model": "rational" if rational else "standard"}


def holdout_error(K, D, views):
    """Reprojection RMS on views NOT used for fitting, with fixed intrinsics (solvePnP per view)."""
    errs = []
    for o, i in views:
        ok, rv, tv = cv2.solvePnP(o, i, K, D, flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            continue
        proj, _ = cv2.projectPoints(o, rv, tv, K, D)
        errs.append(float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - i) ** 2, axis=1)))))
    return float(np.mean(errs)) if errs else None, errs


def straight_line_residual(K, D, image_pts_rows, image_size=None):
    """Board rows should be straight. image_pts_rows: list of Nx2 arrays (one per board row, distorted).
    Returns RMS px residual of straight-line fits, before and after undistortion."""
    def rms_line(pts):
        pts = pts.reshape(-1, 2).astype(np.float64)
        c = pts.mean(axis=0)
        _, _, vt = np.linalg.svd(pts - c)
        d = (pts - c) @ vt[1]
        return float(np.sqrt(np.mean(d * d)))
    before = [rms_line(r) for r in image_pts_rows if len(r) >= 3]
    und = []
    for r in image_pts_rows:
        if len(r) < 3:
            continue
        u = cv2.undistortPoints(r.reshape(-1, 1, 2).astype(np.float64), K, D, P=K).reshape(-1, 2)
        und.append(rms_line(u))
    return {"before_px": float(np.mean(before)) if before else None, "after_px": float(np.mean(und)) if und else None}


def board_rows(ids):
    """Group board corner ids into rows (inner corners per row = squares_x - 1)."""
    nx = BOARD_SPEC["squares_x"] - 1
    rows = {}
    for k, cid in enumerate(ids):
        rows.setdefault(int(cid) // nx, []).append(k)
    return [np.array(v) for _, v in sorted(rows.items())]


def coverage(points_list, image_size, grid=(8, 6)):
    """Fraction of grid cells that received at least one corner, plus the count map."""
    w, h = image_size
    gx, gy = grid
    cnt = np.zeros((gy, gx), int)
    for pts in points_list:
        for x, y in pts.reshape(-1, 2):
            cx = min(gx - 1, max(0, int(x * gx / w))); cy = min(gy - 1, max(0, int(y * gy / h)))
            cnt[cy, cx] += 1
    return {"cells_covered_share": float(np.mean(cnt > 0)), "count_map": cnt.tolist()}


def coverage_png(points_list, image_size, path, grid=(8, 6)):
    w, h = image_size
    acc = np.zeros((h, w), np.float32)
    for pts in points_list:
        for x, y in pts.reshape(-1, 2):
            if 0 <= int(y) < h and 0 <= int(x) < w:
                acc[int(y), int(x)] += 1
    acc = cv2.GaussianBlur(acc, (0, 0), 15)
    heat = cv2.applyColorMap(np.uint8(255 * acc / max(acc.max(), 1e-9)), cv2.COLORMAP_JET)
    cv2.imwrite(path, heat)


def write_calibration_yaml(path, meta, result, holdout, straight, cov):
    data = {
        "version": 1,
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "meta": meta,                                     # mode, resolution, lens, focus, aperture, profile id, calibration images
        "model": result["model"],
        "image_size": meta["image_size"],
        "K": [[float(v) for v in row] for row in result["K"]],
        "D": [float(v) for v in result["D"]],
        "fit_rms_px": round(result["rms"], 4),
        "holdout_rms_px": None if holdout is None else round(holdout, 4),
        "straight_line_px": straight,
        "coverage": {"cells_covered_share": cov["cells_covered_share"], "count_map": cov["count_map"]},
        "n_views_fit": meta.get("n_views_fit"), "n_views_holdout": meta.get("n_views_holdout"),
        "uncalibrated": False,
    }
    with open(path, "w") as fh:
        yaml.safe_dump(data, fh, sort_keys=False)
    return data


def envelope_from_calibration(K, prof):
    """Module H formulas with the calibrated focal length in pixels. Returns the envelope block."""
    fpx = float(K[0][0])
    W = prof["config"]["width"]
    res = {"f_px_calibrated": round(fpx, 2)}
    h_min = 200.0 * fpx / W                         # footprint of 200 m across 1920 px in mode 2 (1920 px wide)
    res["vps_lower_agl_m_footprint_200m"] = round(h_min, 1)
    for r in (0.5, 1.0):
        res[f"vps_upper_agl_m_{r}mpx"] = round(r * fpx, 1)
    res["blur_speed_limit_m_s"] = {}
    texp = prof["config"]["exposure_cap_ms"] / 1000.0
    for agl in (100, 200, 400):
        gsd = agl / fpx
        res["blur_speed_limit_m_s"][f"agl_{agl}m_exposure_cap"] = round(gsd / texp, 2)
    return res


def write_profile_from_calibration(calib_yaml_path, base_profile, out_dir, profile_id, approval,
                                   evidence):
    """Creates a profile folder from a calibration. approval must be one of the three levels."""
    with open(calib_yaml_path) as fh:
        c = yaml.safe_load(fh)
    prof = json.loads(json.dumps(base_profile))           # deep copy
    prof["profile_id"] = profile_id
    prof["version"] = 2
    prof["approval_level"] = approval
    prof["created"] = dt.date.today().isoformat()
    K = c["K"]
    prof["intrinsics"] = {"model": c["model"], "fx_px": K[0][0], "fy_px": K[1][1], "cx_px": K[0][2], "cy_px": K[1][2],
                          "distortion": {"coefficients": c["D"]}, "reprojection_error_px": c["fit_rms_px"],
                          "holdout_rms_px": c["holdout_rms_px"], "validated": c["holdout_rms_px"] is not None}
    prof["calibration_status"] = c.get("calibration_status", "calibrated" if approval.startswith("bench") else "not calibrated")
    prof["envelope"] = envelope_from_calibration(K, prof)
    prof["evidence"] = evidence
    synthetic = str((c.get("meta") or {}).get("profile_id", "")).startswith("SYNTHETIC")
    prof["synthetic"] = synthetic
    if synthetic:
        prof["use"] = "SYNTHETIC calibration test (rendered views). Tooling proof only. Not a real camera."
    d = os.path.join(out_dir, profile_id); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "profile.yaml"), "w") as fh:
        yaml.safe_dump(prof, fh, sort_keys=False, allow_unicode=True)
    with open(os.path.join(d, "calibration.yaml"), "w") as fh:
        yaml.safe_dump(c, fh, sort_keys=False)
    return d


def passes_bench_criteria(calib, straight, n_holdout):
    """Pass criteria for bench-verified (MoP v2.0, decision C1, 23 Nov 2026):
    reprojection error below 0.5 px on the calibration images AND below 0.5 px on held-out images,
    at least 10 held-out views, straight lines improved."""
    ok_fit = calib["fit_rms_px"] is not None and calib["fit_rms_px"] < 0.5
    ok_hold = calib["holdout_rms_px"] is not None and calib["holdout_rms_px"] < 0.5 and n_holdout >= 10
    ok_line = straight["before_px"] is not None and straight["after_px"] is not None and straight["after_px"] < straight["before_px"]
    return {"fit_rms_lt_0.5": ok_fit, "holdout_rms_lt_0.5_and_10_views": ok_hold, "straight_lines_improved": ok_line,
            "passed": bool(ok_fit and ok_hold and ok_line)}


# ---------------------------------------------------------------- synthetic rendering (test only)
BOARD_PX_PER_MM = 4.0
RENDER_SHIFT_PX = 0.35


def _board_template():
    board = make_board()
    w = int(BOARD_SPEC["squares_x"] * BOARD_SPEC["square_mm"] * BOARD_PX_PER_MM)
    h = int(BOARD_SPEC["squares_y"] * BOARD_SPEC["square_mm"] * BOARD_PX_PER_MM)
    return board.generateImage((w, h), marginSize=0, borderBits=1)


def render_view(template, K, D, rvec, tvec, size, noise_sd=1.5, seed=0):
    """Ideal pinhole warp of the board template, then distortion D applied by remapping.
    Board origin and axes follow the ChArUco board object points (metres, X right, Y down)."""
    w, h = size
    R, _ = cv2.Rodrigues(np.asarray(rvec, np.float64).reshape(3, 1))
    M = np.hstack([R[:, :2], np.asarray(tvec, np.float64).reshape(3, 1)])
    k = 1.0 / (BOARD_PX_PER_MM * 1000.0)
    # template pixel u covers [u, u+1): its centre is u + 0.5 (pixel-centre convention of the warp)
    S = np.array([[k, 0.0, -0.5 * k], [0.0, k, -0.5 * k], [0.0, 0.0, 1.0]])
    Hp = np.asarray(K, np.float64) @ M @ S
    # empirical renderer convention (measured with the detector on clean renders, 20 Nov 2026):
    # detected corners sit about +0.33 px from the ground-truth projection; shifting by -0.35 px
    # removes the bias, leaving the detector's own precision (about 0.4 px rms at this board size)
    Hp = np.array([[1, 0, -RENDER_SHIFT_PX], [0, 1, -RENDER_SHIFT_PX], [0, 0, 1]], np.float64) @ Hp
    ideal = cv2.warpPerspective(template, Hp, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
    # distortion: for every distorted pixel, find the ideal pixel that maps to it
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64))
    grid = np.stack([gx.ravel(), gy.ravel()], axis=1).reshape(-1, 1, 2)
    und = cv2.undistortPoints(grid, np.asarray(K, np.float64), np.asarray(D, np.float64), P=np.asarray(K, np.float64))
    mx = und.reshape(h, w, 2)[..., 0].astype(np.float32); my = und.reshape(h, w, 2)[..., 1].astype(np.float32)
    dist = cv2.remap(ideal, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    rng = np.random.default_rng(seed)
    dist = cv2.GaussianBlur(dist, (0, 0), 0.6).astype(np.float32)
    dist += rng.normal(0, noise_sd, dist.shape).astype(np.float32)
    return np.clip(dist, 0, 255).astype(np.uint8)


def random_pose(rng, z_range=(0.9, 1.4), size=(960, 540), K=None):
    """Random board pose in front of the camera with the board fully inside the image (test use)."""
    fx = K[0][0]; cx, cy = K[0][2], K[1][2]
    rx, ry, rz = rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), rng.uniform(-0.15, 0.15)
    rvec = np.array([rx, ry, rz])
    z = rng.uniform(*z_range)
    bw = BOARD_SPEC["squares_x"] * BOARD_SPEC["square_mm"] / 1000.0
    bh = BOARD_SPEC["squares_y"] * BOARD_SPEC["square_mm"] / 1000.0
    # place board centre so that it projects inside the image, with margin
    max_dx = (size[0] / 2 - 0.5 * fx * bw / z - 40) / fx * z
    max_dy = (size[1] / 2 - 0.5 * fx * bh / z - 40) / fx * z
    tx = rng.uniform(-max(max_dx, 0), max(max_dx, 0)) - bw / 2
    ty = rng.uniform(-max(max_dy, 0), max(max_dy, 0)) - bh / 2
    return rvec, np.array([tx, ty, z])


# ---------------------------------------------------------------- end-to-end pipeline (camera-agnostic)
def run_pipeline(gray_images, image_size, out_dir, meta, holdout_every=3, min_corners=12):
    """gray_images: list of uint8 images. Splits views (every `holdout_every`-th view is held out),
    fits standard and rational models on the fit views, checks held-out views with the standard model,
    writes calibration YAML, coverage PNG and a JSON report. Returns the report dict."""
    os.makedirs(out_dir, exist_ok=True)
    board = make_board()
    views = []; idx = []
    for k, g in enumerate(gray_images):
        d = detect(g, board)
        if d is not None and len(d[2]) >= min_corners:
            views.append((d[0], d[1])); idx.append(k)
    report = {"images": len(gray_images), "usable_views": len(views), "detection_rate": round(len(views) / max(1, len(gray_images)), 3)}
    if len(views) < 10:
        report["error"] = "fewer than 10 usable views"
        with open(os.path.join(out_dir, "report.json"), "w") as fh:
            json.dump(report, fh, indent=2)
        return report
    fit = [v for j, v in enumerate(views) if j % holdout_every != 0]
    hold = [v for j, v in enumerate(views) if j % holdout_every == 0]
    std = calibrate(fit, image_size, rational=False)
    rat = calibrate(fit, image_size, rational=True)
    hold_std, hold_errs = holdout_error(std["K"], std["D"], hold)
    hold_rat, _ = holdout_error(rat["K"], rat["D"], hold)
    # straight-line check on held-out views, using the standard model
    rows_before = []
    for o, i in hold:
        for r in board_rows(_ids_for(o, board)):
            rows_before.append(i[r])
    straight = straight_line_residual(std["K"], std["D"], rows_before)
    cov = coverage([v[1] for v in views], image_size)
    coverage_png([v[1] for v in views], image_size, os.path.join(out_dir, "coverage.png"))
    meta = dict(meta, image_size=list(image_size), n_views_fit=len(fit), n_views_holdout=len(hold))
    calib = write_calibration_yaml(os.path.join(out_dir, "calibration_standard.yaml"), dict(meta, model="standard"),
                                   std, hold_std, straight, cov)
    write_calibration_yaml(os.path.join(out_dir, "calibration_rational.yaml"), dict(meta, model="rational"),
                           rat, hold_rat, straight, cov)
    crit = passes_bench_criteria(calib, straight, len(hold))
    report.update({
        "fit_views": len(fit), "holdout_views": len(hold),
        "standard": {"K": std["K"].tolist(), "D": std["D"].tolist(), "fit_rms_px": round(std["rms"], 4), "holdout_rms_px": round(hold_std, 4) if hold_std is not None else None},
        "rational": {"K": rat["K"].tolist(), "D": rat["D"].tolist(), "fit_rms_px": round(rat["rms"], 4), "holdout_rms_px": round(hold_rat, 4) if hold_rat is not None else None},
        "straight_line_px": straight, "coverage": {"cells_covered_share": cov["cells_covered_share"]},
        "criteria_standard": crit,
    })
    with open(os.path.join(out_dir, "report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    return report


def _ids_for(obj, board):
    """Map object points back to board corner ids (for row grouping)."""
    all_obj = board.getChessboardCorners()
    ids = []
    for p in obj:
        d = np.linalg.norm(all_obj - p, axis=1)
        ids.append(int(np.argmin(d)))
    return np.array(ids)

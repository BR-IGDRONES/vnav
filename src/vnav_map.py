"""
Module A: map package builder (Master Guide Module A).

A map package is a folder:
  metadata.json          projection, origin (WGS84), scale, tile grid, imagery source and licence, created, checksums
  tiles/tile_rRRR_cCCC.png   overlapping tiles (uint8 gray), row/col index from the north-west corner
  descriptors.npz        per-tile global descriptor (interim: normalised 32x32 thumbnail) for coarse search
  matchability.json      route segments and their matchability scores (filled by score_route)

Projection: local ENU about an origin (lat0, lon0) via src/vnav_geo.py. The map raster is north-up:
x = (E - E0) / r, y = (N_top - N) / r, with r = metres per pixel.

Imagery licence is recorded, not assumed. The synthetic world is labelled SYNTHETIC and must not be
shipped as a map of a real place.
"""
import datetime as dt
import hashlib
import json
import math
import os

import cv2
import numpy as np

import vnav_geo

TILE = 512
OVERLAP = 0.5


class MapFrame:
    """Raster <-> ENU <-> WGS84 mapping for one map package."""

    def __init__(self, lat0, lon0, E0, N_top, r):
        self.lat0, self.lon0 = float(lat0), float(lon0)
        self.E0, self.N_top, self.r = float(E0), float(N_top), float(r)
        self.enu = vnav_geo.LocalENU(self.lat0, self.lon0, 0.0)

    def px_to_en(self, x, y):
        return self.E0 + x * self.r, self.N_top - y * self.r

    def en_to_px(self, E, N):
        return (E - self.E0) / self.r, (self.N_top - N) / self.r

    def px_to_wgs84(self, x, y):
        E, N = self.px_to_en(x, y)
        lat, lon, _ = self.enu.to_geodetic(E, N, 0.0)
        return lat, lon

    def wgs84_to_px(self, lat, lon):
        E, N, _ = self.enu.from_geodetic(lat, lon, 0.0)
        return self.en_to_px(E, N)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tile_grid(width, height):
    step = int(TILE * (1 - OVERLAP))
    xs = list(range(0, max(1, width - TILE) + 1, step))
    ys = list(range(0, max(1, height - TILE) + 1, step))
    if xs[-1] + TILE < width:
        xs.append(width - TILE)
    if ys[-1] + TILE < height:
        ys.append(height - TILE)
    return xs, ys


def build_package(raster, frame, out_dir, imagery_source, licence, synthetic, created=None):
    """raster: uint8 HxW. frame: MapFrame. Writes the package and returns metadata dict."""
    os.makedirs(os.path.join(out_dir, "tiles"), exist_ok=True)
    h, w = raster.shape
    xs, ys = tile_grid(w, h)
    entries = []; descs = []; names = []
    for ri, y0 in enumerate(ys):
        for ci, x0 in enumerate(xs):
            t = raster[y0:y0 + TILE, x0:x0 + TILE]
            name = f"tile_r{ri:03d}_c{ci:03d}.png"
            p = os.path.join(out_dir, "tiles", name)
            cv2.imwrite(p, t)
            thumb = cv2.resize(t, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
            thumb = (thumb - thumb.mean()) / (thumb.std() + 1e-6)
            descs.append(thumb); names.append(name)
            entries.append({"file": f"tiles/{name}", "row": ri, "col": ci, "x0_px": int(x0), "y0_px": int(y0),
                            "sha256": _sha256(p),
                            "E_min": frame.px_to_en(x0, y0 + TILE)[0], "N_max": frame.px_to_en(x0, y0)[1],
                            "E_max": frame.px_to_en(x0 + TILE, y0)[0], "N_min": frame.px_to_en(x0 + TILE, y0 + TILE)[1]})
    np.savez(os.path.join(out_dir, "descriptors.npz"), descriptors=np.stack(descs), names=np.array(names))
    meta = {
        "module": "A", "version": 1,
        "created": created or dt.datetime.now().isoformat(timespec="seconds"),
        "projection": "local ENU about WGS84 origin (src/vnav_geo.py); north-up raster",
        "origin_lat_deg": frame.lat0, "origin_lon_deg": frame.lon0,
        "E0_m": frame.E0, "N_top_m": frame.N_top, "metres_per_px": frame.r,
        "raster_px": [w, h], "tile_px": TILE, "tile_overlap": OVERLAP,
        "tiles": entries,
        "imagery_source": imagery_source, "licence": licence,
        "synthetic": bool(synthetic),
        "use_note": "SYNTHETIC map: test data only, not a map of a real place." if synthetic else
                    "Check licence permits offline onboard use before any flight use.",
    }
    with open(os.path.join(out_dir, "metadata.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    return meta


def load_package(path):
    with open(os.path.join(path, "metadata.json")) as fh:
        meta = json.load(fh)
    bad = []
    for e in meta["tiles"]:
        if _sha256(os.path.join(path, e["file"])) != e["sha256"]:
            bad.append(e["file"])
    if bad:
        raise ValueError(f"checksum mismatch: {bad[:3]}")
    frame = MapFrame(meta["origin_lat_deg"], meta["origin_lon_deg"], meta["E0_m"], meta["N_top_m"], meta["metres_per_px"])
    return meta, frame


def load_raster(path, meta):
    """Reassemble the full raster from tiles (test and small maps only)."""
    w, h = meta["raster_px"]
    out = np.zeros((h, w), np.uint8)
    for e in meta["tiles"]:
        t = cv2.imread(os.path.join(path, e["file"]), cv2.IMREAD_GRAYSCALE)
        out[e["y0_px"]:e["y0_px"] + t.shape[0], e["x0_px"]:e["x0_px"] + t.shape[1]] = t
    return out


def score_route(raster, frame, route_en, footprint_m, step_m=20.0, feature_min=40):
    """Matchability along a route (list of (E, N) waypoints). For each sample point, the footprint-sized
    window is scored by corner count (Shi-Tomasi). Score = share of samples with >= feature_min corners.
    Returns per-segment scores and the overall share."""
    fp_px = int(round(footprint_m / frame.r))
    samples = []
    for a, b in zip(route_en[:-1], route_en[1:]):
        a = np.asarray(a, float); b = np.asarray(b, float)
        L = float(np.linalg.norm(b - a)); n = max(1, int(math.ceil(L / step_m)))
        seg = []
        for k in range(n + 1):
            p = a + (b - a) * (k / n)
            x, y = frame.en_to_px(p[0], p[1])
            x0 = int(x - fp_px / 2); y0 = int(y - fp_px / 2)
            if x0 < 0 or y0 < 0 or x0 + fp_px > raster.shape[1] or y0 + fp_px > raster.shape[0]:
                seg.append(0)
                continue
            win = np.ascontiguousarray(raster[y0:y0 + fp_px, x0:x0 + fp_px])
            c = cv2.goodFeaturesToTrack(win, 500, 0.01, 4)
            seg.append(0 if c is None else len(c))
        samples.append(seg)
    per_seg = [{"segment": i, "samples": len(s), "share_ok": round(float(np.mean(np.array(s) >= feature_min)), 3),
                "median_corners": float(np.median(s))} for i, s in enumerate(samples)]
    flat = [v for s in samples for v in s]
    return {"per_segment": per_seg, "overall_share_ok": round(float(np.mean(np.array(flat) >= feature_min)), 3),
            "feature_min": feature_min, "footprint_m": footprint_m}

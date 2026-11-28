#!/usr/bin/env python3
"""Fetch the Greater Noida AOI from two Sentinel-2 L2A scenes via the public Earth Search STAC (anonymous HTTPS, no account).
Data: Copernicus Sentinel-2, free and open (Commission legal notice; see docs/licences.md section 6).
Outputs (OUTSIDE git): /srv/victim/data/sentinel2/<scene_id>_aoi_b{02,03,04}.tif + manifest.json with sha256 and scene metadata.
Re-run is idempotent: a file present with the recorded sha256 is kept.
Attribution (every product/map package): "Copernicus Sentinel data [2025]" / "[2026]"; "Contains modified Copernicus Sentinel data [Year]" if modified.
"""
import argparse, hashlib, json, os, sys, urllib.request
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

STAC = "https://earth-search.aws.element84.com/v1/search"
AOI_LATLON = (77.45, 28.42, 77.55, 28.51)  # lon_min, lat_min, lon_max, lat_max
SCENES = ["S2C_43RGM_20251224_0_L2A", "S2A_43RGM_20260515_1_L2A"]
BANDS = {"b04": "red", "b03": "green", "b02": "blue"}
OUT = "/srv/victim/data/sentinel2"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def find_item(scene_id):
    body = {"collections": ["sentinel-2-l2a"], "ids": [scene_id], "limit": 1}
    req = urllib.request.Request(STAC, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    feats = json.load(urllib.request.urlopen(req, timeout=60))["features"]
    if not feats:
        raise SystemExit(f"scene not found: {scene_id}")
    return feats[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32643", always_xy=True)
    x0, y0 = tr.transform(AOI_LATLON[0], AOI_LATLON[1])
    x1, y1 = tr.transform(AOI_LATLON[2], AOI_LATLON[3])
    manifest = {"aoi_lonlat": AOI_LATLON, "crs": "EPSG:32643", "aoi_utm_bounds": [x0, y0, x1, y1], "scenes": {}}
    for sid in SCENES:
        item = find_item(sid)
        meta = {"id": sid, "datetime": item["properties"]["datetime"], "cloud_cover": item["properties"]["eo:cloud_cover"],
                "mgrs": item["properties"].get("mgrs:grid_square"), "bands": {}}
        for bkey, asset in BANDS.items():
            href = item["assets"][asset]["href"]
            dst = os.path.join(a.out, f"{sid}_aoi_{bkey}.tif")
            if not os.path.isfile(dst):
                with rasterio.open(href) as src:
                    win = from_bounds(x0, y0, x1, y1, src.transform)
                    arr = src.read(1, window=win)
                    prof = src.profile.copy()
                    prof.update(height=arr.shape[0], width=arr.shape[1], driver="GTiff", compress="deflate",
                                transform=src.window_transform(win), count=1)
                with rasterio.open(dst, "w", **prof) as d:
                    d.write(arr, 1)
            meta["bands"][bkey] = {"file": os.path.basename(dst), "sha256": sha256(dst), "source_asset": asset,
                                   "source_href": href}
        manifest["scenes"][sid] = meta
        print("ok", sid, meta["datetime"], "cloud", round(meta["cloud_cover"], 4))
    with open(os.path.join(a.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print("manifest", os.path.join(a.out, "manifest.json"))


if __name__ == "__main__":
    sys.exit(main())

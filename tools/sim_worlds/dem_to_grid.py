#!/usr/bin/env python3
"""Resample a DEM/DSM GeoTIFF (e.g. Copernicus GLO-30 tile, EPSG:4326) onto the grid of a reference raster (e.g. the
Sentinel-2 AOI in EPSG:32643 at 10 m) and save it as float32 .npy with a JSON grid description.
Export venv (rasterio). Output lives outside git. Heights are metres above the EGM2008 geoid for GLO-30 (as published)."""
import argparse, json, os
import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.warp import reproject

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dem", required=True)
    ap.add_argument("--ref-grid", required=True, help="json with x_min, y_max, pixel_m, shape_rows_cols, crs")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    g = json.load(open(a.ref_grid))
    h, w = g["shape_rows_cols"]; px = g["pixel_m"]
    from rasterio.transform import Affine
    dst_t = Affine(px, 0, g["x_min"], 0, -px, g["y_max"])
    dst_crs = CRS.from_string(g["crs"])
    out = np.full((h, w), np.nan, dtype=np.float32)
    with rasterio.open(a.dem) as s:
        reproject(source=rasterio.band(s, 1), destination=out, src_transform=s.transform, src_crs=s.crs,
                  dst_transform=dst_t, dst_crs=dst_crs, resampling=Resampling.bilinear,
                  src_nodata=s.nodata, dst_nodata=np.nan)
    np.save(a.out, out)
    v = out[np.isfinite(out)]
    meta = {"source": os.path.basename(a.dem), "grid": {"x_min": g["x_min"], "y_max": g["y_max"], "pixel_m": px,
            "shape_rows_cols": [h, w], "crs": g["crs"]}, "min_m": float(v.min()), "max_m": float(v.max()),
            "finite_fraction": float(np.isfinite(out).mean()), "kind": "DSM (surface model, Copernicus GLO-30)"}
    json.dump(meta, open(a.out.replace(".npy", ".json"), "w"), indent=2)
    print(json.dumps(meta, indent=2))

if __name__ == "__main__":
    main()

"""Map-package builder (format 2.0; the package the map service verifies with services/map/core.py). Builder only.

Input : an orthomosaic GeoTIFF (projected CRS, north-up, e.g. from OpenDroneMap), optionally a DSM GeoTIFF and a
        ground-control-point CSV. Output: a signed package directory:
          map.npy            uint8 grey, north-up, at the chosen map GSD (the VPS reads this file)
          map_L<f>.npy       pyramid levels at f x the map GSD (f = 2, 4, 8) for the altitude bands
          dsm.npy            float32 height above the datum on the same grid (optional)
          check_report.json  coverage, GSD, projection, georeference check, DSM summary
          metadata.json      signed (HMAC-SHA256) with the SHA-256 of every file, bounds, GSD, projection,
                             georef_sd_m (the per-package georeferencing uncertainty, 1 sigma, metres), licence notices
Refusals (BuildError), never guessed values: unprojected CRS, rotated grid, non-square pixels, coverage below the
minimum, no licence notice, no GCP and no declared georef_sd_m, a failed self-verification.

The builder needs rasterio (export environment). The map service and the VPS read the package with numpy only.
"""
from __future__ import annotations

import csv
import json
import math
import os
import platform
import time

import numpy as np

from services.map.core import FORMAT_VERSION, file_checksums, verify_package, write_metadata

PYRAMID_FACTORS = (2, 4, 8)
MIN_COVERAGE_DEFAULT = 0.5


class BuildError(ValueError):
    pass


def _grey(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    return 0.30 * r + 0.59 * g + 0.11 * b


def _pyramid(grey: np.ndarray, f: int) -> np.ndarray:
    h, w = grey.shape
    h2, w2 = (h // f) * f, (w // f) * f
    x = grey[:h2, :w2].astype(np.float32).reshape(h2 // f, f, w2 // f, f).mean(axis=(1, 3))
    return np.clip(np.round(x), 0, 255).astype(np.uint8)


def _gcp_georef(gcp_csv: str, src_transform, map_gsd: float):
    """Each GCP row: name,e,n,col,row (col/row = pixel position of the surveyed point in the ORTHO, native grid).
    Returns the RMS error (m) of the transform against the surveyed points and the 1-sigma per axis."""
    errs = []
    with open(gcp_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            e, n = float(row["e"]), float(row["n"])
            c, r = float(row["col"]), float(row["row"])
            pe = src_transform.c + (c + 0.5) * src_transform.a      # pixel-centre convention of the GeoTIFF
            pn = src_transform.f + (r + 0.5) * src_transform.e
            errs.append((pe - e, pn - n, row.get("name", "")))
    if not errs:
        raise BuildError("GCP file has no rows")
    d2 = [dx * dx + dy * dy for dx, dy, _ in errs]
    rms = math.sqrt(sum(d2) / len(d2))
    rms_e = math.sqrt(sum(dx * dx for dx, _, _ in errs) / len(errs))
    rms_n = math.sqrt(sum(dy * dy for _, dy, _ in errs) / len(errs))
    # conservative: the larger per-axis RMS (a one-axis systematic error is not spread over both axes)
    sigma_axis = max(rms_e, rms_n)
    return {"n_gcp": len(errs), "rms_m": round(rms, 3), "max_m": round(max(math.hypot(dx, dy) for dx, dy, _ in errs), 3),
            "rms_east_m": round(rms_e, 3), "rms_north_m": round(rms_n, 3), "sigma_per_axis_m": round(sigma_axis, 3),
            "points": [[nm, round(dx, 3), round(dy, 3)] for dx, dy, nm in errs]}


def build(ortho: str, out_dir: str, key: bytes, name: str, licence_notices: list[str], map_gsd: float,
          dsm: str | None = None, gcp_csv: str | None = None, georef_sd_m: float | None = None,
          imagery_source: str = "", synthetic: bool = False, min_coverage: float = MIN_COVERAGE_DEFAULT,
          pyramid: bool = True) -> dict:
    import rasterio
    from rasterio.crs import CRS
    from rasterio.enums import Resampling
    from rasterio.transform import Affine
    from rasterio.warp import reproject

    if not licence_notices:
        raise BuildError("no licence notice given (required in every package; see docs/licences.md)")
    if map_gsd <= 0:
        raise BuildError("map_gsd must be positive")
    os.makedirs(out_dir, exist_ok=True)
    with rasterio.open(ortho) as src:
        if src.crs is None or not src.crs.is_projected:
            raise BuildError("orthomosaic CRS is not a projected (metric) CRS")
        epsg = src.crs.to_epsg()
        if epsg is None:
            raise BuildError("orthomosaic CRS has no EPSG code")
        t = src.transform
        if abs(t.b) > 1e-9 or abs(t.d) > 1e-9:
            raise BuildError("orthomosaic grid is rotated; north-up is required")
        if abs(abs(t.e) - abs(t.a)) > 1e-9 * max(1.0, abs(t.a)):
            raise BuildError("non-square pixels in the orthomosaic")
        native_gsd = abs(t.a)
        width_m = src.width * native_gsd
        height_m = src.height * native_gsd
        nb = min(3, src.count)
        bands = [src.read(i + 1).astype(np.float32) for i in range(nb)]
        mask_src = src.read_masks(1).astype(np.uint8)
        src_nodata_valid = mask_src > 0
        e_min, n_max = t.c, t.f

    w = int(math.ceil(width_m / map_gsd - 1e-9))
    h = int(math.ceil(height_m / map_gsd - 1e-9))
    dst_t = Affine(map_gsd, 0.0, e_min, 0.0, -map_gsd, n_max)
    e_max = e_min + w * map_gsd
    n_min = n_max - h * map_gsd

    def to_grid(arr, method=Resampling.average, dtype=np.float32):
        out = np.zeros((h, w), dtype=dtype)
        reproject(source=arr, destination=out, src_transform=t, src_crs=CRS.from_epsg(epsg),
                  dst_transform=dst_t, dst_crs=CRS.from_epsg(epsg), resampling=method)
        return out

    bands_g = [to_grid(b) for b in bands]
    grey_f = _grey(bands_g[0], bands_g[1], bands_g[2]) if nb >= 3 else bands_g[0]
    valid_f = to_grid(src_nodata_valid.astype(np.float32))
    valid = valid_f > 0.5
    coverage = float(valid.mean())
    if coverage < min_coverage:
        raise BuildError(f"coverage {coverage:.3f} below the minimum {min_coverage}")
    grey = np.clip(np.round(grey_f), 0, 255).astype(np.uint8)
    grey[~valid] = 0

    np.save(os.path.join(out_dir, "map.npy"), grey)
    levels = []
    if pyramid:
        for f in PYRAMID_FACTORS:
            if min(grey.shape) // f < 8:
                continue
            fn = f"map_L{f}.npy"
            np.save(os.path.join(out_dir, fn), _pyramid(grey, f))
            levels.append({"file": fn, "m_per_px": map_gsd * f, "factor": f})

    dsm_info = None
    if dsm:
        with rasterio.open(dsm) as ds:
            dsm_arr = np.zeros((h, w), dtype=np.float32)
            reproject(source=ds.read(1).astype(np.float32), destination=dsm_arr, src_transform=ds.transform,
                      src_crs=ds.crs, dst_transform=dst_t, dst_crs=CRS.from_epsg(epsg),
                      resampling=Resampling.average)
        dsm_arr = dsm_arr.astype(np.float32)
        np.save(os.path.join(out_dir, "dsm.npy"), dsm_arr)
        vv = dsm_arr[valid]
        dsm_info = {"file": "dsm.npy", "min_m": float(vv.min()) if vv.size else None,
                    "max_m": float(vv.max()) if vv.size else None, "nan_or_zero_fraction": float(np.mean(~np.isfinite(vv) | (vv == 0))) if vv.size else None}

    gcp = None
    if gcp_csv:
        gcp = _gcp_georef(gcp_csv, t, map_gsd)
        georef_method = "gcp"
        georef_sd = max(gcp["sigma_per_axis_m"], 0.0)
    else:
        if georef_sd_m is None:
            raise BuildError("no GCP file and no declared georef_sd_m: the georeferencing uncertainty must be stated")
        georef_method = "declared"
        georef_sd = float(georef_sd_m)

    report = {
        "labels": ["MAP PACKAGE" + (" (SYNTHETIC)" if synthetic else ""), "built by services/map/build_package.py"],
        "coverage_fraction": round(coverage, 4), "min_coverage": min_coverage,
        "native_gsd_m": native_gsd, "map_gsd_m": map_gsd, "pyramid": levels,
        "projection": {"epsg": epsg, "crs": str(CRS.from_epsg(epsg))},
        "georeference": {"method": georef_method, "georef_sd_m": round(georef_sd, 3), "gcp": gcp,
                         "note": "declared value: stated by the operator, not measured" if georef_method == "declared" else "from GCP RMS"},
        "dsm": dsm_info,
        "size_px": [h, w], "bounds_m": {"e_min": e_min, "e_max": e_max, "n_min": n_min, "n_max": n_max},
    }
    with open(os.path.join(out_dir, "check_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    meta = {
        "format": FORMAT_VERSION, "name": name, "synthetic": bool(synthetic),
        "bounds": {"e_min": e_min, "e_max": e_max, "n_min": n_min, "n_max": n_max},
        "m_per_px": map_gsd, "native_gsd_m": native_gsd,
        "projection": {"epsg": epsg}, "georef_sd_m": round(georef_sd, 3), "georef_method": georef_method,
        "pyramid": levels, "dsm": dsm_info["file"] if dsm_info else None,
        "coverage_fraction": round(coverage, 4), "imagery_source": imagery_source,
        "licence_notices": list(licence_notices), "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "builder": f"services/map/build_package.py on {platform.node()}",
        "files": file_checksums(out_dir),
    }
    write_metadata(out_dir, meta, key)
    verify_package(out_dir, key)                     # self-check: the package must pass the service's verifier
    return meta

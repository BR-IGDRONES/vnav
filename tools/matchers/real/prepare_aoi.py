#!/usr/bin/env python3
"""Convert the fetched Sentinel-2 AOI bands into 8-bit grayscale arrays for the matchers (export venv: rasterio).
Stretch: reflectance DN / 2800 * 255 (clipped), the same for both dates. Gray = 0.30 R + 0.59 G + 0.11 B.
Writes <scene>_gray.npy (uint8, north-up, 10 m) and origin/size in <scene>_grid.json. Outside git."""
import json, os
import numpy as np, rasterio
D = "/srv/victim/data/sentinel2"
man = json.load(open(os.path.join(D, "manifest.json")))
for sid, meta in man["scenes"].items():
    rgb = {}
    for bkey in ["b04", "b03", "b02"]:
        with rasterio.open(os.path.join(D, meta["bands"][bkey]["file"])) as src:
            arr = src.read(1).astype(np.float32)
            tr = src.transform
            rgb[bkey] = arr
    stretch = lambda a: np.clip(a / 2800.0 * 255.0, 0, 255)
    gray = (0.30 * stretch(rgb["b04"]) + 0.59 * stretch(rgb["b03"]) + 0.11 * stretch(rgb["b02"])).round().astype(np.uint8)
    np.save(os.path.join(D, f"{sid}_gray.npy"), gray)
    xmin, ymax = tr.c, tr.f
    grid = {"scene": sid, "datetime": meta["datetime"], "cloud_cover": meta["cloud_cover"], "crs": "EPSG:32643",
            "x_min": xmin, "y_max": ymax, "pixel_m": tr.a, "shape_rows_cols": list(gray.shape)}
    json.dump(grid, open(os.path.join(D, f"{sid}_grid.json"), "w"), indent=2)
    print(sid, gray.shape, "pixel", tr.a, "mean", round(float(gray.mean()), 1))

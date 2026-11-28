#!/usr/bin/env python3
"""GCP path test (export venv): exact GCPs give ~0 m; GCPs shifted 4 m east give ~4 m measured uncertainty."""
import csv, os, shutil, sys
import rasterio
ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT)
from services.map.build_package import build
from services.fc_bridge.core import load_signing_key
W = "/srv/victim/map_standin"
key = load_signing_key(os.path.join(W, "keys", "standin_test.key"), repo_root=ROOT)
ortho = os.path.join(W, "ortho_standin_s2dec2025.tif")
with rasterio.open(ortho) as s:
    t = s.transform
pts = [(100, 100), (400, 300), (700, 500)]
def write_gcp(path, shift_e):
    with open(path, "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["name", "e", "n", "col", "row"])
        for i, (c, r) in enumerate(pts):
            e = t.c + (c + 0.5) * t.a + shift_e          # surveyed position = true pixel centre (+ shift)
            n = t.f + (r + 0.5) * t.e
            wr.writerow([f"GCP{i}", e, n, c, r])
for label, shift in [("exact", 0.0), ("shifted_4m_east", 4.0)]:
    gp = os.path.join(W, f"gcp_{label}.csv"); write_gcp(gp, shift)
    out = os.path.join(W, f"pkg_gcp_{label}")
    shutil.rmtree(out, ignore_errors=True)
    m = build(ortho, out, key, name=f"GCP test {label}", licence_notices=["Copernicus Sentinel data 2025"],
              map_gsd=10.0, gcp_csv=gp, imagery_source="stand-in")
    print(label, "georef_sd_m", m["georef_sd_m"], "method", m["georef_method"])

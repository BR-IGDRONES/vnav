#!/usr/bin/env python3
"""Stand-in test of the map builder: the Sentinel-2 Greater Noida AOI (10 m) as an 'orthomosaic' (STAND-IN, labelled).
Export venv (rasterio). Writes outside git: /srv/victim/map_standin/. Creates its own test key there (mode 600).
Checks: build succeeds; the package verifies with the service's own verifier; refusals (no licence, tampered file)."""
import json, os, shutil, sys
import numpy as np
import rasterio
from rasterio.transform import from_origin
ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT)
from services.map.build_package import build, BuildError
from services.map.core import verify_package, PackageError
from services.fc_bridge.core import load_signing_key
D = "/srv/victim/data/sentinel2"
W = "/srv/victim/map_standin"
os.makedirs(os.path.join(W, "keys"), exist_ok=True)
key_path = os.path.join(W, "keys", "standin_test.key")
if not os.path.exists(key_path):
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT, 0o600)
    os.write(fd, os.urandom(32)); os.close(fd)
os.chmod(key_path, 0o600)
key = load_signing_key(key_path, repo_root=ROOT)
g = json.load(open(f"{D}/S2C_43RGM_20251224_0_L2A_grid.json"))
gray = np.load(f"{D}/S2C_43RGM_20251224_0_L2A_gray.npy")
ortho = os.path.join(W, "ortho_standin_s2dec2025.tif")
rgb = np.stack([gray, gray, gray]).astype(np.uint8)
with rasterio.open(ortho, "w", driver="GTiff", height=gray.shape[0], width=gray.shape[1], count=3, dtype="uint8",
                   crs="EPSG:32643", transform=from_origin(g["x_min"], g["y_max"], 10.0, 10.0)) as dst:
    dst.write(rgb)
pkg = os.path.join(W, "package_sentinel_standin")
if os.path.isdir(pkg):
    shutil.rmtree(pkg)
meta = build(ortho, pkg, key,
             name="STAND-IN: Sentinel-2 L2A Greater Noida AOI (not an orthomosaic; labelled)",
             licence_notices=["Copernicus Sentinel data 2025", "Contains modified Copernicus Sentinel data 2025"],
             map_gsd=10.0, georef_sd_m=3.0, imagery_source="Sentinel-2 L2A S2C_43RGM_20251224_0_L2A (stand-in)",
             synthetic=False)
print("built", pkg, "files", len(meta["files"]), "pyramid", [p["m_per_px"] for p in meta["pyramid"]])
verify_package(pkg, key)
print("verify_package: PASS")
# refusals
for label, kwargs in [("no licence notice", dict(licence_notices=[])),
                      ("no georeference statement", dict(licence_notices=["x"], georef_sd_m=None))]:
    try:
        build(ortho, os.path.join(W, "refused_tmp"), key, name="t", map_gsd=10.0, **{**dict(georef_sd_m=3.0), **kwargs})
        print("REFUSAL FAILED:", label)
    except BuildError as e:
        print("refused OK:", label, "-", e)
    shutil.rmtree(os.path.join(W, "refused_tmp"), ignore_errors=True)
# tamper: change one byte of map.npy and expect CHECKSUM
tamp = os.path.join(W, "package_tampered")
shutil.rmtree(tamp, ignore_errors=True); shutil.copytree(pkg, tamp)
arr = np.load(os.path.join(tamp, "map.npy")); arr[0, 0] ^= 1; np.save(os.path.join(tamp, "map.npy"), arr)
try:
    verify_package(tamp, key); print("TAMPER NOT DETECTED")
except PackageError as e:
    print("tamper detected:", e)

#!/usr/bin/env python3
"""World builder for the high-fidelity simulator: DEM (DSM) + imagery -> Gazebo terrain world (heightmap PNG, texture PNG,
SDF world, manifest). UNTESTED IN GAZEBO: Gazebo is not installed (docs/gazebo_dry_run.md); the SDF is checked for XML
well-formedness and the heightmap for Gazebo's size rule (2^n+1 square) only.

Inputs : --dem  float32 .npy on the imagery grid + its .json (from dem_to_grid.py)
         --imagery  uint8 grey .npy on the same grid + its grid .json (Sentinel-2 AOI now; an orthomosaic later)
Options: --size N        heightmap samples per side, must be 2^n+1 (default 513 = 5.13 km at 10 m)
         --texture-m  texture ground size per pixel (10 = native imagery; smaller = upsampled texture)
         --offset-e/n  crop origin in the grid (pixels) (default: centred)
Outputs in --out: heightmap.png (16-bit grey), texture.png (8-bit RGB), world.sdf, manifest.json (SHA-256 of every file,
labels, licence notices, the elevation range and the texture resolution used).
"""
from __future__ import annotations
import argparse, hashlib, json, os, xml.etree.ElementTree as ET
import numpy as np
import cv2

LABEL = "real satellite imagery world (Sentinel-2 texture, Copernicus GLO-30 DSM terrain), simulated flight; not a flight result"
NOTICES = ["Copernicus Sentinel data 2025, 2026 (Sentinel-2 texture)",
           "Contains modified Copernicus Sentinel data 2025, 2026",
           "Copernicus DEM GLO-30: (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under "
           "COPERNICUS by the European Union and ESA; all rights reserved"]

# (filename, name, child elements) exactly as in the stock iris_runway world
STOCK_PLUGINS = [
    ("gz-sim-physics-system", "gz::sim::systems::Physics", []),
    ("gz-sim-sensors-system", "gz::sim::systems::Sensors", [("render_engine", "ogre2")]),
    ("gz-sim-user-commands-system", "gz::sim::systems::UserCommands", []),
    ("gz-sim-scene-broadcaster-system", "gz::sim::systems::SceneBroadcaster", []),
    ("gz-sim-imu-system", "gz::sim::systems::Imu", []),
    ("gz-sim-navsat-system", "gz::sim::systems::NavSat", []),
]

def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def square_size_ok(n):
    m = n - 1
    return n >= 3 and (m & (m - 1)) == 0

def build(dem_npy, img_npy, out, size=513, texture_m=10.0, off_e=None, off_n=None):
    if not square_size_ok(size):
        raise SystemExit(f"heightmap size {size} is not 2^n+1 (Gazebo requires a square of 2^n+1 samples)")
    dem = np.load(dem_npy).astype(np.float32)
    img = np.load(img_npy).astype(np.uint8)
    gd = json.load(open(dem_npy.replace(".npy", ".json")))
    gpath = img_npy.replace("_gray.npy", "_grid.json").replace(".npy", ".json")
    gi = json.load(open(gpath)) if os.path.exists(gpath) else None
    if gi is None:
        raise SystemExit(f"imagery grid description not found: {gpath}")
    px = 10.0
    H, W = dem.shape
    if size - 1 > min(H, W):
        raise SystemExit("requested heightmap larger than the grid")
    r0 = (H - size) // 2 if off_n is None else off_n
    c0 = (W - size) // 2 if off_e is None else off_e
    elev = dem[r0:r0 + size, c0:c0 + size]
    if not np.isfinite(elev).all():
        raise SystemExit("DEM crop has no-data cells")
    zmin, zmax = float(elev.min()), float(elev.max())
    rng_m = max(zmax - zmin, 1.0)
    h16 = np.round((elev - zmin) / rng_m * 65535.0).astype(np.uint16)
    os.makedirs(out, exist_ok=True)
    cv2.imwrite(os.path.join(out, "heightmap.png"), h16)
    # texture: imagery crop on the same ground extent, resampled to texture_m per pixel
    ext_px = (size - 1) * px
    tex_n = int(round(ext_px / texture_m)) + 1
    crop = img[r0:r0 + size, c0:c0 + size]
    tex = cv2.resize(crop, (tex_n, tex_n), interpolation=cv2.INTER_LINEAR if texture_m < px else cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out, "texture.png"), cv2.cvtColor(tex, cv2.COLOR_GRAY2BGR))
    # SDF world: static terrain, heightmap collision + visual, texture diffuse; inline directional sun
    sdf = ET.Element("sdf", version="1.9")
    world = ET.SubElement(sdf, "world", name="vnav_terrain")
    # system plugins and physics, copied from the stock ArduPilot iris_runway world
    # (/srv/victim/src/ardupilot_gazebo/worlds/iris_runway.sdf): without them Gazebo creates no sensors and the
    # SITL handshake fails (Session 1 report, 28 Nov 2026).
    ph = ET.SubElement(world, "physics", name="1ms", type="ignore")
    ET.SubElement(ph, "max_step_size").text = "0.001"
    ET.SubElement(ph, "real_time_factor").text = "1.0"
    for fname, pname, extra in STOCK_PLUGINS:
        pl = ET.SubElement(world, "plugin", filename=fname, name=pname)
        for tag, text in extra:
            ET.SubElement(pl, tag).text = text
    # inline directional light (no model://sun include: it does not resolve in the Gazebo install used here)
    light = ET.SubElement(world, "light", name="sun", type="directional")
    ET.SubElement(light, "cast_shadows").text = "true"
    ET.SubElement(light, "pose").text = "0 0 1000 0 0 0"
    ET.SubElement(light, "diffuse").text = "0.9 0.9 0.9 1"
    ET.SubElement(light, "specular").text = "0.2 0.2 0.2 1"
    ET.SubElement(light, "direction").text = "-0.4 0.3 -0.85"
    model = ET.SubElement(world, "model", name="terrain")
    ET.SubElement(model, "static").text = "true"
    ET.SubElement(model, "pose").text = f"0 0 {zmin:.3f} 0 0 0"
    link = ET.SubElement(model, "link", name="terrain_link")
    for kind in ("collision", "visual"):
        el = ET.SubElement(link, kind, name=f"{kind}_terrain")
        geom = ET.SubElement(el, "geometry")
        hm = ET.SubElement(geom, "heightmap")
        ET.SubElement(hm, "uri").text = "heightmap.png"
        ET.SubElement(hm, "size").text = f"{ext_px:.3f} {ext_px:.3f} {rng_m:.3f}"
        ET.SubElement(hm, "pos").text = f"{ext_px/2:.3f} {ext_px/2:.3f} 0"
        if kind == "visual":
            tx = ET.SubElement(hm, "texture")
            ET.SubElement(tx, "diffuse").text = "texture.png"
            ET.SubElement(tx, "normal").text = "texture.png"
            ET.SubElement(tx, "size").text = f"{texture_m * (tex_n - 1):.3f}"
    ET.ElementTree(sdf).write(os.path.join(out, "world.sdf"), encoding="utf-8", xml_declaration=True)
    ET.parse(os.path.join(out, "world.sdf"))              # well-formedness check
    files = {f: sha256(os.path.join(out, f)) for f in ("heightmap.png", "texture.png", "world.sdf")}
    man = {"label": LABEL, "untested_in_gazebo": True, "heightmap_size_samples": size, "sample_m": px,
           "extent_m": ext_px, "elevation_min_m": zmin, "elevation_max_m": zmax, "heightmap_z_range_m": rng_m,
           "texture_m_per_px": texture_m, "texture_px": tex_n, "source_dem": gd.get("source"),
           "dem_kind": gd.get("kind"), "source_imagery_grid": gi, "licence_notices": NOTICES,
           "crop_origin_px": [int(r0), int(c0)], "files": files}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=2)
    return man

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dem", required=True); ap.add_argument("--imagery", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--size", type=int, default=513)
    ap.add_argument("--texture-m", type=float, default=10.0)
    ap.add_argument("--offset-e", type=int); ap.add_argument("--offset-n", type=int)
    a = ap.parse_args()
    m = build(a.dem, a.imagery, a.out, a.size, a.texture_m, a.offset_e, a.offset_n)
    print(json.dumps({k: m[k] for k in ("label", "heightmap_size_samples", "extent_m", "elevation_min_m", "elevation_max_m",
                                         "texture_m_per_px", "texture_px")}, indent=2))

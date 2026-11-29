#!/usr/bin/env python3
"""High-resolution world variant around home (Session 3, 29 Nov 2026): 1.475 km square, texture 0.3 m/px, heightmap 0.72 m
samples (2049 = 2^11+1), centred on home, frame convention of Session 1's world (sim/v2/gazebo/tools/build_heightmap.py):
  - pixel elevation = (h - zmin) / (zmax - zmin) * 65535; sdf size z = zmax - zmin;
  - terrain pose z = -(home ground - zmin), so the ground at home is z = 0;
  - the vehicle is `model://iris_with_gimbal` at (0, 0, 0.2) (Session 1's model directory).
Labels (every output): HIGH-RES WORLD. Texture = Sentinel-2 Dec 2025 (10 m, real) resampled to 0.3 m PLUS SYNTHETIC fractal detail
below 10 m. Heightmap = Copernicus GLO-30 DSM (30 m posts, real) interpolated to 0.72 m. Not a flight result.
Also writes a signed map package from the same texture (services/map/build_package.py, synthetic=True, declared 3 m).
Export venv (rasterio, pyproj). Output outside git: /srv/victim/sim_worlds/hires_home_1475m/.
"""
import hashlib, json, os, sys
import numpy as np, cv2
import xml.etree.ElementTree as ET

ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools", "sim_worlds"))
from build_world import STOCK_PLUGINS  # the stock system plugins, same list as the world builder

HOME_LATLON = (28.4676140, 77.5030149)           # Session 1's GZ_HOME (sim/v2/split/launch.py)
HALF_M = 1024 * 0.72 / 2.0                       # 737.28 m: 2048 x 0.72 m = 1474.56 m square
HS = 0.72                                        # heightmap sample spacing, m
TEX_M = 0.30                                     # texture ground size per pixel, m
N_HM = 2049
OUT = "/srv/victim/sim_worlds/hires_home_1475m"
LABEL = ("HIGH-RES WORLD (synthetic detail below 10 m): Sentinel-2 L2A 2025-12-24 texture resampled to 0.3 m plus SYNTHETIC "
         "fractal detail; Copernicus GLO-30 DSM (30 m posts) interpolated to 0.72 m. Simulated flight; not a flight result.")
NOTICES = ["Copernicus Sentinel data 2025", "Contains modified Copernicus Sentinel data 2025",
           "Copernicus DEM GLO-30: (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under "
           "COPERNICUS by the European Union and ESA; all rights reserved"]

def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def main():
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32643", always_xy=True)
    e0, n0 = tr.transform(HOME_LATLON[1], HOME_LATLON[0])
    g = json.load(open("/srv/victim/data/sentinel2/S2C_43RGM_20251224_0_L2A_grid.json"))
    tex10 = np.load("/srv/victim/data/sentinel2/S2C_43RGM_20251224_0_L2A_gray.npy").astype(np.float32)
    dsm10 = np.load("/srv/victim/data/dem/aoi_dsm_10m_utm43n.npy").astype(np.float32)
    xmin, ymax = g["x_min"], g["y_max"]
    def to_px10(E, N):                            # 10 m grid index (pixel centre convention of the repo)
        return (E - xmin) / 10.0, (ymax - N) / 10.0
    # heightmap grid: home at the centre
    hs_c = np.arange(N_HM) * HS - HALF_M          # offsets along E (east) for columns, and along N (north, reversed) for rows
    E_hm = e0 + hs_c[None, :].repeat(N_HM, 0)
    N_hm = n0 - hs_c[:, None].repeat(N_HM, 1)     # row 0 is the north edge
    cx, cy = to_px10(E_hm, N_hm)
    dsm = cv2.remap(dsm10, cx.astype(np.float32), cy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    zmin, zmax = float(dsm.min()), float(dsm.max())
    rng_m = max(zmax - zmin, 1.0)
    h_home = float(cv2.remap(dsm10, np.array([[to_px10(e0, n0)[0]]], np.float32), np.array([[to_px10(e0, n0)[1]]], np.float32),
                             cv2.INTER_LINEAR)[0, 0])
    os.makedirs(OUT, exist_ok=True)
    hm16 = np.round((dsm - zmin) / rng_m * 65535.0).astype(np.uint16)
    cv2.imwrite(os.path.join(OUT, "heightmap.png"), hm16)
    # texture at 0.3 m: real 10 m imagery upsampled + synthetic fractal detail (labelled)
    T = int(round(2 * HALF_M / TEX_M)) + 1
    tt = np.arange(T) * TEX_M - HALF_M
    TE = e0 + tt[None, :].repeat(T, 0); TN = n0 - tt[:, None].repeat(T, 1)
    tx, ty = to_px10(TE, TN)
    base = cv2.remap(tex10, tx.astype(np.float32), ty.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    rng = np.random.default_rng(7)
    detail = np.zeros((T, T), np.float32)
    for sigma_m, amp in [(0.6, 10.0), (1.2, 8.0), (2.4, 6.0), (4.8, 4.0)]:   # sub-10 m scales only
        noise = rng.standard_normal((T, T)).astype(np.float32)
        s = sigma_m / TEX_M
        f = cv2.GaussianBlur(noise, (0, 0), s); f /= (f.std() + 1e-6)
        detail += amp * f
    tex = np.clip(base + detail, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, "texture.png"), cv2.cvtColor(tex, cv2.COLOR_GRAY2BGR))
    # SDF in Session 1's convention
    L = (N_HM - 1) * HS
    sdf = ET.Element("sdf", version="1.9")
    world = ET.SubElement(sdf, "world", name="vnav_hires_terrain")
    ph = ET.SubElement(world, "physics", name="1ms", type="ignore")
    ET.SubElement(ph, "max_step_size").text = "0.001"; ET.SubElement(ph, "real_time_factor").text = "1.0"
    for fname, pname, extra in STOCK_PLUGINS:
        pl = ET.SubElement(world, "plugin", filename=fname, name=pname)
        for tag, text in extra:
            ET.SubElement(pl, tag).text = text
    light = ET.SubElement(world, "light", name="sun", type="directional")
    ET.SubElement(light, "cast_shadows").text = "false"
    ET.SubElement(light, "pose").text = "0 0 500 0 0 0"
    ET.SubElement(light, "diffuse").text = "0.8 0.8 0.8 1"
    ET.SubElement(light, "direction").text = "-0.5 0.1 -0.9"
    model = ET.SubElement(world, "model", name="terrain")
    ET.SubElement(model, "static").text = "true"
    ET.SubElement(model, "pose").text = f"0 0 {-(h_home - zmin):.3f} 0 0 0"
    link = ET.SubElement(model, "link", name="terrain_link")
    for kind in ("collision", "visual"):
        el = ET.SubElement(link, kind, name=f"{kind}_terrain")
        geom = ET.SubElement(el, "geometry"); hm = ET.SubElement(geom, "heightmap")
        ET.SubElement(hm, "uri").text = "heightmap.png"
        ET.SubElement(hm, "size").text = f"{L:.3f} {L:.3f} {rng_m:.3f}"
        ET.SubElement(hm, "pos").text = f"{L/2:.3f} {L/2:.3f} 0"
        if kind == "visual":
            tx_el = ET.SubElement(hm, "texture")
            ET.SubElement(tx_el, "diffuse").text = "texture.png"
            ET.SubElement(tx_el, "normal").text = "texture.png"
            ET.SubElement(tx_el, "size").text = f"{L:.3f}"
    inc = ET.SubElement(world, "include")
    ET.SubElement(inc, "uri").text = "model://iris_with_gimbal"
    ET.SubElement(inc, "name").text = "iris"
    ET.SubElement(inc, "pose").text = "0 0 0.2 0 0 0"
    ET.ElementTree(sdf).write(os.path.join(OUT, "world.sdf"), encoding="utf-8", xml_declaration=True)
    man = {"label": LABEL, "home_latlon": HOME_LATLON, "home_utm43n": [e0, n0], "home_ground_m": h_home,
           "zmin_m": zmin, "zmax_m": zmax, "sdf_size_z_m": rng_m, "heightmap_samples": N_HM, "heightmap_spacing_m": HS,
           "extent_m": L, "texture_m_per_px": TEX_M, "texture_px": T,
           "frame": "Gazebo: home ground at z=0 at the world origin; heightmap centred on home (Session 1 convention)",
           "synthetic_detail": "fractal noise sigma 0.6-4.8 m (sub-10 m), amplitude 4-10 grey levels, seed 7",
           "licence_notices": NOTICES, "untested_in_gazebo_until_load_test": True,
           "files": {f: sha256(os.path.join(OUT, f)) for f in ("heightmap.png", "texture.png", "world.sdf")}}
    json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=2)
    # map package from the same texture (rasterio ortho), signed, synthetic
    import rasterio
    from rasterio.transform import from_origin
    ortho = os.path.join(OUT, "texture_ortho_utm43n.tif")
    with rasterio.open(ortho, "w", driver="GTiff", height=T, width=T, count=3, dtype="uint8", crs="EPSG:32643",
                       transform=from_origin(e0 - HALF_M, n0 + HALF_M, TEX_M, TEX_M)) as dst:
        dst.write(np.stack([tex, tex, tex]))
    from services.map.build_package import build
    from services.fc_bridge.core import load_signing_key
    key = load_signing_key("/srv/victim/map_standin/keys/standin_test.key", repo_root=ROOT)
    pkg = os.path.join(OUT, "map_package")
    m = build(ortho, pkg, key, name="HIGH-RES WORLD map (synthetic detail; labelled)", licence_notices=NOTICES,
              map_gsd=TEX_M, georef_sd_m=3.0, imagery_source="Sentinel-2 2025-12-24 texture + synthetic detail",
              synthetic=True, pyramid=True, min_coverage=0.9)
    print(json.dumps({"out": OUT, "home_ground_m": h_home, "zmin": zmin, "zmax": zmax, "tex_px": T,
                      "map_package_id": json.load(open(os.path.join(pkg, "metadata.json")))["signature"][:12]}, indent=2))

if __name__ == "__main__":
    main()

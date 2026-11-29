"""Build the signed map package for the Gazebo area (simulator only).

The package is in the flight's local east/north frame about the home point (the texture centre), at 10 m per pixel, from the
Sentinel-2 texture in worlds/texture.png, with the licence notices of worlds/manifest.json. The key is loaded with the same
loader the VPS uses (services.fc_bridge.core.load_signing_key: a 64-hex key file decodes to 32 bytes). Georeferencing
uncertainty is declared as 10 m (a stated value for Sentinel-2 geolocation, not a measurement).
Usage: build_map_package.py <out_dir> <key_file>
"""
import json
import os
import sys
import numpy as np
from PIL import Image
import rasterio
from rasterio.transform import from_origin

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]
from services.map.build_package import build  # noqa: E402
from services.fc_bridge.core import load_signing_key  # noqa: E402

WORLD = os.path.join(HERE, "..", "worlds")


def main(out_dir: str, key_file: str) -> dict:
    m = json.load(open(os.path.join(WORLD, "manifest.json")))
    tex = np.asarray(Image.open(os.path.join(WORLD, "texture.png")).convert("RGB"))
    h, w = tex.shape[0], tex.shape[1]
    tif = os.path.join(out_dir, "ortho_local.tif")
    os.makedirs(out_dir, exist_ok=True)
    # local frame: east/north about the texture centre (the home point), 10 m pixels
    with rasterio.open(tif, "w", driver="GTiff", height=h, width=w, count=3, dtype="uint8", crs="EPSG:32643",
                       transform=from_origin(-w * 5.0, h * 5.0, 10.0, 10.0)) as dst:
        dst.write(np.transpose(tex, (2, 0, 1)))
    key = load_signing_key(key_file, repo_root=None)
    assert len(key) == 32
    return build(tif, os.path.join(out_dir, "mappkg"), key, "gz-aoi", m["licence_notices"], map_gsd=10.0,
                 dsm=None, georef_sd_m=10.0, imagery_source="Sentinel-2 L2A S2C_43RGM_20251224 texture (Gazebo simulation)",
                 synthetic=False, min_coverage=0.0)


if __name__ == "__main__":
    print(main(sys.argv[1], sys.argv[2]))

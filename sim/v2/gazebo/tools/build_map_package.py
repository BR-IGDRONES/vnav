"""Build the signed map package for the Gazebo area (simulator only).

The package is in the flight's local east/north frame about the home point (the texture centre), at 10 m per pixel, from the
Sentinel-2 texture in worlds/texture.png, with the licence notices of worlds/manifest.json. The key is loaded with the same
loader the VPS uses (services.fc_bridge.core.load_signing_key: a 64-hex key file decodes to 32 bytes). Georeferencing
uncertainty is declared as 10 m (a stated value for Sentinel-2 geolocation, not a measurement).
Usage: build_map_package.py <out_dir> <key_file> [--texture PNG --manifest JSON --m-per-px F --georef-sd F --synthetic]
Defaults are the repository world (10 m texture, declared 10 m, real imagery). The high-resolution world uses its own texture
(0.3 m, labelled synthetic detail) with --m-per-px 0.3 --georef-sd 3.0 --synthetic.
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


def main(out_dir: str, key_file: str, texture: str | None = None, manifest: str | None = None,
         m_per_px: float = 10.0, georef_sd: float = 10.0, synthetic: bool = False) -> dict:
    m = json.load(open(manifest or os.path.join(WORLD, "manifest.json")))
    tex = np.asarray(Image.open(texture or os.path.join(WORLD, "texture.png")).convert("RGB"))
    h, w = tex.shape[0], tex.shape[1]
    tif = os.path.join(out_dir, "ortho_local.tif")
    os.makedirs(out_dir, exist_ok=True)
    # local frame: east/north about the texture centre (the home point), m_per_px pixels
    ext = w * m_per_px / 2.0
    with rasterio.open(tif, "w", driver="GTiff", height=h, width=w, count=3, dtype="uint8", crs="EPSG:32643",
                       transform=from_origin(-ext, h * m_per_px / 2.0, m_per_px, m_per_px)) as dst:
        dst.write(np.transpose(tex, (2, 0, 1)))
    key = load_signing_key(key_file, repo_root=None)
    assert len(key) == 32
    return build(tif, os.path.join(out_dir, "mappkg"), key, "gz-aoi", m["licence_notices"], map_gsd=m_per_px,
                 dsm=None, georef_sd_m=georef_sd,
                 imagery_source="Sentinel-2 L2A texture (Gazebo simulation)" + (" with SYNTHETIC detail" if synthetic else ""),
                 synthetic=synthetic, min_coverage=0.0)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("key_file")
    ap.add_argument("--texture")
    ap.add_argument("--manifest")
    ap.add_argument("--m-per-px", type=float, default=10.0)
    ap.add_argument("--georef-sd", type=float, default=10.0)
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    print(main(a.out_dir, a.key_file, a.texture, a.manifest, a.m_per_px, a.georef_sd, a.synthetic))

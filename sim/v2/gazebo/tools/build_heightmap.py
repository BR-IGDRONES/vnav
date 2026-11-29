"""Build the Gazebo terrain heightmap from the Copernicus GLO-30 DSM crop at the SAME grid origin as the Sentinel-2 texture.

Frame convention (Session 3 builder rule; see docs/gazebo_feasibility.md section 11):
- The heightmap pixel grid is the DSM crop [row0:row0+513, col0:col0+513] of the Sentinel-2 grid, 10 m spacing, the same
  origin as the texture (manifest crop_origin_px). The heightmap centre is the home point.
- Pixel = (elevation_m - ELEV_MIN) / (ELEV_MAX - ELEV_MIN) * 65535, 16-bit grey, Gazebo reads the sdf size z = ELEV_MAX - ELEV_MIN.
- The terrain model pose z = -(home elevation): the ground at the home point is z = 0 in Gazebo (the ArduPilot Gazebo plugin
  expects the home at z = 0). SITL keeps the real home altitude (the DSM value at the home point).
Input: dsm_crop.npy (the 513 x 513 DSM crop, float32, metres, written by make_dsm_crop.py from the Copernicus tile).
"""
import sys
import numpy as np
from PIL import Image

ELEV_MIN = 183.66238403320312
ELEV_MAX = 218.00393676757812
Z_RANGE = ELEV_MAX - ELEV_MIN          # 34.34155... m, the sdf heightmap size z


def build(dsm_crop_npy: str, out_png: str) -> dict:
    crop = np.load(dsm_crop_npy).astype(np.float64)
    assert crop.shape == (513, 513), crop.shape
    px = np.clip(np.round((crop - ELEV_MIN) / Z_RANGE * 65535.0), 0, 65535).astype(np.uint16)
    Image.fromarray(px, mode="I;16").save(out_png)
    home_elev = float(crop[256, 256])
    return {"home_elev_m": home_elev, "terrain_pose_z_m": -home_elev, "sdf_size_z_m": Z_RANGE}


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))

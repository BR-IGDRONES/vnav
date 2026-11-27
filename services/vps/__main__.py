"""Process entry for vnav-vps.service (python -I -m services.vps). Configured from the environment:
VNAV_MAP_DIR and VNAV_MAP_KEY_FILE (the signed map package and its key, outside git), VNAV_FRAME_SHAPE, VNAV_F_PX.
The map package is verified here as well as by the map service; vps does not match until MapState from the map service
names the same package. A missing or unverifiable package stops the unit with a named reason."""
import os
import sys

from services.common.frame_ring import default_name
from services.common.service import run_process
from services.map.tiles import TileSource
from services.vps.matcher import SiftTileMatcher
from services.vps.runner import VpsBody


def build_body(env=None):
    """Build the vps body from the environment (a named RuntimeError on a missing setting). Split out for the tests."""
    env = os.environ if env is None else env
    map_dir = env.get("VNAV_MAP_DIR")
    key_file = env.get("VNAV_MAP_KEY_FILE")
    raw = env.get("VNAV_FRAME_SHAPE")
    f_px = env.get("VNAV_F_PX")
    for name, val in (("VNAV_MAP_DIR", map_dir), ("VNAV_MAP_KEY_FILE", key_file),
                      ("VNAV_FRAME_SHAPE", raw), ("VNAV_F_PX", f_px)):
        if not val:
            raise RuntimeError(f"vps: {name} is not set")
    with open(key_file, "rb") as fh:
        key = fh.read()
    tiles = TileSource(map_dir, key)                     # raises PackageError (named reason) on a bad package
    shape = tuple(int(x) for x in raw.split(","))
    matcher = SiftTileMatcher(tiles, float(f_px))
    body = VpsBody(env.get("VNAV_FRAME_RING", default_name("frames")), shape, matcher)
    return body


def main() -> int:
    return run_process(build_body())


if __name__ == "__main__":
    sys.exit(main())

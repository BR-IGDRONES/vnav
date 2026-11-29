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


def _calibrated_boresight_deg() -> float:
    """SITL only: the calibrated boresight estimate. The simulated camera's true boresight error is 1.5 deg; the pre-flight
    calibration measures it with a 0.2 deg residual (the reference rule, sim/v2/live.py). The aircraft value comes from the
    pre-flight calibration procedure (not built yet, A1)."""
    import numpy as np
    return 1.5 + float(np.random.default_rng(3).normal(0.0, 0.2))


def band_params(mode: str, gsd_m: float, f_px: float):
    """VNAV_VPS_BAND: 'reference' (default: the 2.8 mm profile band, unchanged), 'auto' (from this map's pixel size),
    or 'MIN,MAX' in metres (an explicit test override)."""
    from services.vps.core import VpsParams, band_for_map
    mode = (mode or "reference").strip()
    if mode == "reference":
        return VpsParams()
    if mode == "auto":
        lo, hi = band_for_map(gsd_m, f_px)
    else:
        lo, hi = (float(x) for x in mode.split(","))
        if not 0 < lo < hi:
            raise ValueError(f"VNAV_VPS_BAND {mode!r}: need 0 < MIN < MAX")
    return VpsParams(band_min_agl_m=lo, band_max_agl_m=hi)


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
    from services.fc_bridge.core import load_signing_key
    key = load_signing_key(key_file, repo_root=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    tiles = TileSource(map_dir, key)                     # raises PackageError (named reason) on a bad package
    shape = tuple(int(x) for x in raw.split(","))
    params = band_params(env.get("VNAV_VPS_BAND", "reference"), float(tiles.mpp), float(f_px))
    matcher = SiftTileMatcher(tiles, float(f_px), params=params)
    body = VpsBody(env.get("VNAV_FRAME_RING", default_name("frames")), shape, matcher, params=params,
                   bore_est_deg=float(env.get("VNAV_BORE_EST_DEG", str(_calibrated_boresight_deg()))))
    if env.get("VNAV_VPS_DUMP_DIR"):
        body.dump_dir = env["VNAV_VPS_DUMP_DIR"]
        os.makedirs(body.dump_dir, exist_ok=True)
    return body


def main() -> int:
    return run_process(build_body())


if __name__ == "__main__":
    sys.exit(main())

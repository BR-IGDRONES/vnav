"""Export the synthetic world's map as a SIGNED map package for the split flights (SITL only, D-026 S2).
The package is the same ground as the reference harness (World seed 7, 0.5 m/px), with bounds from the world extent.
Labels: SYNTHETIC world. The signing key is read from a file outside git. Coverage: the SITL map is 500 m square; the
route is inside it with a small margin. BIT coverage uses the margin given at run time (labelled in the gate document)."""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.map.core import file_checksums, write_metadata  # noqa: E402
from sim.v2.world import World  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--key-file", required=True)
    ap.add_argument("--shift-e", type=float, default=0.0,
                    help="FAULT INJECTION: offset the georeference of the whole map by this many metres east (re-signed)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    key = open(a.key_file, "rb").read().strip()
    key = bytes.fromhex(key.decode()) if len(key) == 64 else key
    world = World(seed=7)
    np.save(os.path.join(a.out, "map.npy"), world.raster)
    h, w = world.raster.shape
    meta = {"format": "2.0", "label": "SYNTHETIC world (SITL). Not a real place.", "m_per_px": world.r,
            "bounds": {"e_min": world.E0 + a.shift_e, "e_max": world.E0 + w * world.r + a.shift_e,
                       "n_min": world.N_top - h * world.r, "n_max": world.N_top},
            "files": file_checksums(a.out)}
    write_metadata(a.out, meta, key)
    print(json.dumps({"out": a.out, "shape": [int(h), int(w)], "bounds": meta["bounds"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

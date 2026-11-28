"""Digest of the default Pipeline on a fixed sequence (VIO outage, fixes, near-ground, takeoff). Run from a repo root."""
import hashlib
import json
import math
import os
import sys
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "libs"))
from sim.v2.pipeline import Input, Pipeline
from services.fusion.core import FusionParams

def sequence():
    t = 0.0
    out = []
    for k in range(600):
        t = k * 0.2
        agl = 150.0 if k > 10 else 0.5
        vio_ok = not (200 <= k < 260)              # a 12 s VIO outage
        vio = (0.8 * math.cos(k / 30.0), 0.5 * math.sin(k / 30.0), vio_ok) if vio_ok else (0.0, 0.0, False)
        fix = (0.1 * k, -0.05 * k, 2.0) if (k % 25 == 0 and k > 20) else None
        out.append(Input(t_s=t, vio=vio, fix=fix, agl_m=agl))
    return out

def digest():
    p = Pipeline(FusionParams(seed=7), init_en=(0.0, 0.0), t0=0.0)
    rows = []
    for x in sequence():
        o = p.tick(x)
        rows.append([round(o.east_m, 9), round(o.north_m, 9), round(o.sigma_h_m, 9), o.ladder, o.reason,
                     None if o.gps_input is None else sorted((k, round(v, 9) if isinstance(v, float) else v) for k, v in o.gps_input.items())])
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

if __name__ == "__main__":  # pragma: no cover
    print(digest())

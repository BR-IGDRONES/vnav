#!/usr/bin/env python3
"""Runtime-venv check: the map service's TileSource opens the package (signature, checksums, coverage), reads the
window, and reports the georeference uncertainty field. Run with /srv/victim/venvs/vnav2 (numpy only)."""
import json, os, sys
ROOT = "/srv/victim/vnav2-algo-b"
sys.path.insert(0, ROOT)
from services.map.tiles import TileSource
from services.fc_bridge.core import load_signing_key
W = "/srv/victim/map_standin"
key = load_signing_key(os.path.join(W, "keys", "standin_test.key"), repo_root=ROOT)
pkg = os.path.join(W, "package_sentinel_standin")
ts = TileSource(pkg, key)
b = ts.meta["bounds"]; cx = 0.5 * (b["e_min"] + b["e_max"]); cy = 0.5 * (b["n_min"] + b["n_max"])
win, xy0 = ts.window(cx, cy, 500.0)
print(json.dumps({"loaded": True, "package_id": ts.package_id[:12], "m_per_px": ts.mpp,
                  "map_shape": list(ts.map.shape), "window_shape": list(win.shape), "window_origin_px": xy0,
                  "covers_centre": ts.covers(cx, cy), "georef_sd_m": ts.meta.get("georef_sd_m"),
                  "georef_method": ts.meta.get("georef_method"), "pyramid": ts.meta.get("pyramid")}, indent=2))

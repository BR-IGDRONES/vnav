"""Offline probe of the pixel conventions (Session 1, 28 Nov 2026; run from the repository root; needs the Sentinel-2 data) (no SITL): render known positions at AGL on the Sentinel-2 raster world with zero
boresight error, match them with the harness's own steps, and report the mean error (east, north) against the known truth."""
import math, os, sys
import numpy as np, cv2
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "libs"))
from sim.v2.world import render_view
from sim.v2.world_raster import RasterWorld
from services.vps.backends import SiftBackend, geometry_from_homography
D = "/srv/victim/data/sentinel2"
w = RasterWorld(f"{D}/S2C_43RGM_20251224_0_L2A_gray.npy", f"{D}/S2C_43RGM_20251224_0_L2A_grid.json",
                f"{D}/S2A_43RGM_20260515_1_L2A_gray.npy", f"{D}/S2A_43RGM_20260515_1_L2A_grid.json")
agl, f_px = float(sys.argv[1]) if len(sys.argv) > 1 else 3300.0, 933.3
backend = SiftBackend()
half = 1100.0
errs = []
for (e, n) in [(0, 0), (200, -150), (-300, 250), (400, 100), (-100, -400), (250, 380)]:
    view = render_view(w, e, n, agl, f_px, size=(400, 640), boresight_deg=0.0)
    scale = (agl / f_px) / w.r
    q = cv2.resize(view, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    win, c_map = w.map_window(e, n, half)
    hom = backend.match(q, win)
    if hom is None:
        continue
    pm = hom.H @ np.array([q.shape[1] / 2.0, q.shape[0] / 2.0, 1.0]); pm = pm[:2] / pm[2]
    # the harness's own conversion (live.py): origin of the crop in the map, then E0 + (origin + pm) * r
    cx, cy = w.px_of(e, n)
    origin = (cx - c_map[0], cy - c_map[1])
    fe = w.E0 + (origin[0] + pm[0]) * w.r
    fn = w.N_top - (origin[1] + pm[1]) * w.r
    errs.append((fe - e, fn - n))
    print(f"truth ({e},{n}) pm {pm.round(2)} window c_map {np.round(c_map,2)} -> error east {fe - e:+.2f} m")
if errs:
    print("mean east error", round(float(np.mean([x[0] for x in errs])), 2), "north", round(float(np.mean([x[1] for x in errs])), 2), "over", len(errs))

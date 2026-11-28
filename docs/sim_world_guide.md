# Simulator world and sensor-model guide (Session 3, algo-b)

**Status (28 Nov 2026):** the world builder, camera models and condition variants are built and unit-tested offline
(`tests/test_sim_worlds.py`, 10 tests). **Nothing has been run in Gazebo.** Gazebo is not installed (`docs/gazebo_dry_run.md`,
"NOTHING INSTALLED. Awaiting approved"), and `docs/task_queue.md` has no simulator-ready entry. The VPS benchmark rerun at
160 m, 1 km and 3 km in the simulator is therefore **not done** and is blocked on Session 1's simulator and on the
Gazebo install (needs your approval).

## 1. Terrain world from a DEM and imagery
1. **DEM:** Copernicus GLO-30 tile (public AWS bucket, anonymous HTTPS), e.g.
   `Copernicus_DSM_COG_10_N28_00_E077_00_DEM.tif` for the Greater Noida AOI. Note: GLO-30 is a **surface model (DSM)**:
   buildings and vegetation are included. Licence: Copernicus DEM notice (licences.md section 6), with the notice text in
   every manifest. Record the SHA-256 of the tile.
2. **Resample to the imagery grid:** `tools/sim_worlds/dem_to_grid.py` (export venv, rasterio) puts the DSM on the
   Sentinel-2 grid (EPSG:32643, 10 m) as float32 `.npy` with a JSON description.
3. **Build:** `tools/sim_worlds/build_world.py --dem AOI_dsm.npy --imagery AOI_gray.npy --out DIR --size 513 --texture-m 10`.
   - `--size`: heightmap samples per side, **must be 2^n+1** (Gazebo's rule). 513 samples at 10 m = 5.12 km.
   - `--texture-m`: texture ground size per pixel. 10 = native imagery; smaller values upsample the texture (no new detail).
   - Outputs: `heightmap.png` (16-bit grey, elevation range in the manifest), `texture.png`, `world.sdf` (static terrain
     model, heightmap collision and visual, texture diffuse, sun), `manifest.json` (SHA-256 of each file, elevation range,
     texture resolution, source grids, licence notices, the label).
4. **Orthomosaic later:** the same builder takes an orthomosaic (grey, same grid rules) in place of Sentinel-2. Its
   georeference uncertainty belongs in the map package (see `docs/map_making_guide.md`), not in the world.

Labels on every world: real satellite imagery world (Sentinel-2 texture, GLO-30 DSM terrain), simulated flight. A large
synthetic world is the labelled fallback only.

**Known limits:** the GLO-30 DSM is 30 m posting resampled to 10 m (smooth, no new detail); the Sentinel-2 texture is 10 m;
the terrain includes man-made surface features that a bare-earth DEM would not. Texture and height are not a 1:1 match of the
2025 and 2026 scenes.

## 2. Camera models (`tools/sim_worlds/camera_models.py`)
Each profile carries a label per parameter: MEASURED, CALCULATED (formula or repo profile), ASSUMED (a stated model value
until calibration), or UNVERIFIED (a datasheet value not read in this repo).

| Profile | Size | Pitch | Focal | f (px) | Distortion | Other |
|---|---|---|---|---|---|---|
| OV9281 2.8 mm | 1280 x 800 | 0.003 mm (CALCULATED, repo profile) | 2.8 mm | 933.3 (CALCULATED) | k1, k2 = 0 (ASSUMED, calibration pending) | global shutter; exposure cap 2.0 ms (CALCULATED, repo) |
| AR0234 6 / 12 / 25 mm | 1920 x 1200 (UNVERIFIED) | 3.0 um (UNVERIFIED) | 6 / 12 / 25 mm | 2000 / 4000 / 8333 (depends on the unverified pitch) | 0 (ASSUMED) | exposure cap ASSUMED |

Noise and blur (all ASSUMED): optics blur sigma 0.6 px; full well 10 000 e-; read noise 3 e-; vignetting 10 %. Motion blur
is CALCULATED from speed x exposure / GSD. `apply_camera()` applies blur, motion blur, distortion (when non-zero), vignetting,
gain and exposure, and shot plus read noise, in that order.

## 3. Condition variants (`tools/sim_worlds/conditions_sim.py`)
- **haze** (ASSUMED model): contrast reduced toward a veil level.
- **low light** (ASSUMED model): gamma and gain reduction.
- **season swap** (REAL DATA): replace a masked 20 % of the view or the map with the other date's texture (Dec and May
  Sentinel-2 scenes). This is the real-season test of the matchers.
- **repeating fields** (SYNTHETIC trap, labelled): a block repeated along x inside a window, the look-alike trap.

## 4. Running it in the simulator (when ready)
1. Session 1's simulator must be on `origin/v2` and listed as ready in `docs/task_queue.md`.
2. Install Gazebo (needs your approval; `docs/gazebo_dry_run.md`).
3. Load `world.sdf` with `GZ_SIM_RESOURCE_PATH` pointing at the world directory; check the heightmap loads with the expected
   size and elevation range from the manifest.
4. Run the VPS benchmark at 160 m, 1 km and 3 km on this world, judged by the truth criteria (error against truth, route
   deviation, protection-level violations), and record the code path and commit for each run.

**Untested items** (listed so they are not assumed): Gazebo loading of the heightmap and texture; the SDF's conformance to the
Gazebo version in use; the heightmap z scale and its pos convention in Gazebo.

# Map-making guide: from drone photos to a verified map package

Status (28 Nov 2026): the builder (`services/map/build_package.py`) and its checks are built and tested on a **stand-in**
(the Sentinel-2 Greater Noida AOI treated as an orthomosaic, labelled STAND-IN). **No drone-made orthomosaic has been
built yet**; the OpenDroneMap steps below are the plan and have not been run here.

## 1. What the package is
A directory with `metadata.json` (format 2.0, HMAC-SHA256 signature, SHA-256 of every file), `map.npy` (uint8 grey,
north-up, at the chosen map GSD), pyramid levels `map_L2/L4/L8.npy` (2x, 4x, 8x the GSD), optional `dsm.npy`, and
`check_report.json`. The map service (`services/map/core.py`, `tiles.py`) refuses any package whose signature, checksums
or coverage fail. Nothing in the package is trusted until it verifies.

## 2. Flight and photos (operator)
- Overlap and altitude for the orthomosaic: sized for the GSD you need (the VPS bands need the map GSD, see section 6).
- **Ground control points:** survey at least 5 well-spread, clearly visible points with GNSS (RTK preferred) in the
  projected CRS you will use (UTM, metres). Record each point's position and where it sits in the orthomosaic (pixel
  column and row). Keep the survey logs; they are the georeference evidence.
- Check-point GCPs (not used for the processing) are better for the uncertainty than the processing GCPs.

## 3. Processing (OpenDroneMap, AGPLv3 tool, not shipped in the product)
- Run ODM with the orthophoto and DSM outputs enabled and the output CRS set to a projected UTM zone. **Check the option
  names against the ODM version you install** (not checked here). ODM's output orthophoto is a GeoTIFF.
- The product uses only the output files (orthophoto, DSM). ODM itself is not part of the shipped software.

## 4. The GCP file (for the georeference check)
CSV with the header `name,e,n,col,row`:
- `e,n`: the surveyed position (UTM metres, same EPSG as the orthophoto);
- `col,row`: the pixel position of that point in the orthophoto (native grid, pixel centre convention of the GeoTIFF).
The builder computes the transform's error at each point and reports the RMS, the per-axis RMS (east, north) and the
maximum. `georef_sd_m` is the **larger per-axis RMS** (conservative: a one-axis systematic error is not spread over both
axes). Test: a 4 m east shift gives `georef_sd_m` 4.0 (`tools/map_making/test_gcp_path.py`).

## 5. Build the package
```python
import os
from services.map.build_package import build
from services.fc_bridge.core import load_signing_key
key = load_signing_key("/path/outside/git/map.key", repo_root="/path/to/repo")   # 32 random bytes, mode 600
meta = build(
    ortho="odm_orthophoto.tif", out_dir="/path/to/package",
    key=key, name="Site X orthomosaic, 28 Nov 2026",
    licence_notices=["<your own notice>"],          # REQUIRED; see docs/licences.md for the Copernicus notices if used
    map_gsd=0.5,                                    # map GSD in metres (section 6)
    dsm="odm_dem/dsm.tif",                          # optional
    gcp_csv="gcp.csv",                              # preferred; else georef_sd_m must be declared
    imagery_source="own drone imagery, ODM, date ...",
    synthetic=False, min_coverage=0.5,
)
```
Refusals (no package is written as a result of a refusal, and no value is guessed): unprojected CRS; rotated grid; non-square
pixels; coverage below `min_coverage`; no licence notice; neither GCPs nor a declared `georef_sd_m`. The builder then runs
the service's own verifier on the package and fails if it does not pass.

## 6. The GSD and the bands
The VPS uses the map at the GSD that matches the camera's altitude band: the band's upper limit is about GSD x f_px, so
a coarser map serves higher altitudes (see `docs/algo_b_results.md`, the band table). Choose the base GSD for the
flight profile and keep the pyramid levels (2x, 4x, 8x) for the higher bands. Measured band limits are the 2.8 mm lens
at 146-467 m on a 0.5 m map and about 3-9 km on a 10 m map (operator figures; the AR0234 bands are not verified).

## 7. Read the check report (`check_report.json`)
- `coverage_fraction`: share of the map grid with valid imagery. Low coverage means gaps; the VPS treats them as no-match.
- `native_gsd_m` and `map_gsd_m`: the GSD of the orthophoto and of the map. The map is resampled (area average).
- `projection`: EPSG code. The service needs a metric projection.
- `georeference`: `method` = `gcp` (measured from the GCPs: read `rms_east_m`, `rms_north_m`, `max_m`) or `declared`
  (a value the operator stated, not measured; say so in any report). `georef_sd_m` is the 1-sigma uncertainty that the
  fix-uncertainty model reads (Session 1).
- `dsm`: height range and the fraction of zero or non-finite cells (a large fraction means the DSM is not usable).

## 8. Verify (the service's own check)
`verify_package(path, key)` must return the metadata. `TileSource(path, key)` must open it and read a window (see
`tools/map_making/check_service_load.py`). Keep the signing key outside git (mode 600).

## 9. What the builder does NOT check
- The vertical accuracy of the DSM (only its range and gaps are reported).
- Whether the orthophoto matches the ground at the time of flight (season, construction; the Sentinel-2 test showed a
  season change alone shifts the matcher's accepted fixes by 4-9 m at 10 m GSD).
- Licence terms of the imagery source (the operator writes the notice; the builder refuses an empty notice only).
- Lens distortion and seam quality in the orthophoto.

## 10. Stand-in test (what was actually run)
- `tools/map_making/make_standin_package.py` (export venv): build from the Sentinel-2 AOI (10 m), declared georef 3 m
  (the measured Dec-May control offset, labelled as a stand-in value), pyramid 20/40/80 m; `verify_package` PASS;
  refusals (no licence, no georeference statement) work; a one-byte tamper is detected as CHECKSUM.
- `tools/map_making/test_gcp_path.py`: exact GCPs give 0.0 m; GCPs shifted 4 m give 4.0 m.
- `tools/map_making/check_service_load.py` (runtime venv): `TileSource` opens the stand-in package and reads a window.

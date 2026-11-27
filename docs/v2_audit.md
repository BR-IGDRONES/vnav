# VNAV v2: audit of the existing repository (Phase 0)

Date: 27 Nov 2026. Branch: `v2` (from `dev` at c4106cf). Machine: VPS (code machine). Labels on every number: **SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (not image VIO), calculated 2.8 mm profile** unless stated. Nothing here is a flight result. Nothing was sent to a flight controller.

## 0. How this audit was done (scope, stated plainly)

Read in full: `docs/status.md` (RESUME HERE and the phase table), `CLAUDE.md`, `docs/knowledge_base.md`, `docs/benchmark_suite.md`, `docs/cuda_tensorrt_dryrun.md`, `docs/results_summary.md`, `docs/health_board.md`, `docs/openvins_install_record.md`, `docs/master_guide.md` (sections 0-8), `bench/results/bench1.md`, `bench/results/bench2.md`.

Read the module headers and top-level definitions of all 23 files in `src/` (2,462 lines), and grep'd the rest for the terms that matter here (homography, RANSAC, PnP, DEM, GTSAM, ONNX, TensorRT, threads, wall clock, integrity). Read the first lines and function lists of `sitl/closed_loop_v7.py` and `v8.py` (about 40 KB each), not every line.

Ran the existing unit suite on the VPS (result in §2).

**Not read line by line:** the ~50 scripts in `scripts/`, the archive (`archive/`), `docs/test_register.md`, `docs/test_catalogue.md` (headings only), `docs/openvins_dryrun.md`, `docs/imagery_sources_india.md`, `docs/next_phase_plan.md`, `docs/procurement.md`, the `demo/fallback` reports. These will be read when Phase 2 ports or removes them. Anything in this audit that comes from those files is marked as a grep or heading result.

## 1. Inventory

| Area | Files | Lines (py/sh) | Notes |
|---|---|---|---|
| `src/` | 41 | 2,462 | 23 Python modules: capture (V4L2, Argus), tracker, VIO (interim), VIO error model, VPS (SIFT), map package, particle filter (2-D), coast, health, MAVLink GPS_INPUT, profile loader, calibration tools, honest simulation, world renderer, truth blend, shutdown, logging, HTTP view |
| `sitl/` | 15 | 1,491 | Two closed-loop runners: `closed_loop_v7.py` (39 KB) and `closed_loop_v8.py` (40 KB). Also `.parm` files and tracked `.log` and `.pid` files |
| `scripts/` | 50 | 3,026 | Tools, sweeps, reports, calibration runs, replay, footage VPS prototype, OpenVINS timing harness |
| `tests/` | 52 | 1,231 | 93 tests when run (§2) |
| `bench/` | 9 | 216 | Honest benchmark runners (v1 and v8 suites), metrics, sysmon, results (`bench1`, `bench2`) |
| `demo/` | 18 | 139 | Demo scripts (nominal, failsafe, camera) and `fallback/` (reports and a copy of `results_summary.md`) |
| `sweep/` | 8 | 169 | Lane scripts, report lists |
| `archive/` | 17 | 3,223 | Old closed loops (v3-v6), old filter. Kept for history |
| `backup/` | 2 | — | An `extlinux.conf` copy and an old knowledge base. Tracked in git |
| `calib/` | 12 | — | Profiles (`OV9281_*`, `imx477_35mm`), board PDF and PNG |
| `docs/` | 33 | — | 2 MoP `.docx` (near-duplicate names), 1 MoP `.md`, status, KB, master guide, results, health board and others |

Hard-coded paths: 50 files refer to `/home/jetson` (the bench scripts, the sweep lanes and some docs). They must be made relative before the code runs anywhere else.

Tracked in git and should not be: `sitl/arducopter.log`, `sitl/arducopter_smoke.log`, three `.pid` files, `backup/*`.

## 2. What works, with evidence

| Item | Result | Evidence | Label |
|---|---|---|---|
| Unit suite on the VPS (after the environment fixes in `deploy/vps/setup.md`) | 93 tests: 87 pass, 4 errors (OpenCV 4.6 aruco API in `test_calib.py`), 2 skipped | §4 of `deploy/vps/setup.md` (run 27 Nov 2026) | VPS, not Jetson |
| Camera OV9281, V4L2, kernel timestamps, 60 s | 4800 frames, 0 missing, 12.514 ms, 79.91 fps | `docs/knowledge_base.md` §11; `docs/health_board.md` C-1 | Jetson hardware, verified |
| Camera tracking, 30 s, headless | 2385 frames, 0 missing, GOOD 98 % | `docs/health_board.md` C-2 | Jetson hardware |
| Camera IMX477 mode 2 | 60.00 fps, 0 drops over 8.4 min | `docs/knowledge_base.md` §6 (measured before the 25 Nov configuration change; not re-verified) | Jetson hardware, historical |
| Nominal route with landing (SITL, solo, full render) | route complete, landing, disarm; EKF max 2.8-3.0 m | `docs/health_board.md` S-1, D-1; `ref_solo_full` | SITL, synthetic |
| Failsafe, GPS_INPUT stream stop at 60 s | EKF LAND 8.1 s after the stop; disarm on the ground | `docs/health_board.md` S-2 (PASS, H-2) | SITL, synthetic |
| Honest bench, failsafe case (bench2) | `disarmed_in_route`, 1 failsafe, EKF median 72.9 m after the stop (expected) | `bench/results/bench2.md` | SITL, honest sim |
| Soak, nominal, 30 runs (reduced render) | route complete 30 of 30; EKF failsafe 0 of 30 | `docs/results_summary.md` (27 Nov) | SITL, synthetic |
| Clean process exit | exit 0 in the closed loop and the camera tool (H-3) | `docs/health_board.md` H-3 | SITL and Jetson |
| Coast limits | DEGRADED and LOST by time and by distance (speed bound) | `src/vnav_coast.py`, `tests/test_coast_limits.py` | Unit-tested |
| WGS84 ↔ ECEF ↔ ENU conversion | implemented, unit-tested | `src/vnav_geo.py`, `tests/test_geo.py` (passes in §2 run) | Unit-tested |
| Map package (tiles, metadata, checksums, route match score) | builds and loads | `src/vnav_map.py`, `tests/test_map.py` (passes) | Unit-tested, synthetic data |
| Camera profile loader (no hard-coded camera values) | implemented | `src/vnav_profile.py`, `tests/test_profile.py` (passes) | Unit-tested |
| OpenVINS estimator core | ov_eval RMSE 0.045 m (none), 0.029 m (posyaw); orientation 0.18° / 0.15° | `docs/openvins_install_record.md` §3b | **OpenVINS built-in simulator, feature points, not images, filter started from truth** |
| OpenVINS image timing | median 23.6 ms, p99 27.0 ms per frame after init | `docs/openvins_install_record.md` §3c | **Synthetic images, simulated IMU, one thread** |
| Build dependencies for OpenVINS on the Jetson | installed (approved, 27 Nov) | `docs/openvins_install_record.md` §1 | Jetson |

## 3. What is broken, unfinished or duplicated

### 3.1 The honest baseline fails its own safety gates

From `bench/results/bench2.md` (consensus gate on, sigma adaptation on, honest simulation, 3 seeds per case):

| Case | Filter median / p95 (m) | Coverage (95 %) | NEES median | VPS accepted / attempts | Wrong fixes | Verdict |
|---|---|---|---|---|---|---|
| nominal s0 | 5.75 / 18.0 | 74.8 % | 5.45 | 16 / 293 | **14** | FAIL: over-confident; wrong fixes must be 0 |
| nominal s1 | 6.75 / 16.5 | 70.8 % | 3.37 | 15 / 292 | **15** | FAIL: same |
| nominal s2 | 4.63 / 18.5 | 75.5 % | 3.57 | 14 / 292 | **6** | FAIL: same |
| drop 50 % s0-s2 | 5.4-6.3 / 17-18 | 96.5-100 % | 3.1-4.1 | 8-12 / ~300 | **7-11** | FAIL: wrong fixes |
| look-alike map | 4.9 / 18.5 | 77.7 % | 4.63 | 17 / 296 | 0 | FAIL: coverage below 90 % |
| short loss (30 s) | 6.4 / 15.7 | 99.7 % | 4.77 | 9 / 254 | 0 | Filter err 6.4 m median; **f2s p99 3998 ms** (unexplained) |
| failsafe (stream stop 60 s) | 5.8 / 18.8 | 66.3 % | 5.81 | 14 / 293 | 0 | Failsafe fires; coverage below 90 %. EKF median over the whole run is 72.9 m (the post-stop period is included, so this is not a tracking error) |

Safety gate (`docs/benchmark_suite.md` §4): wrong fixes **must be 0**, coverage **must be at least 90 %**. The baseline fails both in nominal flight. This is the state the v2 work starts from.

### 3.2 The consensus gate starved the filter

- v1 suite (`bench/bench_suite.sh`, no consensus), `bench1.md`: VPS accepted about 35 % of attempts (for example 107 of 273), with 37-96 wrong fixes per run. The 2 safety problems are the wrong fixes and the coverage of 0-4 % (over-confident).
- v8 suite (`bench/bench_suite_v8.sh`, with `--consensus --sigma-adapt`), `bench2.md`: accepted only 8-17 of about 300 attempts (3-6 %). Wrong fixes fell from 37-96 to 6-15 but did not reach 0.

So the consensus gate (a fix is used only when a second accepted fix agrees within 3 m) cut wrong fixes by starving the filter of good ones, and did not remove them. **Do not repeat it.** Use geometry-based rejection and integrity monitoring (A1, A2) instead.

### 3.3 Results are not repeatable

- `docs/results_summary.md` and rule R-1 (`docs/test_catalogue.md`): one run cannot decide a filter verdict. The same nominal case gave mean NEES 2.42 in one run and 0.95 in another. Repeats ranged from 0.50 to 2.00.
- Cause in code: `sitl/closed_loop_v8.py` runs a threaded loop on `time.monotonic()` and `time.time()` (lines 82-155), and the GPS_INPUT sender paces on the wall clock. Results depend on machine load. The v2 design uses one monotonic clock plus a simulated clock (Phase 2).

### 3.4 The uncertainty is not calibrated

- `docs/results_summary.md`: "FILTER UNCERTAINTY: NOT A PASS". 95 % ellipse coverage was 21-59 % in the early runs, and 70-100 % in the later ones. The filter is **over-confident** in most nominal and drop-50 runs (coverage below 90 %, median NEES 3.4-5.5). The accuracy fields sent to ArduPilot come from this uncertainty, so EKF3 currently trusts the position too much.
- The v7 full-length case set was judged "NOT A PASS" (`docs/results_summary.md` 26 Nov matrix). The operator decision was: no more tuning; re-fit on real flight data.

### 3.5 Visual odometry is not image VIO

- `src/vnav_vio.py` (`InterimVio`): frame-to-frame feature tracking with a similarity fit and a flat-ground metric scale (AGL / f_px). It does not use the IMU.
- `src/vnav_vio_model.py` (`VioErrorModel`): the simulator's VIO is the true displacement plus stated errors (1.5-2 % scale, 1-1.5° heading, 0.02 m noise). **All benchmark VIO results use this model, not an image tracker.**
- OpenVINS is built and benchmarked on its own simulator (feature points) and on synthetic images with a simulated IMU. It is not in the pipeline.
- `docs/sitl_params.md` (open fault, not resolved): the VIO north motion does not match the logged SITL truth on the climb (north +1.1 m against truth −10.2 m in the offline replay). The cause is not found. Ruled out: wind, attitude alone, stale truth, lat/lon quantisation, plain median over tracks.

### 3.6 VPS: matcher and geometry are the interim minimum

From `src/vnav_vps.py` (module header and `localize`):
- Matcher: SIFT with a ratio test (`SiftMatcher`). No SuperPoint (correctly excluded for licence, but nothing replaces it yet).
- Geometry: `cv2.findHomography` with RANSAC (3 px), a planar flat-ground assumption, and a homography sanity check. **No PnP, no DEM ray casting, no grazing-angle rejection, no boresight estimate, no covariance from the fit.**
- Verification: inlier count, inlier ratio, homography sanity. No protection level, no integrity monitor.
- Retrieval: none. The VPS searches only a window around the filter's prior (no global search, no DINOv2).
- Map: `src/vnav_map.py` builds a tile package from a single raster. No DEM is read anywhere (grep for `dem`, `dsm`: no hits in `src/`). No map pyramid.

### 3.7 Filter, integrity and health

- `src/vnav_pf.py`: a 2-D particle filter (east, north) with predict (sigma per metre), Mahalanobis gate (3σ), weight update, systematic resampling, injection of fixes when spread is large. **No factor graph (no GTSAM), no IMU preintegration, no baro or rangefinder factors, no estimation of boresight, heading bias, scale or camera-IMU time offset (the bench applies these as fixed injected errors).**
- Integrity: none. grep for `raim`, `protection`, `integrity`: no hits in `src/` or `sitl/closed_loop_v8.py`. No fault detection and exclusion, no protection level, no alert limit.
- Health: `src/vnav_health.py` has GOOD, DEGRADED, LOST, UNRECOVERED and COMPANION_DOWN states, with a few thresholds. **It is not the degradation ladder** (no L1 coast, L2 flight memory, L3 recovery search, L4 ArduPilot dead-reckoning failsafe, L5 land), and it has no hysteresis or recovery confirmation.
- Coast: `src/vnav_coast.py` is good and is kept (time and speed-bound distance limits).
- Flight memory and teach-and-repeat return: none.
- Run-Time Assurance monitor: none. The ArduPilot EKF failsafe is the only independent recovery, and it is tested by stream stop.

### 3.8 Safety findings still open (`docs/health_board.md` §7)

- **S-1b:** dataflash messages stop at 352.5 s in one run; LAND did not descend after 340 s and rose to 27 m. Cause open.
- **S-2:** EKF position jump of 18.2 m in one tick when GPS fixes resume after a 30 s forced LOST. Classified as a correct but abrupt re-anchoring. The step limit (2.5 m per tick, rule S-4) is not implemented, and that run fails it. This is a direct input to the v2 "smoothness" rule.
- **S-4:** EKF jump limit 2.5 m per tick: FAIL in forced-LOST re-acquisition (18.2 m). 2.85 m in nominal and failsafe runs.

### 3.9 Latency

- Frame-to-send and pipeline latency were measured **on the Jetson**, because the bench scripts run there (`/home/jetson/vnav`). Solo full render: frame-to-send p99 201 ms, max 251 ms, which is above the 150 ms p99 budget (`docs/benchmark_suite.md` §3-4). Pipeline only (render removed): p99 150 ms, max 212 ms, at the budget edge (`docs/results_summary.md`).
- Bench2 shortloss case: frame-to-send p99 **3998 ms**. Not explained in any document.
- Render cost (31-39 ms) is inside the frame in the closed loop, which is not the design of the fast path.

### 3.10 Duplicates and conflicting facts

| Item | Problem | Action in v2 |
|---|---|---|
| Two closed-loop runners | `sitl/closed_loop_v7.py` (demo, scripts, `run_case_v7.sh`) and `sitl/closed_loop_v8.py` (bench v8). `status.md` says "one runner `sitl/closed_loop_v7.py`", which is no longer true | Replace both with the v2 simulator (Phase 2). Keep v8 benchmark logic in the port |
| Two MoP `.docx` with near-identical names, plus `docs/installation_mop_v2.md` | Duplicate | Keep one; the rest into `archive/` |
| `demo/fallback/results_summary.md` and `docs/results_summary.md` | Copies diverge | One source (`docs/results_summary.md`) |
| `archive/` and `scripts/run_case*.sh`, `run_matrix_v3..v7` | Several generations of the same runner | Move to `legacy/` (Phase 2) |
| `docs/status.md` vs `docs/knowledge_base.md` vs `docs/cuda_tensorrt_dryrun.md` on CUDA/TensorRT | KB §3 and `status.md` §3 say "not installed". The dry-run (verified by dpkg) says CUDA 13.2.2, cuDNN 9.20.0 and TensorRT 10.16.2 **are installed** | KB correction needs operator approval (`docs/cuda_tensorrt_dryrun.md` §5, decision 1). The v2 docs use the dpkg facts |
| `status.md` says trunk is `master` | Repo HEAD is `consolidate` on origin | Recorded in `deploy/vps/setup.md` |
| Tracked `.pid`, `.log`, `backup/` | Runtime state in git | Remove from git in v2 |
| Calibration tests on OpenCV 4.6 | Code uses the 4.8 aruco API | Decision in `deploy/vps/setup.md` §5 |
| `tests/test_opencv_build.py` | Assumes a venv | Fix in v2 |
| 50 files with `/home/jetson` paths | Not portable | Relative paths in v2 |

## 4. What to keep, what to drop

**Keep (port into v2 with tests):**

| File | Reason |
|---|---|
| `src/vnav_geo.py` | One conversion library, tested. Used everywhere |
| `src/vnav_coast.py` | Coast limits by time and by distance |
| `src/vnav_profile.py`, `calib/profiles/*` | Profile loader. Keep the no-hard-coded-camera rule |
| `src/vnav_v4l2.py` | Kernel timestamps, V4L2 path (verified on the Jetson) |
| `src/vnav_capture.py` | Argus path (the IMX477 is not connected now; keep for the bench) |
| `src/vnav_calib.py` | ChArUco tooling; fix the OpenCV 4.8 API use |
| `src/vnav_shutdown.py`, `src/vnav_logging.py` | Clean exit (H-3 fixed) and disk guard |
| `src/vnav_map.py` | Map package builder with checksums and route score. Extend for DEM and pyramid |
| `src/vnav_tracker.py` | Feature tracker (shared by live and replay) for the interim VIO |
| `src/vnav_mavlink.py` | GPS_INPUT builder: uses the real sigma, no fixed "perfect" values |
| `src/vnav_world.py`, `src/vnav_honest.py`, `src/vnav_truth.py` | Honest simulation ideas (view ≠ map, boresight, AGL error, jitter, look-alike map) |
| `src/vnav_http.py` | Browser view (web_view service) |
| `bench/bench_report.py`, `bench/sysmon.py` and the metric definitions in `docs/benchmark_suite.md` | Honest metrics and pass rules |
| `tests/` (all) | Keep, fix the 4 OpenCV-API tests and the venv test |
| `docs/` (KB, master guide, health board, results, test catalogue) | Keep as history and as inputs |

**Drop or move to `legacy/`:**

| Item | Reason |
|---|---|
| `sitl/closed_loop_v7.py`, `sitl/closed_loop_v8.py` and their `run_instance*.sh` | Threaded wall-clock runners; replaced by the v2 simulator on a simulated clock |
| `src/vnav_pf.py` | Interim 2-D particle filter. Kept only as a baseline until the GTSAM fusion (A6) is measured against it |
| `src/vnav_vio_model.py` | Error model. Kept only as the baseline comparator for the honest suite |
| `src/vnav_vps.py` | Interim SIFT matcher. The v2 VPS keeps its interface and gets the new backends (A3) |
| `sweep/*.sh`, `scripts/run_case*.sh`, `scripts/run_matrix_v*.sh`, `archive/` | Old lanes with `/home/jetson` paths |
| `backup/*` | Not for git |
| `sitl/*.log`, `sitl/*.pid` | Runtime state |
| `demo/fallback/` duplicates | One copy kept |

## 5. Lessons carried into v2 (with the evidence)

1. **Geometry first.** The honest baseline's VPS fixes are wrong because the geometry is wrong. The camera's boresight (1.5° roll, -1.0° pitch) and the attitude are not in the pipeline's model, and the flat-ground homography ignores terrain. `docs/benchmark_suite.md` §1 and §5: boresight is not identifiable on the constant-altitude route. v2 uses PnP with DEM ray casting, grazing-angle rejection and online boresight from residuals over varied flight segments (A1).
2. **Do not starve the filter to make it safe.** The consensus gate cut accepted fixes to 3-6 % (§3.2). v2 uses integrity (protection levels, fault exclusion) instead of a blanket gate (A2).
3. **Repeatable runs.** Wall-clock threads gave results that vary between runs (§3.3). v2 uses a simulated clock in lockstep, deterministic replay and a same-seed determinism test (Phase 2 and 5).
4. **Uncertainty must not be over-confident.** Coverage was 66-76 % in nominal and failsafe cases (§3.1, §3.4). v2 re-calibrates the covariance (A2, A6) and gates the output on it.
5. **S-1, S-2, S-3 findings.** S-3 (truth glitch) was fixed (0.1-0.2 % of ticks). S-1 (EKF failsafe in nominal flight) is 0 of 30 after the fix, with the caveat that 0 of 30 is not a statistical proof. S-2 (18.2 m EKF jump) is open, and v2 must have a jump limit (rate-limited, announced resets). S-1b (LAND did not descend) is open.
6. **Labels on every number.** The repo already uses SITL, SYNTHETIC, HONEST SIMULATION and VIO ERROR MODEL labels. v2 keeps them and adds the machine (VPS or Jetson) to every timing number.
7. **Do not compare VPS and Jetson timing.** The old latency numbers came from the Jetson. The VPS numbers are relative only.

## 6. Open items and risks entering Phase 1

| # | Item | Impact | Owner |
|---|---|---|---|
| 1 | Licences for the new matchers, DINOv2, Copernicus data, OpenVINS (GPLv3), GTSAM and others are not verified | Blocks A3, A4, A5, A6 in a commercial product | Phase 1 (`docs/licences.md`) |
| 2 | OpenCV 4.6 (VPS) vs 4.8 (Jetson) | 4 calibration tests error on the VPS; API mismatch risk | Phase 2 (decision in `deploy/vps/setup.md`) |
| 3 | ArduPilot 4.7.3 SITL not installed on the VPS | Blocks the Phase 2 gate (demo-v4 behaviour in SITL) | Phase 2 install, recorded |
| 4 | Lens focal length for the OV9281 is pending (H-7); the OV9281 profile is uncalibrated | Baseline uses the calculated 2.8 mm profile only | Operator |
| 5 | Exposure units not verified (`docs/exposure_units.md`) | Do not use the exposure control for flight | Operator (mains-flicker test) |
| 6 | IMX477 not connected (bench camera) | No IMX477 test possible now | Operator |
| 7 | Jetson CUDA/TensorRT/cuDNN: installed, not on hold | Accidental JetPack 7.2.2 upgrade would break TensorRT engines | Operator (decision 2 in `docs/cuda_tensorrt_dryrun.md`) |
| 8 | KB and status say CUDA is not installed | Documentation error | Operator approval for the KB edit |
| 9 | VIO north-axis fault on the SITL climb (`docs/sitl_params.md`) | Unknown error source in the VIO path | Phase 4 A5 |
| 10 | Disk on the VPS: 17-68 GB free during the session | Large logs or builds could fill it | Log cap in Phase 2 |
| 11 | No ArduPilot, GTSAM, ONNX Runtime or pybind11 yet on the VPS | Phase 2-4 blocked until installed | Install and record in Phase 2 |
| 12 | ONNX Runtime and TensorRT on the Jetson: `import tensorrt` not checked | Matcher backend cannot be tested on the Jetson yet | `deploy/jetson/required_packages.md` J6 |

## 7. Verdict

The repository has useful, tested pieces (geo, coast, profile, V4L2 capture, map package, GPS_INPUT builder, honest simulation ideas, the benchmark metrics) and a working SITL chain that passes its nominal and failsafe demo tests. It does not yet have the v2 architecture: image VIO, integrity, real geometry, a factor-graph fusion, a degradation ladder, a deterministic simulator, or a licence-clean matcher stack. The honest baseline is not safe: it has 6-15 wrong fixes per nominal run and coverage 66-76 %.

**Decision for Phase 1:** keep the pieces listed in §4, replace the runners and the filter through the phases, and measure each change against the honest baseline (`bench2`, ported in Phase 3).

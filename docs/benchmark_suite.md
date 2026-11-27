# Benchmark suite (honest simulation), defined 27 Nov 2026

Labels on every number: **SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (not image VIO), calculated 2.8 mm profile.** Nothing here is a flight result. Nothing was sent to a flight controller.

Why this suite exists: the earlier runs used one synthetic raster for both the camera view and the VPS map. That is the easy case (identical images, no sensor error). The honest suite changes that. Optimising on the easy case is not meaningful.

## 1. What the honest simulation adds (`src/vnav_honest.py`, flag `--honest`)

| Item | Setting | Where applied |
|---|---|---|
| Map vs view (N-1) | Camera view differs from the VPS map: smooth lighting gain 0.8–1.2 and offset ±15; 20 % of the area re-textured (season/colour, mean shift ±20); 10 % of bright buildings removed, 5 % added; six soft shadows (×0.7) | Camera view only. The map is unchanged |
| Boresight | 1.5° roll, −1.0° pitch (camera mounting error) | Render only. The pipeline's attitude does not know it |
| VIO scale and heading bias | 2.0 % scale, 1.5° heading (injected, VIO error model) | Existing options `--vio-scale-pct 2.0 --vio-heading-deg 1.5` |
| AGL error | Measured height = truth × 1.02 + noise (0.15 m) | Envelope, normalisation |
| Timestamp jitter | Each VPS fix stamped with N(0, 30 ms) error | Filter time lookup |
| Look-alike map (N-2, `--decoy`) | A 320 m block copied 110 m east, written over the map. The camera view keeps the true block | Map only |
| Short-loss recovery (N-3) | VPS forced LOST for 30 s starting at 150 s (`--lost-from 150 --lost-for 30`) | Existing option |
| Failsafe | GPS_INPUT stream stopped at 60 s (`--stream-stop 60`) | Existing option |

Limits, stated: the VIO is still the error model (not image VIO); the map differences are synthetic and do not model real seasonal change; the boresight is constant over the route.

## 2. The fixed suite (`bench/bench_suite.sh`, `bench/bench_suite_v8.sh`)

Serial, one SITL instance, **full rendering** (no render-on-demand), so the latency numbers are solo. Each case runs the same common options: honest on, VIO error model, `--end-at-route-end`, filter prior `--pf-scale-sd 0.01 --pf-heading-deg 1.5`, VPS floor 0.5 m.

| Case | Extra options | Repeats |
|---|---|---|
| honest nominal | `--seed 0/1/2` | 3 |
| honest 50 % fix removal | `--seed 0/1/2 --drop 0.5` | 3 |
| look-alike map | `--seed 0 --decoy` | 1 |
| short loss (N-3) | `--seed 0 --lost-from 150 --lost-for 30` | 1 |
| failsafe | `--seed 0 --stream-stop 60` | 1 |

Calibration seeds (3 and 4) are reserved for any tuning, so the benchmark seeds are not used to fit numbers.

## 3. Metrics and pass rules

| Metric | Definition | Rule |
|---|---|---|
| Filter error | |filter − truth| over the route phase: median, p95, max | report |
| EKF error | from `summary.json` (route phase) | report |
| Coverage | share of route ticks with NEES ≤ 5.991 (95 % ellipse, full 2×2 covariance) | must be ≥ 90 % (below = over-confident) |
| NEES | d^T P⁻¹ d per tick, route phase | median reported; must not fall far below 2 (too wide) without reason |
| VPS acceptance | accepted / attempted | report |
| Wrong fixes | accepted VPS fix with error to truth > 5 m | **must be 0** |
| Pipeline latency | frame-to-send median and p99 (solo), pipeline-only median and p99 | p99 under 150 ms (MoP budget) |
| CPU and memory | `bench/sysmon.py`: system CPU % mean, RAM used peak | report |
| EKF failsafe count | `EKF Failsafe` status text in events | must be 0 in nominal and honest-nominal cases |

Aggregation: `bench/bench_report.py <prefix>` writes `bench/results/<prefix>.json` and `.md`. Groups: nominal (×3) and drop50 (×3), mean of the per-run values (rule R-1: no single run is a verdict).

## 4. Safety rule for any change

A change is kept only if the benchmark improves **and** no safety metric gets worse: wrong fixes stay at 0, coverage stays ≥ 90 %, EKF failsafe count stays at 0 in nominal cases, latency p99 stays under 150 ms.

## 5. Known open items (not in the suite yet)
- Image-based VIO (OpenVINS) is not in the loop; the suite uses the error model.
- Boresight estimation from cruise-phase residuals is not identifiable (constant altitude and attitude on the route); see `docs/results_summary.md`.
- Auto-calibration convergence test (wrong intrinsics) is not in the suite.

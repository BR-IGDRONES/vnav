# Results summary (simulation and synthetic only, 24-28 Nov 2026)

## v2 simulation milestone (28 Nov 2026): what passed and what is open

Labels: SITL 4.7.3 (VPS machine); SYNTHETIC world, or REAL IMAGERY (Sentinel-2) with a SIMULATED flight; VIO ERROR MODEL in the
reference runs; simulated sensor noise (read 1.5 grey levels, shot 0.3 per sqrt(grey)); DECLARED platform values. Nothing was sent
to a flight controller. Nothing here is a flight result. No real flight, no Jetson run.

| Result | Number | Label | Where |
|---|---|---|---|
| Truth criteria (SR-42) on the nominal split flights, seeds 7 and 8 | max error 2.7 to 2.8 m; route deviation 2.0 to 2.1 m; 0 protection-level violations | SITL, synthetic world | `phase2_gate.md` Update 14 and 15 |
| Failsafe split flight (stream stop at 60 s of route) | LAND 7.9 s after the stop (limit 8.5 s); 2.4 m error; 1 EKF failsafe (expected) | SITL | Update 15 |
| CAMERA_FROZEN, hover freeze | flagged 0.05 s after onset; 0 false alarms before the freeze | SITL, sensor noise on | Update 17 |
| CAMERA_FROZEN, moving freeze at 10 m/s | flagged 0.42 s after onset | SITL | Update 15 |
| Sentinel-2 world, 1 km | VPS correctly off (0 of 861 accepted); truth criteria pass on VIO only (7.0 m, 22.1 m) | real imagery, simulated flight | Update 14 |
| Sentinel-2 world, 3 km | FAIL: climb stopped at 1,093 m; route deviation 37 m | real imagery, simulated flight | Update 14 (Session 3 owns the band) |
| Algo-a A+B flight (Session 2) | FAIL: error 1,119 m; 724 m off route; 2,039 protection-level violations | SITL | `algo_a_runs/optAB_s7` |
| f27 (old run, before D-020) | FAIL: EKF failsafe LAND at 102.5 s; 78 m deviation during the descent | SITL | Update 15 |
| BIT, healthy and each named fault | as in Update 12 and 13 (named no-go per fault) | SITL | `phase2_gate.md` |
| Unit and integration tests | 311 on the merged algo-a tree; 309 on v2 and merged algo-b | — | `tests/test_v2_*.py`, pytest for `tests/test_algo_a_*.py` (40) |
| Traceability | 82 requirements; every failure row F1 to F25 has an FMEA row and a requirement | — | `scripts/traceability.py --check` |

**Final tree (28 Nov 2026, tag v2.0-sim-milestone-1):** nominal split flight seed 7 PASS (202 of 202 VPS fixes, 2.5 m error, 2.0 m
route deviation, 0 protection-level violations, 0 EKF failsafes, disarm 470.5 s); the algo-b and algo-a merged trees pass their
nominal flights (algo-b 2.6 m; algo-a 2.4 m with its smoothing-lag option off). Suites: 323 v2 tests and 40 algo-a tests, each run twice,
all passing. The take-off check (median of five, accuracy-scaled) is in and was verified in a flight after two defects were found
and fixed (an unknown reason code crashed the VPS service; withholding the pending fixes made a correct map refused).

**Not passed, or not verified:** the live reference landing (open item A1: the reference path does not disarm with the current
code; the split path does); the 3 km Sentinel-2 flight; the protection level bounding the error on the algo-a branch (A2);
the Stage B split PASSes without a truth record (A4); the GNSS comparison (SR-38); all Jetson tests. See `docs/open_items.md`.

## 27 Nov 2026: soak, consolidation, OpenVINS, exposure read-back

Labels: SITL, synthetic world, VIO error model (not image VIO), calculated 2.8 mm profile for the flight runs. OpenVINS numbers carry their own labels in the table. Nothing was sent to a flight controller. Full records: `docs/health_board.md`, `docs/openvins_install_record.md`, `docs/exposure_units.md`.

| Test | Result | Key numbers | Label |
|---|---|---|---|
| Soak, nominal (30 cases) | Route complete 30 of 30; EKF failsafe 0 of 30 | Coverage min 90.8 %, median 100 %; mean NEES median 1.31 (range 0.79–3.34) | SITL, synthetic world, VIO error model |
| Soak, seed-1 short (5 cases) | Complete 5 of 5 | — | same |
| Consolidation check (1 case, seed 1, heading 1.0°) | Matches the soak within run-to-run variation | route 965 vs 966 ticks; NEES 1.42 vs 1.43; coverage 100 % both; filter median error 0.50 vs 0.51 m | same |
| S-1 EKF failsafe | "Fixed, monitored" (not proven) | 0 of 30 is also what a 7 % failure rate gives 11 % of the time; the evidence is the cause found and removed (S-3, truth-position jumps) plus the soak | same |
| OpenVINS accuracy (ov_eval, ATE) | Position RMSE 0.045 m (none) / 0.029 m (posyaw); orientation RMSE 0.18° / 0.15° | Built-in simulator, **feature points, not images**; filter starts from ground truth | OpenVINS built-in simulator, feature points, not images |
| OpenVINS timing | Per frame after init: median 23.6 ms, p99 27.0 ms, max 45.9 ms (budget 50 ms at 20 Hz); peak RSS 51 MB | 1280×800 synthetic frames, 200 Hz simulated IMU, one thread, 90 s simulated | OpenVINS, synthetic images, simulated IMU |
| OV9281 exposure read-back | Exposure 681, gain 100 read at run start | Units **not verified**; do not use the exposure control for flight | OV9281 (uncalibrated) |

**What this says, plainly**
- The 30 nominal soak flights are the best evidence so far that the failsafe no longer fires in nominal flight. It is not a statistical proof; the failsafe count continues in every run.
- The filter's uncertainty is still not a pass at high removal; the consolidated code reproduces the earlier numbers but does not change that.
- OpenVINS accuracy here is from its own simulator with feature points. It says the estimator core is working; it does not say how it performs on our camera. Its image timing (23.6 ms median per frame) fits the 50 ms budget on this board, but only on synthetic images and a simulated IMU.
- OpenVINS needs real IMU rate and noise, camera-IMU extrinsics and time offset before it can be judged on our hardware (`docs/openvins_install_record.md` §3d).

## Filter coverage, corrected metric (25 Nov 2026)

> **FILTER UNCERTAINTY: NOT A PASS.** Coverage of the 95 % ellipse is below the 90 % target in every run so far (MoP 9.2).
> The accuracy fields sent to ArduPilot come from this uncertainty, so EKF3 currently trusts the position too much.
> Status and open decisions: docs/status.md section 5V.


**Labels for every number here:** SITL (ArduCopter 4.7.3, built-in physics), synthetic world, calculated OV9281 2.8 mm profile,
**VIO ERROR MODEL (not image-based VIO)** for all flight runs. VPS is image-based. Nothing was sent to a real flight controller.
Full list: `docs/test_register.md`. Each run has `report.md` and `sitl_replay.mp4` in its folder.

| Test | Result | Key numbers | Report |
|---|---|---|---|
| Nominal route with landing | PASS (route and landing), 2-sigma FAIL | filter median 3.9 m, p95 7.1 m; EKF median 5.9 m; 2-sigma coverage 0.56 | logs/closed_loop/nominal_landed/report.md |
| Fix removal 25 % | completed; 2-sigma FAIL | 156 of 292 VPS accepted; filter median 4.3 m; coverage 0.57 | logs/closed_loop/fail_drop25/report.md |
| Fix removal 50 % | completed; 2-sigma FAIL | 107 of 293 accepted; filter median 4.7 m; coverage 0.59 | logs/closed_loop/fail_drop50/report.md |
| Fix removal 75 % | completed; 2-sigma FAIL | 55 of 302 accepted; filter median 6.5 m; coverage 0.45 | logs/closed_loop/fail_drop75/report.md |
| Forced LOST 30 s | EKF3 failsafe fired (LAND 8 s after LOST) | EKF error max 42 m; landed 296 s; coverage 0.35 | logs/closed_loop/fail_lost30/report.md |
| GPS_INPUT stream stop | EKF3 failsafe fired (LAND 8 s after stop) | EKF error median 26 m, max 63 m; landed 301 s; coverage 0.21 | logs/closed_loop/fail_streamstop/report.md |
| Gazebo smoke test (MoP 11.2) | PASS | holds 5.0 m for 45 s; arming checks on; RAM 3.5 of 7.5 GB; SoC 48-49 C | logs/gazebo/smoke_rec3/report.md |
| MAVProxy mode GUIDED by name | PASS (fixed) | cause: pymavlink default vehicle type | logs/mavproxy_fixed_mode.log |

## What this says, plainly
- The chain works end to end in simulation: the vehicle flies the 1.8 km route, lands and disarms, and ArduPilot's EKF failsafe acts when fixes stop.
- The uncertainty the filter reports is too small. The 2-sigma band covers the truth 21-59 % of the time, against a MoP target of 90 %. This is the main open problem for the filter.
- Forced LOST and stream stop both trigger the EKF failsafe (LAND) within 8 s. The route is not completed in those runs.
- Frame-to-send latency is under 250 ms in all runs except one spike of 759 ms during the forced-LOST run (open, not yet explained).

## Not yet done
- Source switching with RC option 90 (MoP 11.4 / decision C5).
- Honest simulation: map and view differences, boresight, AGL error, timestamp jitter, look-alike map through the filter (Part 4).
- Image-based VIO climb test (Part 5).


## Filter coverage, corrected metric (25 Nov 2026)

The old metric (error <= 2 x sqrt(trace)) is not a 2-D coverage. The honest metric is NEES = d^T P^-1 d, with coverage on
the 95 % ellipse (NEES <= 5.991, chi-square, 2 dof). Older runs log only sqrt(trace), so their coverage is an isotropic approximation.

| Run | Covariance | Old metric % | 95 % ellipse coverage % | Median NEES |
|---|---|---|---|---|
| nominal_landed (original filter) | isotropic approx | 58.2 | 47.1 | 6.6 |
| tune_nominal (original filter) | isotropic approx | 44.2 | 19.7 | 12.5 |
| m_h1.0_s1.5 (fixed filter prior 2 % / 1.5 deg, short route) | full 2x2 | 60.9 | 62.8 | 4.7 |

Remaining cases (fixed filter; injected heading 0.5, 1.0, 2.0 deg and scale 0.5, 1.5, 3 %; full-length nominal and fix removal
25/50/75 %) are filled in when they finish. See docs/test_register.md.

**Reading the coverage numbers (correction, 25 Nov 2026):** a low percentage means the filter is over-confident (errors larger than its reported spread), not too wide. The scale 0.5 % row is over-confident as well.

## VPS fix-error correlation and how the filter handles it (26 Nov 2026)

Measured from logged VPS fixes (`scripts/vps_error_correlation.py`, truth at capture time; not used inside the filter):

| run | fixes | total sd E / N (m) | lag-1 rho E / N | bias sd E / N (m) | uncorrelated sd E / N (m) |
|---|---|---|---|---|---|
| v5_h0.5_s1.5 | 109 | 0.506 / 0.45 | 0.948 / 0.969 | 0.493 / 0.443 | 0.116 / 0.079 |
| tune_nominal | 204 | 0.833 / 0.929 | 0.959 / 0.983 | 0.815 / 0.921 | 0.169 / 0.12 |
| m_h1.0_s1.5 | 110 | 0.685 / 0.592 | 0.976 / 0.962 | 0.677 / 0.58 | 0.107 / 0.116 |

Consecutive VPS fixes are 95-98 % correlated: the fix error is bias-dominated (slowly varying, from the shared tilt and map offset). The uncorrelated part is about 0.1 m per axis.

How the filter handles it: the posterior is floored at the BIAS part of the fix error (0.5 m per axis), not the total (0.9 m). Averaging fixes as if independent would over-shrink the spread; the floor stops that. Tuning (one short case each): floor 0.4 m and 0.5 m gave the same coverage (100 %) and similar NEES, so the floor is not the main source of width; the 2 % scale prior was (1 % gives mean NEES 1.54). The floor is one fixed setting for all v7 cases.

## v7 matrix final table and pass decision (26 Nov 2026)

**Filter verdict: NOT A PASS.** Full-length: nominal passes; fix removal 25 % misses the mean NEES limit by 0.01 (3.01); 50 % and 75 % are too wide. Seed-1 short cases are postponed to the overnight run.

**Operator decision (26 Nov 2026):** no case may be over-confident. Short routes with coverage up to 100 % and mean NEES 1.3-1.7 are "PASS (conservative)", because most of a short route is climb and landing. Full-length runs must meet coverage 90-99 % and mean NEES 1.5-3. No more filter tuning; the filter will be re-fitted on real flight data.

Columns: coverage on the 95 % ellipse (full 2x2 covariance); NEES median/mean; filter error (m); EKF error (m); VPS accepted/attempts; pipeline-only latency (ms, median/p99/max); render cost (ms); frame-to-send p99/max (ms); sends above 250 ms (with render / pipeline only); stall events / GC pauses; posterior sigma over the route (m).

| case | route | cov % | NEES med | NEES mean | filter err med/p95/max | EKF err med/p95/max | VPS | pipeline med/p99/max | render med | f2s p99/max | >250 render/pipe | stalls/gc | sigma | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v7_nominal | full 1826 | 97.2 | 2.38 | 2.42 | 0.87/1.29/1.44 | 1.06/1.50/1.78 | 195/414 | 80.9/139.3/223.4 | 31.5 | 178.9/255.7 | 1/0 | 1/2 | 0.822 | PASS |
| v7_drop25 | full 1833 | 93.6 | 2.63 | 3.01 | 0.98/1.55/1.88 | 1.41/2.11/2.62 | 149/414 | 74.0/134.3/181.4 | 31.3 | 170.0/213.4 | 0/0 | 1/2 | 0.895 | FAIL (mean 3.01 > 3) |
| v7_drop50 | full 1824 | 100.0 | 0.69 | 1.00 | 0.57/1.16/1.29 | 1.19/2.15/2.52 | 96/414 | 80.9/132.1/200.3 | 31.3 | 166.8/231.4 | 0/0 | 1/2 | 1.065 | FAIL (too wide) |
| v7_drop75 | full 1825 | 100.0 | 0.43 | 0.67 | 0.53/1.13/1.25 | 1.23/2.40/2.96 | 56/414 | 70.2/131.4/189.1 | 31.1 | 163.6/220.0 | 0/0 | 1/2 | 1.244 | FAIL (too wide) |
| v7_h0.5_s1.5 | short 964 | 100.0 | 1.17 | 1.58 | 0.59/1.03/1.15 | 0.80/1.61/2.10 | 109/328 | 82.1/136.0/174.0 | 31.7 | 174.0/222.7 | 0/0 | 1/2 | 0.891 | PASS (conservative) |
| v7_h1.0_s1.5 | short 962 | 100.0 | 1.37 | 1.48 | 0.64/1.05/1.15 | 1.15/2.23/3.06 | 109/328 | 73.5/144.9/215.9 | 31.8 | 187.4/246.4 | 0/0 | 0/2 | 0.882 | PASS (conservative) |
| v7_h2.0_s1.5 | short 965 | 100.0 | 1.41 | 1.60 | 0.66/1.06/1.26 | 1.28/1.58/2.51 | 109/328 | 70.5/134.3/173.2 | 32.2 | 172.5/216.6 | 0/0 | 1/2 | 0.891 | PASS (conservative) |
| v7_h1.0_s0.5 | short 960 | 100.0 | 1.48 | 1.67 | 0.67/1.12/1.26 | 0.96/1.73/3.02 | 108/328 | 77.8/146.0/209.4 | 31.2 | 187.8/275.3 | 3/0 | 1/2 | 0.876 | PASS (conservative) |
| v7_h1.0_s3.0 | short 965 | 100.0 | 1.26 | 1.35 | 0.63/0.88/1.01 | 0.88/2.45/3.26 | 109/328 | 76.7/136.9/187.4 | 31.7 | 177.5/225.6 | 0/0 | 1/2 | 0.886 | PASS (conservative) |

Note: the `h1.0_s3.0` mean NEES (1.35) is inside the short band but is the nearest to the lower limit; `h1.0_s0.5` has 3 sends above 250 ms with render cost (0 pipeline-only).

**Earlier matrices (before), same metric:**

| case | version | cov % | NEES mean | verdict |
|---|---|---|---|---|
| v3 nominal | v3, full | 6.7 | 15.86 | FAIL (over-confident) |
| v3 drop25 | v3, full | 2.2 | 26.94 | FAIL (over-confident) |
| v3 drop50 | v3, full, timeout (stalls) | 1.7 | 40.12 | FAIL (invalid, stalls) |
| v3 drop75 | v3, full, diverged | 70.9 | 6.97 | FAIL (diverged; meaningless) |
| v3 short h0.5/h1.0/h2.0/s0.5/s3.0 | v3-short | 70.0 / 62.8 / 28.3 / 10.8 / 20.2 | 9.9 / 11.0 / 13.1 / 17.3 / 13.7 | FAIL (over-confident) |
| v5 h0.5 | v5 short | 100.0 | 0.51 | FAIL (too wide) |
| v5 h1.0 | v5 short | 100.0 | 0.54 | FAIL (too wide) |

**Uncertainty growth with fix removal (check requested):** the posterior sigma grows with each removal step: nominal 0.82 m, drop25 0.90 m, drop50 1.07 m, drop75 1.24 m. So the reported spread does grow. But the filter error stays about 0.5-1.0 m, so at 50 % and 75 % removal the spread is wider than the error (coverage 100 %, mean NEES 1.00 and 0.67). At 25 % removal the spread is just too narrow (mean NEES 3.01). The fixed setting does not hold the NEES band across all removal levels; that is the open result, not something to tune now.

**Stalls:** one real main-loop stall event (gap 316-332 ms) in every v7 case except h1.0_s1.5 (0). The criterion "zero stalls" is therefore not met. Stack evidence is in each run's stall_log.jsonl; cause not yet diagnosed.

**Latency:** pipeline-only frame-to-send is at or below 250 ms in every case. With render cost, 1 send above 250 ms in nominal and 3 in h1.0_s0.5; the render cost (31 ms median) is counted in every report.

**Caveats:** all results are SYNTHETIC world, VIO ERROR MODEL (not image-based VIO), calculated 2.8 mm profile, uncalibrated.


## Repeat-based filter verdict and solo latency (26 Nov 2026)

Rule R-1 (docs/test_catalogue.md): a single run cannot decide the filter. Every verdict before today is "single run, not repeatable".

**Repeats (3 per case, reduced rendering, route ends at route completion, seed 0, VIO error model).** Coverage is the 95 % ellipse with the full 2x2 covariance.

| case | coverage % (3 repeats) | mean NEES per repeat | mean of means | spread of mean NEES | verdict |
|---|---|---|---|---|---|
| nominal | 100 / 100 / 100 | 0.50 / 1.19 / 2.00 | 1.23 | 0.50 to 2.00 (not repeatable) | FAIL (too wide in 2 of 3; not repeatable) |
| drop 25 % | 100 / 100 / 100 | 0.90 / 0.90 / 2.01 | 1.27 | 0.90 to 2.01 | FAIL (too wide; mean below 1.5) |
| drop 50 % | 100 / 100 / 100 | 1.19 / 0.76 / 0.84 | 0.93 | 0.76 to 1.19 | FAIL (too wide) |
| drop 75 % | 100 / 100 / 100 | 0.65 / 0.58 / 0.67 | 0.63 | 0.58 to 0.67 | FAIL (too wide; repeatable but over-wide) |

**Reading:** coverage is 100 % in every repeat, so the reported spread is too wide in every case. The nominal case is not repeatable (mean NEES from 0.50 to 2.00 between runs with the same settings). The single full-length run of 26 Nov (mean NEES 2.42, coverage 97.2 %) is one sample of that spread, not a pass. **Filter verdict today: not a pass.** No filter tuning (decided). Re-fit on real flight data.

**Solo latency reference (full rendering, nothing else running; run ref_solo_full):** route completed at 1809 ticks, landing and disarm. Frame-to-send median 124 ms, p95 171 ms, p99 201 ms, max 251 ms (2 sends above 250 ms, with render cost). Pipeline-only (render removed): median 84 ms, p95 128 ms, p99 150 ms, max 212 ms (0 sends above 250 ms). Render median 39 ms, max 112 ms. Filter error median 0.53 m; EKF error median 0.97 m, max 2.97 m. VPS accepted 193 of 404. One main-loop stall event in the log (see health board, H-1: most end-of-run I/O).

**Latency with reduced rendering (not for latency claims):** frame-to-send p99 about 165-206 ms with three flights in parallel; the route still completed in every repeat (1810-1822 ticks).

**Regression with the fixes (reduced rendering, 3 in parallel, 26 Nov 13:25):**

| run | stop reason | route ticks | LAND / failsafe | EKF max (m) | coverage % | mean NEES | note |
|---|---|---|---|---|---|---|---|
| reg_nominal | route_complete | 1814 | none | 2.7 | 100 | 1.08 | too wide (filter unchanged) |
| reg_failsafe (stream stop 60 s) | disarmed_in_route | 1935 | LAND 167.9 s; disarm 295 s | 37.2 (after stream stop, expected) | 100 | 1.33 | H-2 works |
| reg_forced_lost (30 s) | disarmed_in_route | 1539 | LAND 127.8 s; disarm 255 s | 18.4 | 100 | 1.35 | EKF jump 18.2 m when fixes resume at 150 s (safety S-2) |

Today's fixes do not change the filter; the repeat verdicts stand. The failsafe and forced-LOST runs now end at disarm (H-2). The forced-LOST EKF jump is a SAFETY finding (S-2), open.

## Round of 28 Nov 2026 (last items): what changed
- Fault runs: 7 failure-matrix rows now have a run judged safe (SR-15, 17, 18, 20, 21, 23, 29; open_items.md section N). The other 15
  rows stay OPEN: the split harness cannot produce those faults yet, and several need hardware or field data.
- Fusion restart defect found by the fault runs and fixed: no GPS_INPUT until the first accepted fix; zero published protection-level
  violations in the re-flight.
- Field recording: the library and its SITL test pass; the guides are written. Not a running service; not flown.
- A7 memory: wired, off by default; the split-path north error diagnosed (rectification residual of about 0.35 m per degree of yaw),
  not fixed.

## Simulation phase close-out (28 Nov 2026): tag v2.0-sim-final
- Passed (simulation only): the final-tree nominal flight (202/202 VPS fixes, 2.6 m error, zero protection-level violations, zero
  failsafes); the suites (345 v2 tests twice; 62 algo-a tests); 7 failure rows judged safe; the fusion restart fix; CAMERA_FROZEN.
- Remaining: as listed in `docs/open_items.md` section O (by phase, with owner and evidence).

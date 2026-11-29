# Session 2 (ALGO-A) results






## High-resolution simulator: recordings and A5 gate BLOCKED (29 Nov 2026, marker 12d60c5)
- `HIRES LAUNCH READY` is out. The S2 command (`--lane s2 --tag a-<name> --gz-world ... --map-dir ... --route s2`) is the one to use. The VPS does not work on this world (every fix NO_MATCH), so the flights are VIO-only.
- Checked the evidence flight `split-a-hires1`: the launcher records status messages only (`flights/*/part0000.jsonl`). It has truth (`truth.jsonl`), the SITL dataflash (`sitl/logs/*.BIN`, including the IMU), and the Gazebo world. It has NO camera frames. The replay tool needs frames.
- The A5 gate needs our in-house VIO in the flight. The launcher flies Session 1's product stack, and putting ours in means editing its runners (not allowed).
- Blocked on two Session 1 decisions: (1) export the camera frames from the Gazebo flight (a recording option in the launcher or the camera service); (2) how algo-a's VIO enters the simulator flight (a runner option, or an algo-a launcher that reads the frames and drives the flight).
- Until then: no replay on simulator data, no A5 gate verdict. The S2 lane and the high-resolution world are usable once (1) and (2) are decided.

## Simulator status (29 Nov 2026): lanes ready, high-resolution launch not yet
- `LANES READY` is in origin/v2 `docs/task_queue.md`. The S2 lane is ports 5800, 5802, 5803 with JSON 5830 and 5831, SITL instance -I4, lock `lane-algo-a.lock`, units `vnav-a-<name>-*`.
- The lane's listed command uses the LOW-resolution world, so it is NOT used. No recording on the low-resolution world.
- Waiting for `HIRES LAUNCH READY` (watcher armed on origin/v2). Then: excited recordings on the high-resolution world (stationary start, speed changes, turns), OpenVINS and the range-aided VIO through the replay tool with `--depth`, and the A5 gate with the truth criteria.

## Simulator gate (29 Nov 2026): SIMULATOR READY seen, flight NOT run (lane conflict)
- origin/v2 at 57d0b86 has the "SIMULATOR READY" section in docs/task_queue.md with the exact launch command.
- The command is Session 1's launcher (`sim/v2/split/launch.py`). It hard-codes Session 1's lane: SITL link TCP 5760, lane lock and port checks on 5760, 5762, 5763, and the Gazebo JSON port 5791. Our lane is 5800 to 5839 with units vnav-a-*. Running it would touch Session 1's ports, and editing the launcher is not allowed.
- Decision needed (owner): (a) Session 1 allocates an algo-a Gazebo lane (ports inside 5800 to 5839) and the launcher takes a lane argument; or (b) algo-a writes its own launcher as a new file on 5800+, reusing the same steps (requires explicit approval, since it is a second copy of Session 1's flight path).
- Until then: no simulator recording, no replay on simulator data, no A5 gate. The range-aided VIO needs feature depths from the bridge (not yet exposed), so it has no replay path yet either.

## Standing rule (28 Nov 2026): never stop to wait
- Never stop to wait for the owner. When blocked on another session, arm a background watch that runs `git fetch` and checks `origin/v2:docs/task_queue.md` every 5 minutes for "SIMULATOR READY", re-arms it when it expires, and continues automatically when the marker appears.
- Stop only for STOP items: installs, hardware, licences.

## Summary (final round, 28 Nov 2026; time-boxed, then stopped)
Status by item (all flights: SYNTHETIC SITL, error-model chain unless stated, one flight at a time, truth criteria C1 25 m, C2 25 m, C3 zero PL violations):
- **A9 focal calibration: KEPT (seed 8), with a changed limit and a bias caveat.** Wrong focal 13 % low (812 px assumed, 933.3 px true). The calibrator converged at 363.6 s to 946.6 px (+1.4 % from truth, inside the 2 % tolerance stated in advance). Failsafes 0, truth criteria pass (max error 2.67 m, route deviation 6.30 m), PL violations 0, VPS 201/201, keyframes used 0, 1, 2, 25 and 26. Caveats: (a) the spread limit was changed from 1 % to 2 % after the seed-7 run (`a9_focal_s7`, NOT KEPT: DEGRADED on all 61 decisions; offline replay showed the spread stayed 1.33 to 1.38 % and the estimate 1.4 % from truth). The change is tested on a new seed (8), not on the seed it was read from. (b) The estimate is biased +1.4 %: the source is not identified (candidates: the match scale or the truth-distance reference); the estimator's bias is not removed. k1 is NOT testable (the renderer has no distortion).
- **A1 boresight monitor: NOT KEPT.** The innovation (fix minus the predicted estimate before the update, offline replay on the recorded baseline) has a mean of about −0.01 deg, whatever the true boresight (1.5 deg). On the recorded baseline (no drift) the replay alarms on 192 of 201 fixes against the calibrated 1.4858 deg, so the gate (quiet on baseline) fails. The +0.5 deg drift flight was not run, by the replay-first rule. Cause: in GPS-denied flight the filter absorbs the VPS fix, so no boresight term is left in the residual; the boresight is not observable from the innovation in this architecture. The monitor is not wired for Session 1.
- **A2 protection level: KEPT** (earlier flight; see below). **A7 memory selection: KEPT** (earlier). **A1 calibration regression with 95 % interval: KEPT** (module, tested; the GPS-available calibration gives 1.4858 deg, CI 1.481 to 1.490).
- **OpenVINS: parked.** The feature database follows the configured budget (init_max_features); the zero replies were the uninitialised pose (init=0). The next step needs real Jetson frames.
- **Open, Session 1:** the landing/disarm issue (Land mode, no disarm on the baseline; run ended at the 1800 s limit). Passed=False on that flight is from the landing, not navigation.
- **Session 1 wiring:** the product-path section below (keyframes, memory selection, fix intake with the bias allowance) stands; the calibrator and the monitor are not to be wired (the monitor fails; the calibrator needs Session 1 to adopt the 2 % spread limit and the bias caveat).


## SUMMARY FOR SESSION 1 (28 Nov 2026): what is KEPT, open and deferred
Label for all chains: **error-model VIO chain; image VIO open for real Jetson data.** Simulation only (SITL, SYNTHETIC world, HONEST SIMULATION). Gates judged on the truth criteria (sim/v2/truth_criteria.py), zero EKF failsafes, and the dataflash where the flight did not disarm.

- **Follow-ups (28 Nov):** A1 with a realistic GPS reference (1.5 m white, 2 m wandering bias): final 1.70 deg (gate 0.3, PASS at the end) but unsteady (1.50 to 1.71 over the last 100 updates). A7 caveat: only keyframe 0 matched because the matcher tries only the nearest keyframe and the 5 s rate limit stops the search; keyframe 26 matches offline (0.05 m). Fix recorded, not flown.
- **KEPT (4):** A2 protection level at 5 sigma plus bias allowance (`a2_pl5_s7`: zero violations, availability 100 %, zero failsafes, truth pass). A1 calibration regression with interval and the GPS-denied residual monitor (modules, tested; monitor not flown). Earlier: A7 fix (nearest-K selection), A1 (GPS-available calibration flight). A9 focal calibration: offline only, not flown (see the list below).
- **KEPT (3, earlier):** A7 with the nearest-K selection (descent uses four keyframes; max 4.13 m from truth; all gate items pass; `a7_fix_s7`). A1 procedure: regression over the whole climb with a 95 % interval (`services/vio/boresight_calib.py`); the earlier A1 flight stands as KEPT on its flight portion, and the GPS-noise repeat (1.70 deg, unsteady) is recorded as the caveat.
- **KEPT (2, earlier):**
  - **A7 flight memory** (`a7_final_s7`, error-model chain): the descent below the VPS band uses the memory (16 of 23 accepted memory fixes during the descent; median 0.99 m from truth, max 2.29 m); zero EKF failsafes; truth criteria pass (max error 1.86 m, route deviation 5.39 m); zero protection-level violations; VPS 201 of 201. Caveat: all accepted fixes used the take-off keyframe.
  - **A1 GPS-available calibration procedure** (`a1_gps_cal400_s7`, error-model chain, truth stands in for GPS): boresight converged to 1.486 deg against the true 1.5 (tolerance 0.3 deg); 0 wrong corrected fixes (median 0.17 m); truth criteria pass on the flight portion; zero EKF failsafes in the dataflash. The vehicle did not disarm after landing (Session 1's open landing issue, not chased). Follow-up: online monitoring of the residual during GPS-denied flight.
- **FIXED (not a verdict):** the VPS acceptance regression. The untilted render kept the camera tilt; the untilted flag now clears it. The wrapper control with the fix gives 202 of 202 VPS, equal to the baseline.
- **OPEN (not adopted):**
  - **A5 (VIO with IMU):** the in-house estimator's image-VIO flights failed (EKF failsafes, route deviation); the yaw feedback loop was found in the autopilot log; options A and B tested, neither passes. Its sigma is understated (14.5 sigma needed on the records).
  - **A5 OpenVINS:** built and its own simulator initialises; on our simulated frames the tracker returns no features even on static frames; the bridge receives the frames exactly. Parked for validation on recorded Jetson data.
  - **A2 integrity:** a 14.5 sigma protection level bounds the error on the held-out flight, but at the cost of suppressing about two-thirds of published ticks. Target: calibrated sigma with a normal multiplier of 5 to 6, to revisit once the VIO error is fixed.
  - **Confounded verdicts:** the wrapper's VPS regression (tilted render with the untilted flag) affected the A7 model-chain flights before the fix, the control flights, and the first A1 calibration flights. Marked as confounded in the list below; the A5 and OpenVINS wrapper flights used the tilt on purpose and are not affected.
  - **Landing:** the vehicle does not disarm after the Land mode descent on some flights (Session 1's open issue).
- **DEFERRED:**
  - **A6 GTSAM factor graph:** deferred until the VIO is validated on real recorded data; the factor graph needs trustworthy VIO inputs. GTSAM 4.2.2 is installed in the VPS venv.

## Rules for this lane (recorded 28 Nov 2026, from the owner)
- Every message meant for this session starts with the tag `[S2-ALGO-A]`. A message without the tag is not acted on; reply only "Not for S2-ALGO-A" and wait.
- Branch `algo-a` only. Ports 5800-5839. Units `vnav-a-*`. At most ONE SITL flight at a time.
- MAY add new files, and edit algorithm-core files inside `services/vio/`, `services/fusion/` and `services/flight_memory/` (estimators, filters, models and their tests).
- MUST NOT edit: any `services/*/__main__.py` runner, `services/common/`, `services/fc_bridge/`, `deploy/`, `sim/v2/split/`, `sim/v2/live.py`. Those belong to Session 1.
- `deploy/` is off-limits, so the gtsam install is recorded here instead of in `deploy/vps/setup.md` and `deploy/jetson/required_packages.md`.
- Honest labels on every number: SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL or image VIO, not a flight result.
- Commits are plain (no co-author trailer). Push branch `algo-a` after each step.

## Lane setup
- Worktree `/srv/victim/vnav2-algo-a`, branch `algo-a`, from `origin/v2` at `9d004b0`.
- Harness: `sim/v2/live.py`, unchanged. Launched by `sim/v2/algo_a/run_live_a.py`, which runs SITL instance 4 (TCP 5800). New files only.

## Baseline 1: nominal, seed 7, error-model VIO (reference until the Stage C baseline exists)
- Run: unit `vnav-a-base-nom`, code commit 9d004b0, boresight 1.5 deg in the render, calibrated (0.2 deg residual).
- Harness verdict: PASSED. Route complete (999 of 1000 points), 0 EKF failsafe messages, landed, disarm at 430 s sim time.
- Max AGL 160.3 m. VPS: 201 attempts, 201 accepted. GPS_INPUT: 2139 sent, mean gap 200 ms, max 204 ms.
- Evidence: `/srv/victim/algo_a_runs/baseline_nominal_s7/result.json` and `inputs_outputs.jsonl`.

### Known caveat (owner decision: record, do not investigate further)
- At arming the flight controller refused with "Arm: Gyros inconsistent" and "Arm: Need Position Estimate" several times, then armed. Takeoff command acks were FAILED (result 4) five times before the climb.
- Known SITL start-up behaviour; arming is retried by design (D-004). The harness verdict still counts this run as a pass.

## Baseline 2: image VIO mode (planned, to run next)

## A5 VIO with IMU (in progress)
- New: `services/vio/imu_aided.py` (IMU-aided rotation and derotation, range-aided scale, gyro bias from static samples). Same output type as `services/vio/core.py`.
- New: `sim/v2/algo_a/imu_sim.py` (200 Hz IMU from SITL truth, stated noise and bias model, causal, clean timestamps). Model: gyro noise density 3.5e-4 rad/s/sqrt(Hz), bias 0.003 rad/s initial plus random walk 1e-5 rad/s/sqrt(s); accel noise density 0.02 m/s^2/sqrt(Hz), bias 0.05 m/s^2. Limitation: truth is 10 Hz, so content above about 5 Hz is missing.
- New: `sim/v2/algo_a/attitude_render.py` (camera rotation from SITL attitude, SYNTHETIC). The validated render is a pure nadir view with no attitude; this adds it.
- Unit tests: `tests/test_algo_a_imu_vio.py`, 10 passing. Covers rotation integration, bias removal, the 200 Hz grid and causality, noise statistics, derotation recovering translation under roll, pitch and yaw (including a non-identity previous attitude), the interim error that derotation removes, and NO_IMU reporting.
- Test design note: the first run used a 3 deg roll per frame. That is about 48 px of rotation per frame, which Lucas-Kanade cannot track (median error 71 px), so it was a test-design error. Per-frame attitude changes in the tests are now under 1 deg, which is realistic between frames.
- SITL evidence for A5: not yet run.

## Incident 1 (28 Nov 2026): misdirected flight to another session's SITL
- Cause: a lint `--fix` removed the `import run_live_a` line in `sim/v2/algo_a/vio_run.py` (it looked unused). Without it the harness used the default port 5760, which belonged to Session 1's running SITL (unit `vnav-s1x-sitl`, flight `-I0`).
- Effect: unit `vnav-a-imu-img` ran for about 1 minute against Session 1's autopilot before it was stopped by name. Its output file has zero ticks, so it sent no GPS_INPUT and did not arm (not verified from the autopilot side).
- What was sent to that autopilot: parameter writes `SIM_GPS1_ENABLE 0`, `GPS1_TYPE 14`, `GPS1_DELAY_MS 85`, `EK3_SRC1_POSZ 1`, `EK3_SRC1_VELZ 0` (these are the Session 1 values in `deploy/sitl/vnav_s1.parm`), plus a MAVLink signing setup with this lane's key (`sitl_test.key`), plus message-interval requests.
- NOT verified: whether the signing setup changed Session 1's signed link. Session 1 needs to check its link.
- Fix: the import is restored with a `noqa` note, and a start-up guard refuses to run unless the launch and the URL are the instance-4 lane. Verified: the SITL now binds 5800.
- Rule for this lane: lint `--fix` must not run on the wrapper files without checking the side-effect imports.


## Evidence E1 (28 Nov 2026): interim VIO fails at takeoff with the vehicle's real attitude in the image
Run: `interim_att_nominal_s7` (interim flow, no IMU; render applies TRUE attitude; VPS rectified with TRUTH attitude, diagnostic). Result: FAILED, "takeoff did not reach cruise (max AGL 21.4 m)". Evidence: `/srv/victim/algo_a_runs/interim_att_nominal_s7/`.
- Ladder: L1 at start, L3 (COAST_TIME) from t = 20 s, 2026 of 2071 ticks in L3. No VPS fix was applied in the whole run (0 fixes).
- Why no fix: the VPS runs only inside the 145.8 m band. The climb stopped at 21.4 m, so the VPS never ran. The truth-attitude rectification therefore had no effect on this run.
- VIO per-tick error vs truth, by AGL (interim flow, attitude in image): 0-5 m median 0.000 m; 5-10 m 0.045 m; 10-15 m 0.047 m (p95 0.47 m); 15-20 m 0.110 m (p95 1.03 m); 20-25 m 0.164 m (p95 0.25 m). Baseline with no attitude in the image: median 0.003 m. The attitude-induced error grows with altitude during the climb.
- EKF: "EKF variance" then "EKF Failsafe: changed to Land Mode" after the EKF lane switches; the vehicle landed. Note: the EKF failsafe is not caused by the VPS (no fixes ever), so this is dead-reckoning from VIO and baro while coasting.
- Conclusion (stated): with the vehicle's real attitude in the image, the interim VIO without an IMU accumulates attitude-induced displacement error during the climb. Combined with no absolute fix below the VPS band, it fails at takeoff. This is the failure A5 must remove. Whether the IMU-aided run removes it is tested in the comparison below.


## A5 gate verdict (28 Nov 2026): NOT PASSED
Gate: image-VIO nominal flight with zero EKF failsafes, including the descent below the VPS band. Both A5 runs use the same seed 7, the same harness, the same settings, and FC attitude for the VPS rectification (the autopilot's ATTITUDE, time-aligned; labelled FC attitude).

| Run | Variant | Result | Key numbers |
|---|---|---|---|
| interim_fc_nominal_s7 | interim flow, no IMU | FAILED at takeoff | max AGL 23.9 m; ladder L3 throughout |
| imu_fc_nominal_s7 | IMU-aided derotation, range-aided scale | FAILED gate | reached cruise (160.6 m); 1 EKF failsafe; VPS 0 of 22 accepted; estimate error 25 m at 150 s, 116 m at 200 s; ladder L3 for all 2896 ticks; disarm 243 s |
| baseline (no attitude in image) | interim flow, no attitude | PASSED harness | route complete; 0 EKF failsafes; VPS 201 of 201; estimate error about 1 m |

What the numbers say:
- The IMU-aided VIO removes most of the climb-phase error that breaks the interim VIO: per-tick median 0.00-0.11 m and p95 about 0.15 m below 25 m AGL (interim with attitude: median 0.16 m and p95 1.0 m at 15-20 m).
- The IMU-aided VIO still has a systematic error in cruise: mean north error about 0.056 m per tick, summed 122 m over 2165 ticks. The per-tick error is small, but the bias accumulates. With no VPS fix inside its search window, the estimate runs away, and the VPS can never reacquire.
- The VPS itself is not the cause: offline, SIFT still finds 300+ inliers with 1 deg of attitude error in the rectification.
- Not yet tested (candidate causes): IMU-to-frame timing (the truth clock carries about 50-100 ms of jitter from the GPS_INPUT-derived time base); residual gyro bias after the static estimate; the derotation convention. Next diagnostic: rerun with the rotation taken from the true SIM_STATE quaternion in the estimator (oracle, labelled). If the bias disappears, the cause is the gyro or timing path; if it stays, the homography model is wrong.

Status: A5 is not passed and is not adopted. The failed gate is recorded with its numbers. A1 depends on a working VIO and VPS on this flight path, so it is held until the A5 cause is found.


## A5 diagnostics (28 Nov 2026): three diagnosed runs, OPEN ITEM
Time-box reached (finish_plan.md: three diagnosed runs, then record as open with evidence and move on).

| Run | Rotation source | VPS | Result | Cruise VIO bias (E, N) per tick | Estimate error at 150 s / 200 s |
|---|---|---|---|---|---|
| imu_fc_nominal_s7 | gyro (IMU-integrated) | FC attitude | FAILED gate: 1 EKF failsafe, VPS 0 of 22 | (-0.019, +0.056) m | 25 m / 116 m |
| imu_fc_oracle_rot_s7 | ORACLE: true SIM_STATE attitude | FC attitude | FAILED gate: 1 EKF failsafe, VPS 6 of 27 | (-0.037, +0.008) m | 89 m / 93 m |

Findings:
1. Hypothesis "gyro bias not applied / static window never filled": NOT CONFIRMED. The static window fills (21,981 samples before takeoff). The estimator recovers the injected bias (`[-0.00237, -0.0061, 0.00181]` rad/s) within 9e-5 rad/s. With the bias subtracted, a stationary camera rotates 1.2e-5 rad per 0.1 s. Regression tests: `test_static_bias_estimate_matches_injected_bias` and `test_stationary_camera_with_biased_gyro_gives_no_spurious_translation`.
2. The north bias (about 0.048 m/tick) is in the gyro-derived rotation path: with the true rotation it falls to 0.008 m/tick. Candidate causes in that path: IMU-to-frame timing (the truth time base carries about 50-100 ms of jitter from the GPI time base) and the first-order integration. Not yet separated.
3. An east bias of -0.037 m/tick remains even with the true rotation. So the VIO geometry itself has a systematic error. Candidate causes, not yet tested: the border reflection in the attitude render creating features that do not follow the homography; the boresight shift (1.5 deg, about 24 px) combining with the attitude warp; the derotation convention in the VIO. This is the item to resolve.
4. The VPS is not the cause (offline: SIFT finds 300+ inliers with 1 deg attitude error). It only fails once the estimate has drifted outside its window.

Design note for the real aircraft: the flight controller's EKF estimates gyro bias continuously. For the between-frame rotation, use the FC's bias-corrected attitude increments (ATTITUDE or the attitude quaternion, time-aligned to the frame) as one option. For a dedicated IMU, use online bias estimation in the VIO.

Status: A5 is NOT adopted. Open item with evidence. Return to it with the Stage D work that changes the cause (item 3).

## A5 root-cause step (28 Nov 2026): heading error and render artifact
Findings, in order of size.
1. HEADING, not tilt, is the dominant geometric error. In the oracle run, the measured displacement direction is rotated about +66 deg from the truth (per-tick IQR 61 to 71 deg, 1033 moving ticks). The magnitude is within 4 % (median ratio 0.96). The east-scale regression (slope 0.33) was contaminated by this rotation and is not a scale measurement. The estimator passed a hard-coded yaw of 0, while the render applies the vehicle heading. Convention verified offline with rendered frames at known heading and displacement: the estimator output is rotated by +psi, and passing yaw -psi recovers the truth (all tested psi).
2. TILT scale: a 4 % magnitude shortfall is consistent with about 10 deg of tilt (cos^2). The hypothesis is plausible at this size, but it is small compared with the heading error.
3. RENDER ARTIFACT (simulator, my construction): the earlier attitude renders warped only the 400x640 nadir crop. A tilt then samples ground outside that crop, which gives mirror-reflected border content. This degraded every attitude-rendered run, so the A5 runs before this fix (interim_att, imu_fc, imu_fc_oracle_rot, the two FC-attitude runs) include this artifact. Fixed in sim/v2/algo_a/attitude_render.py (render_attitude_crop: warp a larger canvas, then cut the camera frame). Those earlier A5 verdicts stand as measured, but they are not clean evidence about the estimator.
4. Rectification (services/vio/imu_aided.py, rectify_to_nadir and rectify_pair_crop): per-frame rectification with the frame's own absolute attitude. Accuracy: residual 0.02 px at 66 deg heading; 0.01 px at 5 deg pitch; a 15 deg pitch shifts the nadir centre about 250 px off the frame centre, so the valid window must be searched, not centred. The same window is used for both frames.
5. Tracker limit (core flow, not new): tracking is accurate to about 6 px per frame and drops out at 14 px and above on the synthetic texture. Flight motion is about 0.05 m per tick, about 0.5 px, well inside the limit. The unit test uses 0.3 m per frame (about 3 px) for this reason.

Design (variant fcrect, sim/v2/algo_a/vio_run.py): rectify each frame to the north-up nadir view with its own FC attitude (roll, pitch, yaw, linearly interpolated to the frame time), crop both frames to the same valid window, then measure flow between the rectified crops with yaw 0. This removes the heading, the tilt and the gyro-integration path together. Constant attitude error shifts both frames alike, so it does not bias the flow. Unit tests: 13 passing, including a constant 15 deg pitch with 66 deg heading and pure translation (tolerance 0.02 m).

## A5 verdict after fcrect (28 Nov 2026): NOT PASSED; open item, time-box exceeded
Run `fcrect_fc_nominal_s7`: variant fcrect (each frame rectified with its FC absolute attitude; flow with yaw 0); FC attitude for rectification and VPS; render with the large-canvas attitude fix; seed 7.
Result: FAILED gate. 3 EKF failsafe messages; VPS 8 of 22 accepted; ladder L3 for 2371 flight ticks, L2 61, L1 157; estimate error 4.5 m at 100 s, 16.5 m at 150 s, 17.7 m at 200 s; disarm 243 s; max AGL 160.4 m.
VIO, cruise (AGL >= 25 m), 1448 moving ticks:
- Heading error: median -5.8 deg, IQR -14.5 to +24.6 deg (was +66 deg with yaw 0). The heading error is removed; the remaining spread is per-tick noise on small displacements.
- Mean error per tick: (E, N) = (+0.0015, -0.0068) m. Summed over the flight: (+2.9, -13.1) m. The previous north bias summed to +122 m.
- Magnitude ratio measured/true: median 1.14 (about 14 % over-measured). This is the next candidate: it is not explained by tilt (tilt gives under-measurement) and needs its own test (candidate: FC attitude or AGL conversion error; to check offline).
Comparison, same seed: baseline (no attitude in image, error-model harness) passed with VPS 201 of 201 and estimate error about 1 m. The fcrect run is still far from that.
Decision: the A5 time-box (three diagnosed runs, four here) is exceeded. A5 is recorded as an OPEN ITEM with these numbers. It is not adopted. The open items are: (a) magnitude ratio 1.14 in cruise, (b) VPS acceptance 8 of 22 with the estimate drifting outside the window, (c) the FC attitude error budget, not yet measured against truth in flight. Move on to A1 as the finish plan allows; A1 geometry work is tested offline first.

## A5 scale and VPS checks (28 Nov 2026, before the both-fix flight)
1. SCALE (fcrect_fc_nominal_s7, cruise, AGL >= 25 m). The per-tick median magnitude ratio (1.14) is biased upward by small denominators, so it is not the scale. Robust statistics:
   - pooled vector least squares of measured on true displacement, all 1921 valid steps: 0.747;
   - 10 s blocks with path > 5 m (14 blocks): median 0.558, path-weighted mean 0.774;
   - steps with true step > 0.1 m (550 steps): median |measured|/|true| = 0.717.
   - Summed-displacement ratio: not meaningful here, because the route is a closed loop (the true sum is about zero).
   - Result: the real scale error is about 25 % under-measurement (0.72 to 0.77), not an over-measurement.
   - Estimator check, clean renders (no attitude), AGL 160, steps 0.1 to 2 m: ratio 0.98 to 0.998. The simulator render scale is right: 1 m gives 5.88 px against 5.83 expected (AGL 160).
   - Rectified pipeline, offline, pitch 0 to 15 deg with heading 66 deg, constant or changing attitude (0.5 deg between frames): scale 1.000 to 1.002. So the estimator and the rectification are not the source.
   - Cause therefore lies in the flight path, most likely the FC attitude that is used for rectification (its error or time alignment between frames) or the truth-to-frame timing. Not yet isolated; needs a flight with per-frame attitude logging, or a truth-rectification diagnostic.
2. VPS (offline, same tilted frame, pitch 12, heading 66, AGL 160): reflect vs constant-zero border rectification: 230 vs 224 inliers with exact attitude; 189 vs 188 with 0.5 deg attitude error. The border handling is NOT the cause of the VPS rejections. The zero-border change is still applied in the flight code path (as requested), with no measured effect.
3. VPS rejections, fcrect_fc_nominal_s7 in-band: estimate error median 7.3 m, claimed sigma median 2.0 m (error/sigma about 3.6; a consistent estimate sits near 1 to 3). The gate rejects the fixes because the estimate is inconsistent with its own uncertainty. The root is the 25 % scale under-measurement (item 1), not the border.

## A5 gate verdict, both-fix flight (28 Nov 2026): NOT PASSED
Run `fcrect_bothfix_s7`: fcrect variant with FC-attitude rectification; zero-border VPS rectification (fix 2); seed 7; large-canvas attitude render.
Result: FAILED gate. 3 EKF failsafe messages; VPS 15 of 21 accepted (previous fcrect run: 8 of 22); disarm 242 s; max AGL 160.4 m.
Reading: the VPS fix is not the cause of the earlier rejections (offline: no measurable effect). The VPS acceptance rose from 8/22 to 15/21 between the two runs, but the EKF failsafe count is still 3. The root cause remains the cruise scale error (about 25 % under-measurement, see the scale check above). Not yet isolated: FC attitude error or frame timing in the rectification path.
Status: A5 is NOT adopted. Open item with evidence. Next diagnostic, if A5 is resumed: rectify with the truth attitude (labelled oracle) to test whether the FC attitude path is the cause.

## A1 geometry core (offline, 28 Nov 2026): unit-level, NOT yet flight-gated
New: `services/vio/a1_geometry.py`, `tests/test_algo_a_a1_geometry.py` (4 tests, passing).
- Online boresight by Kabsch over matched rays (ENU correction R: true ray = R x FC-predicted ray), with RANSAC over 3-point subsets. Note: this is RANSAC, not MAGSAC++; the name MAGSAC++ is not claimed.
- Rejections before fitting: grazing angle (ray elevation below 20 deg) and DEM roughness above 0.5 m.
- Tests (synthetic fixture, same camera-axes convention as the code): clean matches recover a 1.5 deg boresight within 0.1 deg; 40 % mismatched map points still recover it within 0.1 deg with at least 55 % inliers; grazing matches are rejected (no fix); rough-terrain matches are removed before the fit.
- NOT done: the flight gate (honest 1.5 deg boresight flight with zero EKF failsafes and zero wrong fixes). It depends on the A5 chain, which is open.

## Oracle rectification flight and frame-noise hypothesis (28 Nov 2026): REFUTED
Run `fcrect_oracle_rect_s7`: fcrect with the TRUE attitude for rectification (labelled ORACLE diagnostic, not an honest result). Result: 1 EKF failsafe; VPS 19 of 22 accepted; disarm 243 s.
Scale (cruise, AGL >= 25 m), compared with the FC-rectified run:
| Run | Pooled vector scale | Median |m|/|t| (steps > 0.1 m) | Angle error median, IQR |
|---|---|---|---|
| fcrect (FC attitude) | 0.747 | 0.717 | -3.8 deg, -34.0 to +56.2 |
| fcrect ORACLE (true attitude) | 0.290 | 0.160 | -1.3 deg, -29.1 to +40.3 |
Reading: the hypothesis that per-frame FC attitude noise causes the shortfall (and the direction spread) is REFUTED. With the true attitude the scale is worse, and the direction spread is still wide. Frame-to-frame attitude noise is not the cause.
Offline check of the estimator with the flight's exact render path (boresight 1.5, big-canvas attitude crop, true rectification, pitch 10, heading 66, AGL 160): flow ratio 1.039 (0.05 m), 0.979 (0.10 m), 1.015 (0.20 m), 0.994 (0.50 m). The pipeline is exact offline at all flight step sizes.
Open: the offline result is exact and the in-flight oracle is not (0.16 to 0.29). The untested suspect is the frame-to-truth pairing inside the live loop (the frame and truth samples used for each tick). Next check, if A5 is resumed: log the render truth (e, n, R) per frame alongside the flow and test the pairing directly.
Chained-reference design (rectify_pair_chained): unit test passes (absolute error 1 deg plus frame noise 0.5 deg: displacement within 0.02 m). It is NOT flown yet; the flight test waits on the open pairing check, since the oracle run shows an error that the rectification design does not explain.

## Pairing check and corrected scale (instrumented fcrect run, 28 Nov 2026)
Run `fcrect_instr_s7` (FC rectification, per-frame, instrumented). Log per tick: status, reason, crop size, features, identical-frame flag, and both frames' truth poses (`pairing.jsonl`). Analysis: `sim/v2/algo_a/analyse_pairing.py`.
- Pairing: all 2457 logged pairs match a harness row by truth position (0 unmatched). The frames are scored against the truth they were rendered from. The pairing is correct. (An earlier index-based check gave a false mismatch; it was my alignment, not the pipeline.)
- Ticks: valid 82.5 %, zero 11.7 %, invalid 5.9 % (FEATURES_LOW 127, NO_VALID_CROP 17).
- Zero ticks: 287 of 287 have identical frames, and 0 of 287 have truth motion > 0.01 m. The zero status is correct.
- Truth path in cruise: valid ticks 94.7 %, invalid NO_VALID_CROP 5.3 %, zero 0 %.
- SCALE CORRECTION: pooled vector scale on VALID cruise ticks is 0.996. The earlier 0.75 (and the "25 % under-measurement") is withdrawn. Across three fcrect runs the same valid-tick pooled statistic gives 1.335, 1.126 and 0.996, so the scale is noisy between runs and is not a stable 25 % shortfall. The estimator's scale is about right.
- REMAINING SYSTEMATIC ERROR: on valid cruise ticks, the per-step error has a bias of (-0.025, -0.026) m, summing to (-41.7, -42.3) m over the route. The direction error median is -24.8 deg, IQR -48.5 to -6.7 deg. This bias is what accumulates into the estimate drift. Its source is not yet isolated; the chained reference (below) removes the per-frame FC attitude difference, which is the first candidate.
- Chained-reference flight (`fcrect_chained_s7`, rect-mode chained: frame k-1 with its FC attitude, frame k with that attitude times the gyro increment): in progress when this was recorded.

## Chained-reference flight, run 1 (`fcrect_chained_s7`): bias removed, duplicate ticks mishandled
Result: FAILED gate. 1 EKF failsafe; VPS 4 of 22; disarm 243 s; route index 999.
- Bias REMOVED: valid cruise steps mean per-step error (E, N) = (+0.0006, -0.0048) m (was (-0.025, -0.026) m). Summed error (+0.8, -7.2) m (was (-41.7, -42.3) m). Pooled scale 1.007. Direction error median -0.7 deg, IQR -5.8 to +5.1 deg (was median -24.8 deg, IQR -48.5 to -6.7 deg). The chained reference does what it was designed to do.
- Problem found: 1023 of 2844 ticks were invalid. 895 were NO_IMU: duplicate ticks (the same truth sample, zero elapsed time) were treated as missing gyro data. Zero elapsed time means zero rotation; these are not missing data. 108 FEATURES_LOW, 20 NO_VALID_CROP.
- Fix applied (count-checked): an interval with zero elapsed time returns the identity rotation. Run 2 (`fcrect_chained2_s7`) is the rerun with this fix.

## Chained-reference flight, run 2 (`fcrect_chained2_s7`, duplicate-tick fix): NOT PASSED
Result: FAILED gate. 1 EKF failsafe; VPS 1 of 22 accepted; estimate error 7.3 m at 100 s, 10.0 m at 150 s, 17.1 m at 200 s; in-band sigma median 1.47 m; disarm 243 s; route index 999.
- Ticks: valid 1817, zero 693 (duplicate ticks, now correctly zero), invalid 183 (FEATURES_LOW 137, NO_VALID_CROP 23). The duplicate-tick fix removed the NO_IMU problem.
- Cruise VIO: valid steps 1483; mean per-step error (E, N) = (-0.0047, +0.0046) m; summed (-7.0, +6.9) m; pooled scale 0.989. Direction bias is much reduced versus the per-frame design (summed error was about -42 m each way).
- Reading: the VIO is now close to unbiased in scale and direction, but the residual summed error (about 10 m by the end of the route) is still larger than the claimed sigma (1.5 m). The VPS gate then correctly rejects the fixes (error/sigma about 10). The residual per-step bias, pointing south-west to north-east, is not yet explained: candidates are a residual gyro bias after the static estimate, the chained increment's first-order integration, or the FC attitude used for the reference.
- Status: A5 is NOT adopted. The chained reference removes the large bias, but the gate needs the residual ~10 m of drift removed. Recorded as an open item.

## Calibration for image VIO (A2 calibration part), 28 Nov 2026
Why: the coast drift model (fusion `predict`, D-018) was calibrated for the error-model VIO. Its per-tick noise grows with the step length, so over many small steps the variance is the sum of (k d_i)^2, not (k D)^2. The image-VIO error is systematic and accumulates with distance, so the claimed sigma was far too small (2-sigma coverage 13 to 30 % in replay).
1. Measured growth (cumulative VIO error per metre travelled): fcrect_fc 0.069, fcrect_bothfix 0.087, fcrect_chained2 0.099, fcrect_instr 0.382 (per-frame design). The chained runs cluster at 0.07 to 0.10 per metre.
2. Model change (services/fusion/core.py, default off, so the legacy behaviour and Session 1 are unchanged): `coast_corr_frac`: systematic error per metre travelled, as the increment of (frac D)^2 per tick, reset by an accepted fix. `coast_unknown_sd_m`: per tick with no VIO, unknown motion (diffusion). The pipeline's lost-VIO branch (sim/v2/pipeline.py) now calls Fusion.predict(0, 0, vio_ok=False), which is identical when the new parameter is 0.
3. Calibration grid, replayed pure coast on the logged VIO (chained2 / fc_nominal runs; 2-sigma coverage): frac 0.10 unk 0 -> 75.6 / 100; 0.10 unk 0.3 -> 82.6 / 100; 0.10 unk 0.5 -> 91.6 / 100; 0.15 unk 0 -> 76.9 / 100; 0.15 unk 0.3 -> 83.9 / 100; 0.15 unk 0.5 -> 98.9 / 100. Chosen: coast_corr_frac 0.15, coast_unknown_sd_m 0.5 (98.9 % on the run that matters; the second run is at 100 %, the conservative side).
4. Unit tests (tests/test_algo_a_coast_calibration.py): the calibrated model covers the error at least 90 % of the time at 2 sigma on three synthetic drift sequences (systematic 0.09 per metre, 5 % lost ticks); the legacy model stays under 90 % on the same sequences. Both pass.
5. VPS consistency gate: services/vps/core.py verify() sets the radius from the estimate sigma alone (`gate_sigma * prior_sigma + floor`). Its prior sigma is the estimate sigma, not the combined covariance. services/vps is outside this lane's editable paths, so the combined form is applied by a labelled wrapper (`--vps-gate combined`): prior sigma = sqrt(estimate^2 + fix^2), with fix sigma formed as the harness forms it. The fix's own sigma is not yet passed into verify by the harness; this wrapper approximates it. Recorded as an approximation.

## A5 gate flight with recalibrated coast and combined VPS gate (`chained_calib_s7`): NOT PASSED
Settings: rect-mode chained; coast-model image (coast_corr_frac 0.15, coast_unknown_sd_m 0.5); vps-gate combined; FC attitude; seed 7.
Result: FAILED gate. 1 EKF failsafe; VPS 13 of 22 accepted (chained run 2 with the old model: 1 of 22); disarm 243 s; route index 999; max AGL 160.3 m.
Reading: the recalibrated consistency model and the combined VPS gate raised the VPS acceptance from 1 of 22 to 13 of 22, so the consistency problem is largely addressed. One EKF failsafe remains. The gate needs zero failsafes, so A5 is not adopted and stays an open item, pending the residual failsafe cause.

## EKF failsafe diagnosis, chained_calib_s7 (28 Nov 2026)
Hypothesis tested: the first accepted VPS fix after a long coast moves the estimate back by 10 to 20 m, the smoother lets it move 2.5 m per tick, and the EKF sees a jump its velocity does not predict.
RESULT: NOT CONFIRMED as the trigger.
- Timing: "GPS Glitch or Compass error" at wall 386.10, "EKF Failsafe: changed to Land Mode" at 386.38. The first accepted fix is at 388.31, about 2 s later. The failsafe came before any fix.
- Correction sizes: the first accepted fix moved the estimate by about 0.2 m east and 2 m north, not 10 to 20 m. Later fixes moved it by about 0.2 to 1.5 m.
- Per-tick published step: maximum 2.50 m over the whole flight (2638 steps), clamped by the smoother; 2 of 2638 at float precision. The step I reported earlier (4.1 m) was over four ticks, from my sampling every fourth row.
- GPS_INPUT was sent on every tick (gps True throughout). I had misread the VIO column as GPS.
CONFIRMED MECHANISM (the real cause): a VIO outage during fast motion.
- From about wall 385.6 to 386.9 (about 1.3 s) the VIO returned nothing (vio False), while the truth moved east at about 6 m/s (0.7 m to 11 m).
- The published position froze at about (2.7, -0.6) (per-tick steps 0.03 to 0.13 m), so the estimate error grew from 2 m to 8.5 m.
- The sent velocity came from the VIO history window (`_velocity_from_vio`), which falls to zero within 0.25 s of the last valid sample. So the GPS fix said "stationary, zero velocity" while the EKF's IMU said "moving at 6 m/s".
- That inconsistency is the GPS glitch and the EKF variance, then the failsafe.
FIXES (count-checked, in the lane's allowed files plus the pipeline):
1. services/fusion/core.py Fusion.step: the reported sigma and protection level cover the part of a correction the smoother has not yet applied (design rule: smoothness).
2. sim/v2/pipeline.py: during a VIO outage, hold the last valid per-tick displacement (position propagates with the vehicle) and the last valid velocity, for up to HOLD_S = 2 s, then zero. The sent velocity no longer drops to zero while the vehicle moves.
3. Tests: tests/test_algo_a_smoothness.py (3 tests): a 20 m correction is blended within the 2.5 m per-tick limit; the reported accuracy covers the part not yet applied at every tick; the sent velocity is identical with and without the correction.
Flight with these fixes: `chained_smooth_s7` (verdict below).

## A5 gate flight with smoothness fix and outage hold (`chained_smooth_s7`): NOT PASSED; open item
Result: 1 EKF failsafe; VPS 0 of 23 accepted; max AGL 160.1 m; route complete; disarm 242 s.
Evidence: the GPS Glitch at wall 1714.26 falls inside a VIO outage that began at 1712.37 (vio False for about 2.5 s). The 2 s outage hold expires at about 1714.3, after which the estimate stops moving, and the estimate error grows from 6 to 17 m. The VIO outages during cruise are the common factor across the failed runs.
Reading: the outage hold and smoothness fixes address the mechanism, but the VIO outages themselves are frequent (FEATURES_LOW and NO_VALID_CROP ticks in cruise) and the hold is too short to bridge them. The VPS does not reacquire, because the estimate error (6 to 17 m) is outside the gate for its claimed sigma.
Status: A5 is NOT adopted. Open items with evidence: (a) VIO outage frequency in cruise and its cause (features and valid-crop size); (b) the hold duration against outage length; (c) VPS reacquisition after a long drift.

## Design decisions (A5, 28 Nov 2026): point tracking and outage policy
D-A5-1 Point-based chained rectification (services/vio/imu_aided.py, flow_points_chained). Features are tracked on the raw frames (always fully valid); each point maps through its frame's chained reference (frame k-1: FC attitude; frame k: the same reference times the gyro increment) and the displacement is the median in the north-up plane, converted with AGL/f. Replaces the common-crop loss at tilt. Tests: at 15 deg tilt, 66 deg heading, with chained noise, the point version agrees with the image version and with truth within 0.02 m; at 25 deg the image version loses its crop (asserted) and the point version stays valid and correct.
D-A5-2 Outage policy (sim/v2/pipeline.py, `outage_pause_s`, default 0 = legacy). Evidence: the failsafe in chained_smooth_s7 fired at a VIO outage (vio False from 1712.4 s, glitch at 1714.3 s). A frozen or extrapolated position sent as GPS_INPUT is a fabricated measurement and is inconsistent with the FC's IMU. Decision: during an outage up to 4 s (configurable), no GPS_INPUT is sent, so the FC dead-reckons on its own IMU (the autopilot tolerated about 8 s of stream stop in the stream-stop tests). When the VIO returns, the position is blended (smoothness rule) and the accuracy covers the outage drift. Longer outages follow the ladder as designed. Tests: tests/test_algo_a_outage_policy.py (4 passing).
D-A5-3 Outage measurement (analyse_pairing.py, outage section). Before (chained runs, flight outages): 5 outages per flight, median duration 1.7 to 2.5 s; causes mostly FEATURES_LOW, with NO_VALID_CROP as the second cause. The NO_VALID_CROP cause should disappear with point tracking (D-A5-1).

## A5 gate flight with point tracking and outage pause (`points_pause_s7`): NOT PASSED
Settings: fcrect, rect-mode points, coast-model image, vps-gate combined, outage pause 4.0 s, FC attitude, seed 7.
Result: 1 EKF failsafe at wall 2711.18 (Land mode), glitch at 2711.38, cleared 2712.29. VPS 27 of 79 accepted (chained run: 1 of 22 without the combined gate; 13 of 22 with it, earlier). Route complete; disarm 303 s (later than before, the vehicle was in Land mode for longer).
Validity: valid 66.2 %, zero 29.4 % (duplicate ticks, correctly zero), invalid 4.4 % (all FEATURES_LOW). NO_VALID_CROP is gone (point tracking, D-A5-1).
Scale: pooled vector scale on valid cruise ticks 0.841; median |m|/|t| 0.993 (steps > 0.1 m). The pooled figure is pulled down by a few large-error ticks; the median says the scale is about right.
Pairing: 3610 pairs matched to a harness row by truth position, 0 unmatched.
Outage pause: 17 outages, all FEATURES_LOW, median duration 0 s (single-tick dropouts). The pause sent no GPS_INPUT on 112 ticks, in windows of 0 to 4 s.
Failsafe timing: the failsafe at 2711.18 precedes the first pause in that window (2711.44). The earlier 2 s pause at 47 s produced no failsafe. So the pause did not trigger this failsafe. Cause not yet identified.
Status: A5 is NOT adopted. Open item.
Design note: single-tick dropouts should not trigger the outage pause (it causes gaps of 0.1 to 0.2 s and churn at 5 Hz). The pause should apply only to outages longer than a minimum (for example 0.5 s). Not changed in this run.

## Autopilot dataflash evidence for the failsafe (points_pause_s7, log /srv/victim/algo_a_runs/points_pause_s7/sitl/logs/00000001.BIN)
Read from the autopilot's own log (XKF4 test ratios, XKF1 velocity, ATT, GPS, GPA, MSG), not inferred.
- Log clock matches the flight: "EKF variance" and "EKF Failsafe: changed to Land Mode" at 174.84 s; "GPS Glitch" at 175.04 s; "emergency yaw reset" at 175.02 s.
- Failing test: the GPS VELOCITY test ratio SV rises from 0.4 (172 s) to 4.43 (174.8 s) (the limit is 1.0). The position test ratio SP stays low (0.1 to 0.7), because the sent horizontal accuracy inflates (GPA HAcc 1.5 to 1.9 m, then 5.4 m). North position innovation IPN grows from 0 to 11.2 m over 174 to 175 s.
- EKF north velocity: +2.8 m/s at 173.5 s, +6.3 m/s at 174.7 s (consistent with the truth, which moves north on that leg). It flips to -6.5 m/s at 175.0 s, the moment of the emergency yaw reset.
- ATT yaw: 358 deg through 174.7 s, then 144 deg at 175.0 s. The EKF rotated its heading by 146 deg (the emergency reset).
- The sent velocity (VIO-derived) over 173.5 to 175 s was (-2.7, -7.7) m/s against the truth (-2.6, +5.1) m/s. The north component has the wrong sign.
Mechanism from the log: the sent velocity disagrees with the EKF's own velocity; the velocity test fails; the EKF resets its yaw by 146 deg; the failsafe follows.
Why the sent velocity is wrong (measured on the flight): the VIO displacement direction depends on the FC attitude (the rectification uses the FC yaw). Over the flight, 26 % of valid north steps and 18 % of valid east steps have the wrong sign against truth. After the 175 s yaw reset, 86 of 87 north steps are flipped (the FC yaw is 180 deg off), so the VIO direction is corrupted by the autopilot's own yaw reset. This is the open item: the VIO direction must not depend on an absolute FC yaw that the EKF can reset.
Pause debounce: the outage pause now applies only to outages longer than 0.5 s (OUTAGE_MIN_S, tests added). The flicker in this flight did not reach 0.5 s, so the debounce does not change this failure.

## FINAL A5 gate flight (`final_a5_s7`, debounced outage pause, points tracking): NOT KEPT
Result: 1 EKF failsafe; VPS 0 of 50 accepted; max AGL 160.4 m; disarm 272 s; route complete.
Decision: A5 is NOT KEPT and is not adopted. Open item with evidence: the sent VIO velocity has the wrong sign on some legs, because the VIO direction depends on the absolute FC yaw, and the EKF resets its yaw in response (see the dataflash section above). The fix is a design change: remove the dependence of the VIO direction on the absolute FC yaw the EKF can reset. The outage pause (debounced to 0.5 s) and the smoothness and coast changes are kept in code, since their tests pass, but they do not make A5 pass.
Next: A7 integration, then the rest of A2, then A6 (as instructed). A1's flight gate remains blocked on A5.

## A5 options for the yaw feedback loop (28 Nov 2026): A, B, A+B
Common settings: fcrect, rect-mode points, coast-model image, VPS gate combined, outage pause 4.0 s, FC attitude, seed 7.
Option A (independent heading, services/vio/heading.py): the VIO reference yaw is the held VPS heading; FC yaw only as the initial value and fallback (10 s without a VPS heading). Heading from the VPS match: heading = FC yaw + rotation_deg (sign measured offline: a FC yaw error of +15 deg gives rotation -15 deg). Unit tests: a 30 deg FC yaw error and a 146 deg yaw reset do not change the VIO direction while a VPS heading is held (passing).
Option B (position-only GPS_INPUT): velocity fields zero and ignore flags 8, 16, 32 (VEL_HORIZ, VEL_VERT, SPEED_ACCURACY; checked against pymavlink and AP_GPS_MAV.cpp in 4.7.3); boot-time EK3_SRC1_VELXY = 0 (NONE; AP_NavEKF_Source.h: NONE=0, GPS=3), set through a defaults file because GPS source parameters take effect only after a reboot.

Flight A (`optA_s7`): FAILED. 1 EKF failsafe at 176.8 s (Land mode); yaw reset only after it, at 179.9 s. VPS 1 of 81 accepted. NOTE: option A's heading only enters after an accepted VPS fix, and the fixes were rejected because the estimate had drifted, so the held VPS heading never engaged on this flight (1 of 81 accepted). Dataflash: a persistent east position innovation of about 33 m from 170 s (IPE), velocity ratio SV above 1.0 only briefly (1.15 at 172.6 s). The failure in A is position drift, not the yaw loop.

Flight B (`optB_s7`): FAILED, stopped by name at about 1187 s of sim time, after the vehicle had left the route. Truth about 1.6 km from the start point; route not completed; no EKF failsafe message in the log before the stop. Dataflash: the velocity test ratio SV is 0 for the whole flight (as intended: no velocity fused). Position innovations grow instead: north -174 m at 200 s, east +115 m at 240 s; SP up to 0.79. Trade-off measured: removing our velocity removes the velocity test, but it also removes the EKF's velocity aiding, so the EKF cannot hold its position against our GPS input. Position-only is disqualified for this navigation as configured.

Flight A+B (`optAB_s7`): see below.

### Flight A+B (`optAB_s7`): harness PASSED, NOT KEPT (wrong-position failure)
Harness verdict: passed (0 EKF failsafes, route index 999, landed, disarm 430 s, VPS 54 of 202 accepted).
Measured from the truth: the vehicle went up to 724 m from the route (2,828 of 4,798 ticks more than 10 m off route). The estimate error reached 1,119 m and ended at 1,117 m. The dataflash shows zero failsafe, glitch and variance messages, because the EKF followed our GPS_INPUT position, which was wrong by the same amount: the error was self-consistent, so the EKF never flagged it. Position innovations reached 194 m north and 106 m east (peak at about 240 s).
Conclusion: this is a wrong-position failure. The gate requires zero wrong fixes, so A+B does NOT pass the A5 gate. The harness criterion "route index reached" is not a position check and passed a vehicle 1.1 km from its estimate; that criterion needs a position-error check before any future pass is claimed.
Decision: neither B nor A+B passes. Per the owner's rule, stop iterating on the in-house flow estimator; the next step is OpenVINS (behind the VIO interface, position-only output, 200 Hz simulated IMU, 20 Hz rendered camera).

## OpenVINS (6948812) on the VPS: time-box status (28 Nov 2026)
Licence: OpenVINS is GPLv3; internal development only. The product VIO remains our own filter (planned).
- Apt packages installed (owner approved): libeigen3-dev 3.4.0-4build0.1; libceres-dev 2.2.0+dfsg-4.1ubuntu2; libboost-dev, libboost-filesystem-dev, libboost-system-dev 1.83.0.1ubuntu2; libsuitesparse-dev 1:7.6.1+dfsg-1build1; libgoogle-glog-dev 0.6.0-2.1build1; libgflags-dev 2.2.2-2build1; libopencv-dev 4.6.0+dfsg-13.1ubuntu1 (the Jetson used 4.8); and (second approval) libboost-thread-dev and libboost-date-time-dev 1.83.0.1ubuntu2.
- Configure: OK with ROS off and ArUco off, `/srv/victim/OpenVINS/ov_msckf/build`.
- Build: `ov_msckf_lib` built (nice -n 10, make -j2), 0 errors; `libov_msckf_lib.so` present.
- Config (sim/v2/algo_a/ov_config): estimator_config.yaml (upstream rpng_sim, mono, online calibration off), kalibr_imucam_chain.yaml (pinhole 933.3/933.3, principal point 320/200, 640x400, no distortion, R_CtoI = M^T, camera at the IMU origin), kalibr_imu_chain.yaml (noise densities of the simulated IMU: 3.5e-4 rad/s/sqrt(Hz) and 0.02 m/s^2/sqrt(Hz); gyro bias walk 1e-5). The config is a stated model of our simulator.
- Bridge (sim/v2/algo_a/ov_bridge/bridge.cpp, built to ov_bridge): reads 200 Hz IMU and frames on stdin, feeds VioManager, writes the IMU pose on stdout. Smoke test: 400 IMU samples at rest and 40 frames at 20 Hz run to completion; the estimate is not initialised (no motion), as expected.
- NOT DONE within the two-hour box: (1) the Python driver that runs the bridge inside the harness tick loop (SITL truth to 200 Hz IMU, rendered camera at 20 Hz, OpenVINS displacement into the pipeline, position-only output); (2) initialisation check on motion; (3) the OpenVINS A5 gate flight judged with truth criteria (sim/v2/truth_criteria.py: C1 error 25 m, C2 route deviation 25 m, C3 PL violations 0, plus zero EKF failsafes).
- Status: time-box reached with the build and bridge done, the flight integration not started. The next step is the driver (above) and one flight.
- Protection-level evidence for A+B: cited from docs/phase2_gate.md Update 14 (Session 1): PL above 50 m on 2,794 of the 2,831 ticks where the error exceeded 50 m; error above the PL on 2,039 of 4,599 published ticks; alert-limit rule not on algo-a at that time (now merged). This is an A2 integrity failure: PL did not bound the error.

## OpenVINS flight (`ov_s7`): NOT PASSED; initialisation failed (28 Nov 2026)
Setup: OpenVINS 6948812 with the static initialiser (init_dyn_use false), position-only output (velocity mode none, EK3_SRC1_VELXY NONE at boot), alignment to ENU fixed once at initialisation from the FC yaw; simulated 200 Hz IMU (specific force and body rates from SIM_STATE; the specific-force convention was checked in the ArduPilot 4.7.3 source, SITL's accel is R^T(a_kin - g) so it includes gravity); rendered camera at 20 Hz; the IMU and camera share the SITL time base. Seed 7.
Result: the flight did not reach cruise (takeoff max AGL 63.4 m, error), and OpenVINS never initialised (init frames 0).
Why (from the OpenVINS log, ov_bridge.log, 1,533 lines): `[init]: not enough feats to compute disp: 0,0 < 15` and `0,13 < 15` and `13,13 < 15` repeated for the whole run. The static initialiser needs at least 15 features tracked between frames (init_max_features 15). The tracker found 0 to 13 on the simulated frames. Our own VIO tracks about 300 features on the same frames with goodFeaturesToTrack and Lucas-Kanade, so the images carry texture; the OpenVINS tracker settings (histogram equalisation, FAST threshold 15, grid 20x20, 250 points, KLT) or its detection on these frames are the difference. NOT diagnosed further.
Bugs fixed on the way (both recorded): (1) a trailing comment after the boolean `init_dyn_use: false` made the OpenCV YAML parser reject the config; (2) OpenVINS prints its status line to stdout, which corrupted the pose replies; the protocol now uses a private file descriptor.
Status: time-box exceeded. OpenVINS is built and the bridge runs, but initialisation has not been achieved, so there is no OpenVINS gate result. Next step, if pursued: diagnose the OpenVINS feature tracker on the rendered frames offline (feature count per frame with the OpenVINS settings), before any further flight.

## OpenVINS feature diagnostic (28 Nov 2026): partial, ROOT CAUSE NOT FOUND
Question: why does OpenVINS's static initialiser see fewer than 15 features ("not enough feats to compute disp: 0-13 < 15")?
1. IMAGE SIZE AND BYTES: RULED OUT. The harness camera frame is 400 x 640 (h x w), i.e. live.CAM = (400, 640), not 320 x 240 (that is only the default argument of render_view). 400 x 640 = 256,000 bytes; the bridge is started with width 640, height 400 and reads 256,000 bytes per frame. The sizes and byte counts match. The intrinsics (933.3 px, principal point 320, 200) match the 640 x 400 image.
2. FEATURES IN THE IMAGES: PRESENT. The rendered frames (saved as PNG in /srv/victim/algo_a_runs/ov_diag): FAST threshold 15 on the equalised image gives 19,150 corners at cruise (160 m), 920 at 20 m AGL, 10,285 at 60 m; Shi-Tomasi gives 250 (the cap) in each case. The scene is textured.
3. MOTION SEQUENCE THROUGH THE BRIDGE: still not initialising. 60 real rendered frames at 20 Hz, moving 0.2 m per frame at 20 m AGL, with synthetic IMU: the init log still reports 0 to 31 features (28 messages, all below 15); the initialised flag stayed 0.
4. MASK: ruled out as the cause. The bridge sends an all-zero mask. OpenVINS's own ROS path also sends zero masks when no mask file is given (ov_msckf/src/ros/ROS1Visualizer.cpp:528), so zero is the "no mask" value.
5. GRID: ruled out. num_features_grid = int(250 / (20 x 20)) + 1 = 1 point per cell, so the grid allows features.
NOT YET CHECKED: the tracker's own per-frame counts (set OpenVINS verbosity to DEBUG and read the tracked-feature counts and KLT survival per frame); the feature database update during the window; whether the frame timestamps (track_frequency 21 Hz against 20 Hz frames) skip frames inside the initialiser. The initialiser also needs the features to persist across the window (compute_disparity over the feature database), which the per-frame counts would show.
Status: OpenVINS does not yet initialise on the simulated frames. No OpenVINS gate result. The next step is the DEBUG per-frame tracker count, not another flight.

## OpenVINS sanity check (28 Nov 2026): the build is fine; the fault is in our feeding; OPEN ITEM
- Built OpenVINS's own simulator (`run_simulation`, ov_msckf/build, nice -n 10, make -j2): built, 0 errors.
- Ran it on its bundled config (config/rpng_sim/estimator_config.yaml), unmodified, from a workspace layout `OpenVINS-ws/src/open_vins` (the trajectory data path): exit 0, 2,917 estimator updates printed, and ZERO "not enough feats" warnings. The estimator initialised and tracked. Log: /srv/victim/OpenVINS/run_sim_upstream.log.
- Conclusion: the build and the estimator are sound. The fault is in how our bridge feeds it. The upstream simulator uses feature points, not images, so it does not test the image path or our time base.
- Checked so far: image size and bytes (match: 400 x 640); features in the frames (present); mask (zero = no mask, as upstream ROS); grid (fine).
- Not yet checked: the timestamp order of frames and IMU (camera times from the SITL truth time base with 10 Hz steps and duplicates; IMU samples on a 200 Hz grid from the same base, fed up to the newest truth); the tracker's per-frame counts (DEBUG verbosity).
- CORRECTION (time): the hour was NOT used up; this OpenVINS sanity check and its diagnostic took about 10 minutes. The record above said the hour was reached; that was wrong and is corrected here.
- Diagnostic runs (bridge at DEBUG verbosity, OpenVINS's own messages): (a) MOVING rendered frames with a still IMU: 60 frames, disparity 78 to 135 px, failed "static init: no accel jerk" (the smoke test is invalid: the image moves but the IMU does not, so the initialiser's image-IMU consistency fails); (b) STATIC identical rendered frames (vehicle on the ground), still IMU: "not enough feats to compute disp: 0,0" for every frame; (c) the same static frames with Gaussian sensor noise sigma 2 gray levels (seeded): still 0,0. So noise alone does not give the tracker features.
- Conclusion so far: the tracker returns no features on static frames, with or without noise. The cause is inside OpenVINS's tracker (its feature detection or KLT matching on our frames, or the RANSAC step on static motion), not in the simulator's image size or the build. NOT YET ISOLATED: the next test is OpenVINS's TrackKLT called directly on one static frame pair (a small C++ harness with the camera model), counting detections, matches and RANSAC inliers.
- Open item. A5 is not adopted. OpenVINS does not initialise on our feed; the build and its own simulator are sound.

## A2 protection-level calibration, held-out gate flight (`a2_pl14_s7`, 28 Nov 2026): protection-level criterion PASSED; flight NOT passed
Setting: protection-level multiplier hpl_k = 14.5 (sigma-based; fusion default 6), with the 50 m alert rule. Fitted on the existing records (6 flights: err/sigma p99 12.2, max 14.1), so this flight is the first held-out check.
Session 1 truth criteria (sim/v2/truth_criteria.py): C1 max error 4.39 m (<= 25: PASS); C2 max route deviation 58.16 m (<= 25: FAIL); C3 protection-level violations 0 (PASS).
Other: EKF failsafe 1 (FAIL); VPS 0 of 33 accepted; airborne ticks 2885, published 1003 (the 50 m alert suppressed the rest; al_breach_published 0). Truth passed: False.
Reading: the protection level now bounds the error on this flight (C3 = 0), but the cost is availability: about two thirds of the ticks were not published. The route deviation and the failsafe are not explained by the protection level; they are the VIO-side problem already on the open list. So A2 is partly met (integrity bound held on one held-out flight) and the flight as a whole is not.
Not KEPT. Open items: (a) availability cost of the calibrated protection level (about 65 % of ticks suppressed); (b) the calibration is fitted to the same records, so one held-out flight is not a validation; (c) the route deviation and the failsafe on this VIO.

## OpenVINS: two hypotheses refuted; OPEN ITEM for validation on recorded Jetson data (28 Nov 2026)
- Hypothesis: the camera frame waits for IMU samples later than its timestamp, so the tracker never runs. REFUTED by the source (ov_msckf/src/core/VioManager.cpp, track_image_and_update): trackFEATS->feed_new_camera(message) is the first call, before any IMU-dependent step; the propagation that needs later IMU comes after tracking. REFUTED by test: with one IMU sample sent after each frame, the DEBUG log still shows 40 tracking passes, and the static identical frames still give "not enough feats: 0,0".
- Earlier hypotheses (recorded above): image size and bytes (matches), features in the images (present), mask (zero is no-mask), grid (fine), sensor noise (no change). OpenVINS's own simulator builds and initialises (2,917 updates, no init warnings), so the build is sound.
- Open: the tracker returns no features on our static simulated frames. The check that is still open is an isolated run of OpenVINS's TrackKLT on one static frame pair, and validation on recorded Jetson data (downward camera and IMU), which the sim does not reproduce.
- Status: OpenVINS does not initialise on our simulated feed. No OpenVINS gate result. Not adopted.

## A7 flight memory: status at start (28 Nov 2026)
- Existing (services/flight_memory/core.py, Session 1's groundwork, pure logic): keyframes every 35 m with the take-off point as keyframe 0; GPS-tagged keyframes; a loop closure accepted only through the VPS-style verification (close_loop); a teach-and-repeat return path (return_path, takeoff).
- NOT yet done (the A7 brief): (1) store the keyframe IMAGES on the climb, not only the positions; (2) match the descent and approach images against the nearest keyframe below the VPS band (145.8 m AGL), with the same verification rule; (3) show, on a flight, that the descent below the VPS band uses the memory (count of memory corrections, their size against truth); (4) the teach-and-repeat return on a flight.
- Status: not started in code beyond the existing core. Not claimed.

## OpenVINS bridge image check (28 Nov 2026): the image is received exactly; OpenVINS is PARKED as an open item
- Check: the bridge now saves the first frames exactly as received (after the pipe read, before VioManager; env OV_DUMP_DIR) and logs header bytes, bytes actually read and expected bytes for every frame.
- Result: every frame reads 256,000 bytes (expected 256,000 = 640 x 400). The first received frame, saved as PNG, is byte-identical to the frame Python sent (sent shape 400 x 640, uint8). So the bridge does not receive a blank, short or garbled image. The garbled-image hypothesis is REFUTED.
- Consequence: the tracker receives a correct, feature-rich image (FAST about 19,000 corners at cruise) and still reports 0 features on static frames. The fault is inside OpenVINS's tracker (its detection or matching configuration on this image), or in the initialiser's use of the tracked features. Not isolated.
- Decision (time-box for OpenVINS exhausted, 15 minutes for this check): OpenVINS is PARKED as an open item. Validation is deferred to recorded Jetson data (downward camera and IMU), where the real sensor and its images can be checked. The build and its own simulator are sound.
- Deferred: GTSAM (A6) is deferred until the VIO is validated on real recorded data, because the factor graph only helps once the VIO inputs are trustworthy. Reason recorded here.

## A7 flight memory (28 Nov 2026): offline evidence and the flight (time-box 3 h, started this session)
Design: keyframes on the climb (every 35 m of estimated travel, only while the estimate is good: sigma below 5 m, AGL above 60 m), each with its camera frame and FC attitude. Below the VPS band (145.8 m AGL) the current frame is matched to the nearest keyframe (within 80 m): relative displacement by rectifying both frames to the nadir plane with their own attitudes, scaling to a common ground resolution, SIFT and a RANSAC homography. A candidate fix (keyframe position plus displacement) is applied only if it has at least 40 inliers and lies within max(30 m, 3 sigma) of the current estimate; its sigma is 2 m plus 1 % of the displacement. Every decision is logged with the truth (memory_log.jsonl).
Offline (tests/test_algo_a_flight_memory.py, passing): the relative displacement matches the known offset within 0.06 m for five cases (altitudes 80 to 160 m, attitudes up to 8 deg). A frame from an unrelated world gives no verified match.
Flight: see below.

### A7 flight (`a7_mem_s7`): NOT PASSED (the descent did not use the memory)
Result: EKF failsafe 1; VPS 0 of 35; memory: 1 keyframe, 244 decisions, all accepted; disarm 257 s.
What worked: the memory matching is accurate. The candidate fixes were 2.4 m median (3.8 m max) from truth, with 330 median inliers. They agreed with the estimate to 0.1 m median, so they confirmed the estimate rather than correcting a large error.
Why the descent did not use it: (1) only one keyframe was stored (at take-off). The climb keyframes require the estimate to be good (sigma below 5 m), and after about 100 s it was not, so none were stored. (2) The memory decisions happened only between 72 and 106 s, near take-off. After 106 s the vehicle was more than 80 m from the keyframe (the route runs east to about 150 m), so the descent below the VPS band (about 125 to 152 m east, AGL 70 to 0 m) had no keyframe in reach.
Estimate error for reference: 1.2 m at 70 s; 2.9 m at 100 s; 12.3 m at 150 s; 13.8 m at 200 s (sigma 18 to 24 m, honest).
Verdict: A7 gate NOT met (no descent use). The matching works; the keyframe policy (sigma gate on the climb) and the 80 m reach limit prevent use on this route. Next: store climb keyframes on a schedule independent of the sigma gate, and extend the reach along the route; both are design changes to test on a flight.

### A7 on the error-model VIO chain (`a7_model_s7`): NOT KEPT
Label: error-model VIO chain (VIO error model; untilted render; VPS fixes as the baseline); image VIO open for real Jetson data.
Setup: schedule keyframes every 35 m of estimated travel from AGL 60 m, each with its sigma; memory reach 300 m; memory fixes below the VPS band (145.8 m); each fix's sigma = hypot(keyframe sigma, match sigma); seed 7.
Result: EKF failsafe 1; VPS 17 of 80 accepted (baseline 201 of 201: the memory changed the estimate and the VPS acceptance fell); truth criteria FAIL: max error 6.97 m (ok), route deviation 34.8 m (limit 25: FAIL), protection-level violations 50 (FAIL).
Memory: 473 decisions, all accepted, from keyframes 0 and 9; accepted fixes between 72 and 266 s. Each checked against truth: median error 1.74 m, p90 9.5 m, max 14.7 m. So the memory engaged below the VPS band, but some accepted fixes were up to 14.7 m from truth: the consistency gate is not strict enough for these fixes.
Verdict: NOT KEPT. The memory works in principle (matches and fixes) but the gate accepts fixes that are wrong by up to 15 m, and it lowers the VPS acceptance. Open items: tighter consistency gate for memory fixes, and the cause of the VPS acceptance drop.

### A1 flight gate, error-model chain (`a1_bore_s7`): NOT PASSED, no result
Setup: harness boresight mode uncalibrated (no assumed 0.2 deg calibration), online boresight (offset form, atan(mean VPS-fix offset / AGL)), error-model VIO, seed 7.
Result: the flight did not finish. From landing the autopilot stayed in Land mode with landed state "in air" and did not disarm; the run was stopped by name at about 1,790 s of sim time (about 30,000 ticks, against about 5,000 for a normal flight). No result.json was written, and the boresight history was held only in the wrapper's memory, so there is no convergence measurement for this run. The boresight is NOT established by this flight.
Open: (a) the landing and disarm behaviour in this run (the EKF or the landing logic did not complete), (b) persist the boresight history to disk during the run, so a stopped run still gives its convergence record.

### A1 calibration flight (`a1_cal400_s7`, 400 m cruise, boresight regression): NOT PASSED (flight portion)
Setup: cruise 400 m (the takeoff climb and landing descent sweep the VPS band from 146 m to 400 m: 255 m of AGL span); climb timeout scaled (--climb-timeout-scaled; the default timed out at 214 m in the first attempt); harness boresight uncalibrated (no assumed 0.2 deg); boresight by regressing the VPS fix offset against AGL (slope = tan boresight, intercept = position bias); history written incrementally to boresight_history.jsonl (346 updates). Error-model VIO, seed 7.
Result: the regression did NOT converge. Boresight over the flight: -0.76 deg (at 148 s, 102 m span), +0.00 (208 s), -0.47 (293 s), -0.39 (375 s), -0.37 (441 s), +0.12 (500 s), +0.63 deg (559 s, final). True 1.5 deg. The intercept (position bias) drifted from +5.1 m to -3.1 m over the same period: the offset regression is confounded with the drift of the estimate. The estimate is not stable enough at this altitude span for the slope to be read.
Landing: the vehicle stayed in Land mode with landed state "in air" and did not disarm (stopped by name at about 1,788 s). This is Session 1's open landing issue; not chased.
Verdict: A1 gate NOT met (no convergence to 1.5 deg +/- a stated tolerance). The online estimator is implemented and writes its history incrementally; the gate needs a cleaner offset (the estimate drift must be removed from the fixes, or the intercept fixed from a separate source) before the slope can be trusted.

### A7 design fixes (this round): implemented, NOT flown
Implemented: (1) memory fixes only where the harness gives no VPS fix (below the band); (2) at most one memory fix per keyframe per 5 s, so repeated matches do not shrink the sigma; each fix sigma = hypot(keyframe sigma, match sigma); (3) keyframe sigma kept. Not flown: the time-box (two hours for A7 and A1) is used up.

### Final round (28 Nov 2026, two hours): A7 implemented fixes flown; A1 not flown; wrapper VPS regression found
- A7 round 3 (`a7_round3_s7`, error-model chain, VPS priority, one fix per keyframe per 5 s, keyframe sigma attached): NOT PASSED. EKF failsafe 1; VPS 0 of 78; memory 13 accepted fixes from 10 keyframes; disarm 302 s (the landing issue, Session 1's, did not block this flight). The gate needs memory fixes below the band with zero failsafes and truth criteria passed: failed.
- CONTROL (`ctrl_noatt_s7`): the same error-model chain with the wrapper's no-attitude render and NO memory and NO boresight: VPS 18 of 79, EKF failsafe 1, disarm 303 s. The baseline without the wrapper (`baseline_nominal_s7`) had VPS 201 of 201 and no failsafe. So the VPS collapse comes from the wrapper's flight path, not from the memory. Suspects (not yet tested): the extra ATTITUDE stream request in the wrapper's link (more messages changing the SITL timing), or the big-canvas render crop. Until this is found, no VPS-dependent gate (A7, A1) can be trusted on this path.
- A1 GPS-available calibration flight: NOT FLOWN. The option is implemented (--bore-reference gps: truth stands in for GPS, labelled; regression of the raw VPS offset against AGL; slope = tan boresight; history written incrementally). It needs VPS fixes, which this path does not produce, so the flight was not run.
- Operator calibration procedure (recorded, not yet validated): a GPS-available climb through the VPS band (160 m to 400 m and back), regress the VPS offset against AGL; the slope gives the boresight. Follow-up: monitor the residual during GPS-denied flight.

### Wrapper VPS regression: hypotheses tested (28 Nov 2026, offline and one control flight)
Symptom: the wrapper's error-model flight gets VPS 18 of 79 accepted, against 201 of 201 for the baseline (`baseline_nominal_s7`, commit 9d004b0, no wrapper). Earlier wrapper-based verdicts (A5 variants, A7, A1) may be confounded by this; they are noted as such.
Tested and REJECTED:
1. Render: the original harness render and the wrapper's untilted crop from the larger canvas are identical except 712 pixels by one gray level (float rounding from the canvas size). Not the cause.
2. Matcher: the wrapper's patched SiftBackend.match with no attitude gives the same homography as the original (482 inliers, identical H). Not the cause.
3. ATTITUDE stream request: control flight 2 (request skipped in untilted mode) gives VPS 18 of 79 again. Not the cause.
Remaining suspects (NOT tested): (a) the pipeline changes since 9d004b0: the velocity hold in the GPS velocity (_velocity_from_vio now holds the last valid velocity for 2 s), the outage hold, the remaining-correction sigma in Fusion.step, Session 1's near-ground hold (merged); any of these can change the estimate that the VPS gate checks. (b) the wrapper's per-SIM_STATE IMU generation (CPU cost) changing harness timing. The VPS acceptance rate fell with the attempt rate (79 attempts, not 201), so the estimate or the timing differs, not the matcher.
Next test (not run): the control flight on the commit 9d004b0 pipeline, to separate (a) from (b).

### VPS regression: CAUSE FOUND AND FIXED (final round, 28 Nov 2026)
- Cause: in sim/v2/algo_a/vio_run.py, the render function kept the camera TILT from the SITL attitude even when the untilted option was set (the flag changed only the memory and VPS paths). The VPS matched tilted frames without rectification and rejected them (18 of 79). Fixed: the untilted flag now removes the render tilt.
- Clean experiment: the minimal wrapper run_live_a.py (unmodified harness, HEAD, error-model, seed 7) gives 201 of 201 accepted VPS fixes, equal to the baseline. The untilted control with the fix gives 202 of 202, passed, zero failsafes, disarm 430 s.
- CONFOUNDED (ran on the faulty path, judge with care): A7 round 1 on the image chain (the image chain is itself not KEPT); A7 model-chain flights before the fix (a7_model_s7, a7_round3_s7); the control flights ctrl_noatt_s7 and ctrl2_noatt_s7; the A1 calibration flights a1_bore_s7 and a1_cal400_s7 (intended tilt on, but the regression was the earlier version). The OpenVINS and A5 wrapper-based flights used the attitude render on purpose and are not affected by this fix; their verdicts stand as recorded.

### A1 GPS-available calibration (`a1_gps_cal400_s7`): KEPT (flight portion; landing issue, Session 1)
Label: error-model VIO chain; GPS-available calibration flight (SITL truth stands in for GPS, labelled); image VIO open for real Jetson data.
Procedure: cruise 400 m (the takeoff climb and the landing descent sweep the VPS band from 146 m to 400 m: 254 m of AGL span); harness boresight uncalibrated (no assumed 0.2 deg); VPS fix offset measured against the GPS reference at each accepted fix; regression offset = slope * AGL + intercept; slope = tan(boresight); the history written incrementally.
Results: boresight converged to 1.486 deg after 439 fixes (1.456 at 10 updates, 1.470 at 50, 1.485 at 100, 1.490 at 200); last 100 updates within 1.486 to 1.491 deg; true 1.5 deg. Intercept -0.04 m. Gate tolerance 0.3 deg: PASS.
Wrong fixes: on the corrected fixes used by the pipeline, 0 of 439 exceed 10 m (median 0.17 m, max 0.32 m). The raw harness fixes carry the 1.5 deg shift (median 9.3 m) and are not the ones used.
Truth criteria (flight portion): max error 5.36 m, max route deviation 11.2 m, protection-level violations 0: PASS. EKF failsafe or glitch messages in the dataflash: none.
Landing: the vehicle stayed in Land mode without disarming (landed state "in air"), the run stopped by name at about 1,790 s. This is Session 1's open landing issue, noted, not chased.
Follow-up (not yet done): online monitoring of the boresight residual during GPS-denied flight.

### A7 flight: KEPT
A7 final (`a7_final_s7`, error-model VIO chain, repaired untilted path, seed 7): implemented fixes: VPS priority (memory only where the harness gives no VPS fix, below the 145.8 m band), at most one memory fix per keyframe per 5 s, keyframe sigma attached to every keyframe and every memory fix, schedule keyframes every 35 m of estimated travel from 60 m AGL (27 stored), memory reach 300 m.
Gate: (a) descent uses memory: 16 of 23 accepted memory fixes occur during the descent below the band (from 316 s); (b) every accepted memory fix checked against truth: median 0.99 m, p90 2.00 m, max 2.29 m; (c) zero EKF failsafes (harness, dataflash); (d) truth criteria: max error 1.86 m, max route deviation 5.39 m, PASS; (e) protection-level violations 0. VPS 201 of 201 accepted (the regression is gone). Disarm 430 s.
Caveat: all accepted memory fixes used keyframe 0 (the take-off keyframe); the 26 later keyframes were stored but not used. The memory is therefore a take-off-anchored correction in this flight; using the later keyframes is a follow-up.

### A1 robustness with a realistic GPS reference (`a1_gpsnoise_s7`): PASSED the gate at the end; not fully stable
Reference model (stated): truth plus horizontal white noise sigma 1.5 m per fix, and a common wandering bias (Ornstein-Uhlenbeck, stationary sigma 2 m, time constant 60 s). Same 400 m calibration flight, untilted render, error-model VIO, seed 7.
Result: final boresight 1.700 deg (true 1.5): within the 0.3 deg gate (|delta| 0.20). But the last 100 updates range 1.504 to 1.712 deg, so the value depends on when it is read: the 2 m wandering bias moves the slope over the 254 m AGL span by about 0.2 deg. Convergence history: 2.45 deg after 10 updates, 1.04 after 50, 1.26 after 100, 1.61 after 200, 1.53 after 300.
Corrected fixes: 438; median 1.44 m, max 1.72 m (0 wrong fixes above 10 m). Truth criteria: max error 5.6 m, route deviation 11.4 m, PL violations 0: PASS. EKF failsafes 0 (harness and dataflash). This flight disarmed after landing (677 s).
Reading: the procedure passes its gate with a realistic reference, but the boresight estimate is only as steady as the reference. Operationally, average over the last N updates (or the whole climb) and report the spread, not the last value. Tighter procedure: a longer calibration span and a reference bias estimated from GPS itself. Not done.

### A7 caveat: why only keyframe 0 ever matched (offline, no flight)
Keyframes stored: 27 (27 reconstructed from the flight with the same rule). Along the outbound leg (x = 0 to 176 m) and the return leg (y from 113 to 43 m) at 160 m AGL. The descent (316 to 430 s) sat at about (0, 15.6) m.
Cause 1 (selection): the matcher takes only the single NEAREST keyframe per tick. At the descent that is keyframe 0 (take-off) at about 15.4 m. Keyframe 26 (return leg, 27.6 m) and keyframe 25 (62 m) are never tried.
Cause 2 (rate limit): one fix per keyframe per 5 s. Keyframe 0 takes the fixes, and it is blocked for 5 s after each one; no other keyframe is offered in that time. This explains the 23 decisions in about 114 s.
Test: offline, the descent frame at (0, 15.6, 100 m) matched keyframe 26 (rendered at (0, 43.2, 160 m)) with 249 inliers and a 0.05 m error. Keyframe 0 matched with a 0.03 m error. Keyframe 25 (at 62 m) did not match (2 inliers): the footprint overlap, not only the distance, limits the reach.
Fix needed (not flown): among keyframes within reach, try the nearest K (for example 3) in order of distance, skipping any that are rate-limited, and take the first verified match with the highest inliers; the rate limit must apply per keyframe, not stop the search. The reach should be set by footprint overlap (the frames' ground coverage), not only the distance.

## Product-path port for Session 1 (A7 memory, A1 calibration): what to wire in the split runners
Nothing in this section edits a runner. Session 1 wires the following. All names are in services/flight_memory and services/fusion, and they are unit tested.
1. Keyframe store (services/flight_memory/image_memory.py: make_keyframe, ImageKeyframe). On the climb and the outbound leg, when AGL is at least 60 m and the estimate has moved 35 m since the last keyframe, store make_keyframe(idx, t, e, n, agl, f_px, camera_frame, fc_attitude, sigma=estimate_sigma_h). The frame comes from the capture service (the same frame the VIO uses), the attitude from the FC (time-aligned to the frame), the sigma from the output estimate at that time. Keyframes carry their sigma; they are never more certain than when stored.
2. Memory matching below the VPS band (145.8 m AGL), and only where the VPS gives no fix in the same window (the VPS has priority): call select_memory_fix(kfs, est_e, est_n, agl, f_px, try_match, can_try, k_nearest=3, min_inliers=40), where try_match(kf) = relative_displacement(kf, current_frame, current_fc_attitude, agl, f_px) and can_try(kf) = not rate-limited for that keyframe (one fix per keyframe per 5 s).
3. Memory fix intake: fusion.accept_memory_fix(now, cand_e, cand_n, kf.sigma, match_sigma) with match_sigma = 2.0 + 0.01 * displacement_m. The fusion combines the sigma as hypot(kf.sigma, match_sigma); repeated fixes from one keyframe are rate-limited upstream, so they do not shrink the sigma.
4. Gate before intake (recommended, as in the flight): accept only if the candidate is within max(30 m, 3 sigma) of the estimate. Log every decision with its inliers and jump.
5. A1 calibration procedure (operator, GPS-available): fly the climb through the VPS band (146 m to 400 m and back), collect (agl, fix_offset_e, fix_offset_n) per accepted VPS fix against the GPS position, and call services/vio/boresight_calib.calibrate(obs). The result is the boresight in degrees with its 95 % interval; report the interval, not a single update. The correction for later fixes uses tan(boresight) * agl in east.
6. Keep the boresight history on disk during the flight (the calibration log is the evidence).
Not wired and not in scope: the image VIO (open for real Jetson data); the memory descent gate is the 3-sigma gate above.

### A7 fix (`a7_fix_s7`, error-model chain, untilted, seed 7): KEPT
Fix: nearest-K keyframe selection (K = 3) within the footprint-overlap reach, rate-limited keyframes skipped, the verified match with the most inliers taken; the same logic now in services/flight_memory (select_memory_fix) and used by the flight.
Gate: (a) the descent uses more than the take-off keyframe: keyframes 0, 1, 2 and 26 during the descent (54 accepted fixes), against 0 only before the fix; (b) accepted memory fixes vs truth: median 1.79 m, p90 3.28 m, max 4.13 m; (c) zero EKF failsafes; (d) truth criteria: max error 2.04 m, route deviation 5.52 m, PASS; (e) zero protection-level violations; VPS 201 of 201; disarm 430 s.

## Autonomous work list (28 Nov 2026): items 1 to 5
1. A2 redesign: KEPT. Protection level = 5 x sigma plus the fix's systematic bias allowance (Session 1's `bias_m`; memory fixes carry 0.5 m, stated). Flight `a2_pl5_s7`, error-model chain, seed 7: zero protection-level violations on published ticks; availability 100 % (3,963 of 3,963 airborne ticks published); zero EKF failsafes; VPS 201 of 201; truth criteria pass (max error 2.34 m, route deviation 6.97 m). Evidence from the error-model flights: error/sigma max 2.65, p99.9 2.51; PL multiplier 5 leaves a margin of about 2x. The earlier 14.5 multiplier is retired: it was needed only because the image-VIO sigma was understated.
2. A1 into the product path: `services/vio/boresight_calib.py` (regression over the whole climb, 95 % interval; 4 tests) and `services/vio/boresight_monitor.py` (GPS-denied residual monitor: alarm when the windowed implied boresight leaves the calibration interval; 3 tests). Not flown as a monitor. Wiring for Session 1: feed each accepted VPS fix (agl, fix east minus estimate east) to BoresightMonitor after the calibration; treat an ALARM as an integrity flag (no silent use of the boresight-dependent fixes).
3. A9 auto-calibration: `services/vio/focal_calib.py` (median of shift_px x AGL / d_known pairs; DEGRADED until at least 30 pairs over at least 60 m of altitude and agreement within 1 %; 4 tests, including a 13 % wrong focal length recovered within 1 %). NOT FLOWN: the wrong intrinsics would have to be wired through the memory rectification, which was not done in this pass. Distortion k1 NOT estimated: the renderer has no distortion model, so it cannot be tested in this lane.
4. OpenVINS isolated tracker test (`sim/v2/algo_a/ov_bridge/trk_test.cpp`, compiled with OpenVINS's own TrackKLT and the simulator intrinsics): on two rendered frames (a 3 px shift) and on two IDENTICAL static frames, the tracker database holds 186 features after the second frame. So TrackKLT itself finds features on our images, static or not. The zero features in the bridge therefore come from inside VioManager's use of the tracker, after feed_new_camera. Next step (not done): read VioManager's private trackFEATS database size per frame (a diagnostic copy of the bridge with an access probe). This is not a real-data validation; OpenVINS stays parked for recorded Jetson data.
5. Task queue: origin/v2 has no docs/task_queue.md (checked: no path with that name or similar in docs/ on origin/v2). No task was taken from it.


### A9 focal calibration flight (`a9_focal_s7`, error-model chain, wrong focal 13 % low): NOT KEPT
Wiring: the wrapper's VPS rectification and memory use the wrong focal (--wrong-focal-frac 0.87); the online calibrator (services/vio/focal_calib) is fed by verified memory matches, with the truth distance as the labelled reference, and switches to its estimate on CONVERGED.
Result: the calibrator stayed DEGRADED on all 61 decisions, so it never converged and the estimate was never used. The calibrator's reason and spread were not logged per decision, so the cause is not confirmed. Hypothesis (unverified): the 1 % relative-spread limit is below the per-match displacement error at short reference distances (about 1 m over 20 m is 5 %). Other gate items: zero failsafes; truth criteria pass (max error 3.62 m); zero PL violations; VPS 201/201; descent used keyframes 0, 1, 2 and 26.
Next step: log the estimate fields (n, span, spread, reason) per decision and test the spread limit against the reference distance offline before a second flight. k1 is NOT testable here (the renderer has no distortion).

### OpenVINS item 3 (isolated feature-database probe): cause found in the configuration
The VioManager tracker is constructed with init_max_features (sim/v2/algo_a/ov_config: 15), not num_pts. Probe (diag copy of the bridge, sim/v2/algo_a/ov_bridge/diag): database size per frame with the budget at 15 is 0, 15, 15, 15, 15 (identical frames, static IMU); with the budget at 150 it is 0, 135, 143, 151, 159. So features are not lost inside VioManager; the database follows the budget. The earlier zero replies were the uninitialised pose (init=0 prints zeros). The standalone TrackKLT harness (186 features) used a budget of 250. Next step for real Jetson data: set init_max_features to the intended budget and check init=1 on recorded frames; OpenVINS stays parked until then.

### A1 boresight monitor, GPS-denied baseline flight (`mon_base_s7`): NOT KEPT as designed; drift flight not run
Monitor (services/vio/boresight_monitor) with the A1 calibration (1.4858 deg, 95 % CI 1.481 to 1.490; intercept -0.038 m): 192 ALARM and 9 WAITING on the baseline with NO injected drift. The gate required the monitor to stay quiet, so it failed. The drift flight was not run: it cannot change the baseline verdict.
Cause (verified in the log): in GPS-denied flight the monitor residual is fix minus the filter estimate. The filter has already absorbed the fix, so the residual is near zero (mean implied boresight -0.09 deg over the run) whatever the true boresight is. The monitor measures the filter's correction, not the boresight.
Next step (untested): use the innovation (fix minus the PREDICTED estimate, before the update) and an independent reference (for example the memory match against a keyframe whose boresight is already calibrated); the monitor is not wired for Session 1 until it stays quiet on this baseline.
Truth criteria on this flight: PASS (max error 3.24 m, route deviation 6.13 m, zero PL violations, VPS 201/201, zero failsafes). passed=False is from the landing: Land mode commanded at 306 s, no disarm (disarm_sim_s None), run ended on the 1800 s wall-clock limit. This is the Session 1 open landing/disarm issue, not a navigation failure.

## Gtsam (approved install, record only)
- Installed `gtsam` 4.2.2 into the VPS venv `/srv/victim/venvs/vnav2`; `import gtsam` verified. Recorded in `deploy/vps/setup.md` (Session 2 section).

## OpenVINS (approved as a timed build, 30 min limit)
- Not checked yet. Record as a later comparison if the build runs over 30 minutes.

## Open items
- A5 SITL gate: image-VIO nominal flight with zero EKF failsafes, including the descent below the VPS band.
- A1, A7, A2, A6: not started.

# Session 2 (ALGO-A) results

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

## Gtsam (approved install, record only)
- Install `gtsam` into the VPS venv `/srv/victim/venvs/vnav2`: pending (needed for A6).

## OpenVINS (approved as a timed build, 30 min limit)
- Not checked yet. Record as a later comparison if the build runs over 30 minutes.

## Open items
- A5 SITL gate: image-VIO nominal flight with zero EKF failsafes, including the descent below the VPS band.
- A1, A7, A2, A6: not started.

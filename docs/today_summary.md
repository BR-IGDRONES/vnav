# Today in plain language (26 Nov 2026)

Status: FINAL for 26 Nov 2026 (demo-v2 NOT tagged: the merge condition is not met, see the EOD report).

## What works
- **Simulated flight, end to end.** A simulated copter takes off, flies a 1.8 km loop and lands. It gets its position only from our GPS_INPUT stream, computed from camera-like images matched to a map, and a particle filter. It is simulation only.
- **Failsafe.** When the position stream stops, the autopilot's own failsafe switches to LAND by itself, about 8 seconds after the stream stops. Fixed today: the run now ends after the vehicle is on the ground.
- **The OV9281 bench camera.** It streams grey images at about 80 frames per second with no dropped frames in 30 minutes. Our tracker runs on it, with a health flag (GOOD, LOW_TEXTURE, LOST), and it shows LOST when covered.
- **Demo.** Three scripts (nominal flight, failsafe flight, camera window), each with reports and videos.
- **Tests.** 86 unit tests pass on dev (76 at the start of the day).

## Key numbers (simulation, synthetic world, VIO error model, calculated 2.8 mm camera profile)
- Nominal route (solo reference): 1809 route ticks, landed; filter error median 0.53 m; EKF error median 0.97 m (max 2.97 m). Demo nominal re-run after the fixes: 1811 ticks, EKF max 3.0 m.
- Solo latency reference (full rendering, nothing else running): frame-to-send p99 201 ms, max 251 ms; pipeline-only p99 150 ms (0 sends above 250 ms without render). Render median 39 ms.
- Reduced-rendering runs (not for latency claims): frame-to-send p99 about 180 ms.
- Filter accuracy (3 repeats each, mean NEES and coverage): coverage 100 % in every repeat; mean NEES nominal 0.50 / 1.19 / 2.00, drop 25 % 0.90 / 0.90 / 2.01, drop 50 % 1.19 / 0.76 / 0.84, drop 75 % 0.65 / 0.58 / 0.67. The filter is **not a pass**: too wide in every case, and the nominal case is not repeatable.
- Camera: 80 fps, 0 missing frames in 30 minutes; CPU median 48 °C, peak 48.7 °C.

## What is still open
- The filter's uncertainty is not yet right at 50 % and 75 % removal. It will be re-fitted on real flight data.
- Camera lens: field of view and focal length not confirmed; the camera is not calibrated.
- IMX477 is not connected (bench camera only).
- Image-based VIO is not in the loop; the simulation uses an error model.
- Exit code 134 at interpreter shutdown in one parallel test (outputs complete).
- Parallel flights: only with reduced rendering and at most three instances; full-rendering full-length runs must run alone.

## Next steps
1. **Automatic camera calibration** (main path): online estimation of intrinsics, distortion, camera-IMU extrinsics and time offset, plus boresight and scale from VPS, with a convergence check before any value is trusted. Not built yet. The manual chart procedure (`docs/calibration_ov9281.md`) is the fallback.
2. **Real visual odometry** on the camera, replacing the error model.
3. **Shadow-flight package:** the system runs on the aircraft's data without controlling it, to compare against the autopilot.
4. **Field data:** real flights with a safety pilot, under DGCA rules, to re-fit the filter.

## EOD report
- Done: unit suite 86 pass; camera 60 s timing and 30 s tracking (0 missing frames); sweep (18 reduced runs: nominal, drop 25/50/75 % each x3, seed-0 short cases, forced LOST); regression (failsafe, forced LOST, nominal); demo nominal and failsafe re-run with the fixes; fixes H-1 (stall watch), H-2 (end on disarm), B-1 (calibration capture); reports for 22 runs; fallback folder; health board; calibration procedure (fallback); acceptance script.
- Numbers: see the key numbers above and docs/health_board.md (before vs after).
- Blocked or open: SAFETY S-1 (EKF failsafe LAND in one nominal repeat; the vehicle stayed in LAND for about 270 s), SAFETY S-2 (EKF jumps 18 m when GPS fixes resume after a 30 s loss), the filter width (all cases too wide), exit code 134 at shutdown, lens focal length pending, IMX477 not connected, focus-check tool still Argus-only.
- Decisions needed from you: land or AltHold for test flights; linger for overnight runs; lens answer; Gazebo time box.
- Tomorrow: investigate S-1 and S-2 first (log sent versus EKF velocity; dataflash innovations; a re-acquisition rule); then the calibration path; then the 3-repeat filter re-run after any change. No merge to main until S-1 and S-2 are closed.

## Merge decision (recorded 26 Nov 2026, operator decision)

The operator decided to merge dev into the trunk and tag demo-v2, with these open items listed as known limits of demo-v2:
- S-1: EKF failsafe LAND in one nominal repeat; the vehicle stayed in LAND for about 270 s (open).
- S-2: EKF position jump of 18.2 m when GPS fixes resume after a 30 s loss (open).
- Filter width: coverage 100 % and too wide in every repeated case (open; re-fit on real flight data).

Reasoning given by the operator: the merge condition was not broken by today's fixes. The filter verdict changed because of the stricter repeat rule R-1 (the single-run pass was judged on one run), and S-1 and S-2 already existed in demo-v1, so they are not regressions caused by today's changes. The earlier decision (no merge) is superseded by this one.

Trunk note: the repository has no branch named "main"; the trunk is "master". The merge went into master.

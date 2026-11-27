# Today in plain language (27 Nov 2026)

Status: 27 Nov 2026. **Demo-v4 tagged** on dev (7b83796) after a dry-run from a clean clone: camera, one nominal flight and one failsafe flight all passed (see the end of this file). Everything below is simulation or synthetic unless stated.

## What changed today
- **Soak finished.** 35 simulated cases. The 30 nominal flights all completed the 1.8 km route. None fell into the EKF failsafe. The earlier single failsafe (S-1) is marked "fixed, monitored", not "proven": see the honest note below.
- **Code consolidated.** One closed-loop runner and one particle filter are now on dev. The old versions are in `archive/`. A check from the merged code gave the same result as the soak (within run-to-run variation).
- **OpenVINS evaluated (not in the pipeline).** Accuracy and timing numbers below. Labelled clearly: the accuracy run is the built-in simulator feeding feature points, and the timing run uses synthetic images with a simulated IMU.
- **OV9281 exposure read-back.** The camera's exposure (681) and gain (100) are read at the start of each run. The units of the exposure value are **not yet verified**, so the exposure control must not be used for flight.
- **Linger enabled** (`loginctl enable-linger jetson`, verified `Linger=yes`). Long runs started as systemd user units now survive a session end.

## Numbers
**Simulation soak (SITL, synthetic world, VIO error model, calculated 2.8 mm profile)**
- Nominal, 30 cases: route complete 30 of 30; EKF failsafe 0 of 30.
- Seed-1 short cases: 5 of 5 complete.
- Filter coverage of the 95 % ellipse: minimum 90.8 %, median 100 %. Mean NEES (nominal) median 1.31, range 0.79–3.34.
- Honest note: if the failsafe rate were 7 % per flight, 0 in 30 would still happen about 11 % of the time (0.93^30). So 0 of 30 is evidence that the cause was found and removed (truth-position jumps, fix S-3), not a proof. The failsafe count stays in every future run.

**Consolidation check** (one case rerun from merged dev, seed 1, heading 1.0°): route 965 ticks vs 966 before; mean NEES 1.42 vs 1.43; coverage 100 % both; filter median error 0.50 vs 0.51 m.

**OpenVINS (built-in simulator, feature points, not images; ov_eval, ATE)**
- Position RMSE 0.045 m (no alignment), 0.029 m (position+yaw alignment).
- Orientation RMSE 0.18° (no alignment), 0.15° (aligned).
- Caveat: the filter starts from ground truth, so this is not a cold-start test.

**OpenVINS (synthetic 1280×800 images, simulated 200 Hz IMU, 20 Hz camera, one CPU thread)**
- Per-frame time after initialisation: median 23.6 ms, p99 27.0 ms, max 45.9 ms. Budget 50 ms.
- Initialisation (one-time): frames before it up to 68 ms.
- Peak memory 51 MB. Estimated real-time load about 0.47 of one core.
- Not a real camera or IMU; the rotation direction used for initialisation is not checked against the true geometry.

## What is still open
- Filter uncertainty: still too wide at 50 % and 75 % removal (re-fit on real flight data).
- S-2: 18 m EKF step when fixes resume after 30 s loss (step test postponed).
- S-1b: dataflash logging stops at 352.5 s in one run (plan: a logging-health check in the runner).
- OV9281 exposure units: not verified (mains-flicker method in `docs/exposure_units.md`).
- Lens focal length: pending the operator's lens answer.
- OpenVINS: not in the pipeline. Real IMU rate, noise, camera-IMU extrinsics and time offset are all needed first (`docs/openvins_install_record.md` §3d).
- IMX477 is not connected (bench camera only).

## Next steps
1. Test-site day: own orthomosaic mapping flight, then a downward test flight with per-frame GPS, then real-footage VPS (`docs/next_phase_plan.md`).
2. IMU decision for OpenVINS: bench test with props off, receive-only, of the Cube Orange+ MAVLink IMU versus a dedicated IMU.
3. Shadow-flight hardware: NVMe, vibration-isolated mount, flight-grade Jetson power, FC UART link, rangefinder.
4. Automatic camera calibration (chart calibration as fallback).

# Previous day: 26 Nov 2026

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

## EOD Report – 27 Nov 2026

**Project:** GPS-denied visual navigation (VNAV). Simulation and synthetic work only; nothing sent to a flight controller; no configuration-lock changes; no new packages.

**Hardware:** Jetson Orin Nano Super (8 GB, 25 W, JetPack 7.2.1). OV9281 navigation camera (uncalibrated, CAM0, `/dev/video0`) used for the headless check. IMX477 not connected. No flight controller hardware involved.

**Work Completed**
- Lingering enabled (approved): `Linger=yes`; long runs now survive a session end. KB entries proposed in `docs/kb_proposals_27nov.md`, not applied.
- S-1 recorded as "fixed, monitored" with the sample-size note (0 of 30 is also what a 7 % failure rate gives about 11 % of the time).
- Soak finished: 30 nominal cases complete, 0 EKF failsafes; 5 seed-1 cases complete. Consolidated code checked against the soak.
- OpenVINS: ov_eval ATE on the built-in simulator, position RMSE 0.045 m, orientation RMSE 0.18° (feature points, not images; the filter starts from truth). Image timing on synthetic 1280×800 frames with a simulated 200 Hz IMU: post-init median 23.6 ms, p99 27.0 ms, max 45.9 ms, 51 MB peak. Hardware requirements written (`docs/openvins_install_record.md` §3d). Harness committed (c75ce5c).
- Exposure read-back for the OV9281 (681 / 100), committed earlier; units still not verified.
- Documents updated: `docs/results_summary.md`, `docs/today_summary.md`, `docs/next_phase_plan.md` (new, planning only).
- Demo-v4 dry-run from a clean clone of dev: camera headless 30 s (0 missing frames, 79.4 fps); nominal flight completed and landed (filter median 0.52 m, EKF max 2.8 m, 0 failsafes); failsafe flight (GPS_INPUT stopped at 60 s): EKF failsafe Land 8.1 s after the stop, landed and disarmed at 289 s. Tagged `demo-v4` (7b83796). `~/vnav-demo` moved to branch `demo-v4-frozen`. Tags demo-v1, v2, v3 unchanged (8827908, bc38c6e, 470329a).

**Issues / Open Items**
- S-2 (18 m EKF step on fix re-acquisition): step test postponed.
- S-1b (dataflash stops at 352.5 s in one run): logging-health check to add.
- Filter uncertainty still too wide at 50 % and 75 % removal.
- OV9281 exposure units unverified: do not use the exposure control for flight.
- Lens focal length pending the operator's answer.
- OpenVINS not in the pipeline; real IMU rate, noise, extrinsics and time offset are needed. The rotation direction used in the timing test was chosen by which sign initialised, not verified against geometry.
- The dry-run nominal flight is one more nominal run with no failsafe: count it in the S-1 tally from now on.

**Next Steps**
1. Test-site day, per `docs/next_phase_plan.md` §1: own orthomosaic mapping flight, then the downward test flight with per-frame GPS, then real-footage VPS.
2. IMU bench test for OpenVINS (props off, receive-only): Cube Orange+ MAVLink stream rate versus a dedicated IMU.
3. Run the S-2 step test and the S-1b logging-health check.
4. Operator: lens answer, power-supply label, exposure-units sweep.

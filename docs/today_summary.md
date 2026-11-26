# Today in plain language (26 Nov 2026)

Status: DRAFT. Numbers marked {TBD} are filled in when the runs finish.

## What works
- **Simulated flight, end to end.** A simulated copter takes off, flies a 1.8 km loop and lands. It gets its position only from our GPS_INPUT stream, computed from camera-like images matched to a map, and a particle filter. It is simulation only.
- **Failsafe.** When the position stream stops, the autopilot's own failsafe switches to LAND by itself, about 8 seconds after the stream stops. Fixed today: the run now ends after the vehicle is on the ground.
- **The OV9281 bench camera.** It streams grey images at about 80 frames per second with no dropped frames in 30 minutes. Our tracker runs on it, with a health flag (GOOD, LOW_TEXTURE, LOST), and it shows LOST when covered.
- **Demo.** Three scripts (nominal flight, failsafe flight, camera window), each with reports and videos.
- **Tests.** {TBD} unit tests pass.

## Key numbers (simulation, synthetic world, VIO error model, calculated 2.8 mm camera profile)
- Nominal route: {TBD} route ticks; filter error median {TBD} m; EKF error median {TBD} m.
- Solo latency reference (full rendering): frame-to-send p99 {TBD} ms; pipeline-only p99 {TBD} ms.
- Reduced-rendering runs (not for latency claims): frame-to-send p99 about 180 ms.
- Filter accuracy (repeats, mean NEES, coverage): {TBD}. The filter is **not a pass** yet. It is too wide at 50 % and 75 % removal, and the single runs did not repeat (the same nominal case gave mean NEES 2.42 once and 0.95 another time).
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
- Done: {TBD}
- Numbers: {TBD}
- Blocked or open: {TBD}
- Decisions needed from you: land or AltHold for test flights; linger for overnight runs; lens answer; Gazebo time box.
- Tomorrow: {TBD}

# Demo plan: GPS-denied visual navigation (simulation and camera bench), 15 minutes

Status: dry-runs done on 26 Nov 2026 (see "Dry-run results" at the end). Tag `demo-v1`.

## Honest framing (say this first, in one minute)
This is a simulation and bench demo. The flight is SITL physics with a synthetic world and a VIO error model, not real visual odometry. The camera is a bench OV9281, not calibrated and not on an aircraft. No flight tests have been done.

## Storyline

| Time | Part | What to say (1-2 sentences) | Exact command | What the audience should see | Length | Fallback if the live part fails |
|---|---|---|---|---|---|---|
| 0:00-1:00 | Intro | "The aircraft flies with no GPS. Camera images are matched to a satellite-style map, and the position fixes go to the autopilot's EKF." | none (slides or this page) | This plan's framing: SITL, synthetic world, VIO error model | 1 min | none |
| 1:00-8:00 | **Part 1: nominal flight, live** | "A simulated ArduCopter takes off and flies a 1.8 km loop. The only position the autopilot gets is our GPS_INPUT stream." | `demo/run_sitl_demo.sh <laptop-IP>` (no IP: no forwarding) | Telemetry on the laptop ground station (UDP 14550): climb, route, landing, disarm. Terminal shows progress every minute | about 7 min flight | `demo/fallback/01_nominal_flight_sitl_replay.mp4` and `demo/fallback/01_nominal_flight_report.md` |
| 8:00-9:30 | **Part 2: failsafe, pre-recorded** | "Now the position stream stops mid-route. The autopilot's EKF failsafe must land the aircraft by itself." | (not run live: it takes about 7 min; the run was recorded in the dry-run) | Ground station recording of the failsafe run: stream stops at 60 s after route start, EKF failsafe, automatic LAND | 1.5 min | `demo/fallback/03_stream_stop_failsafe_sitl_replay.mp4` and report (new run); older runner evidence in `demo/fallback/03_stream_stop_OLDER_RUNNER_*` |
| 9:30-11:00 | **Part 3: camera, live** | "This is the navigation camera, an OV9281, running our tracker on its live images. The health flag shows when the image has too little texture or the tracker has lost the scene." | `SECONDS_RUN=90 demo/run_camera_demo.sh` (run from the desktop terminal) | Live window: GREY image, tracks, flag (GOOD / LOW_TEXTURE / LOST), fps, processing latency, capture jitter, missing frames | 1.5 min | stills and summary: `stills/20261126_102219_track/` and `logs/20261126_102219_track/summary.json` |
| 11:00-13:00 | Evidence | "Every run writes a report with the labels, the errors and the latency counts. The filter's stated uncertainty is not yet a full pass; here is the table." | open `demo/fallback/results_summary.md` | Matrix table: nominal PASS; fix removal 25 % borderline; 50 % and 75 % too wide; short cases conservative | 2 min | `demo/fallback/results_summary.md` (this is the fallback) |
| 13:00-14:30 | Honest limits | see the section below | none | list | 1.5 min | none |
| 14:30-15:00 | Next steps | see below | none | | 0.5 min | none |

## Commands (exact)
- Nominal flight with laptop telemetry: `demo/run_sitl_demo.sh 192.168.x.y` (the laptop must listen on UDP 14550; use `demo/run_sitl_demo.sh` with no argument for no forwarding).
- Failsafe (stream stop at 60 s after route start): `demo/run_failsafe_demo.sh [laptop-IP]`.
- Camera, desktop: `SECONDS_RUN=90 demo/run_camera_demo.sh`.
- Camera, headless check: `SECONDS_RUN=30 demo/run_camera_demo.sh --headless`.

Each flight script writes `logs/closed_loop/<name>_<time>/report.md` and `sitl_replay.mp4` and prints both paths. The report takes about 4-5 minutes after landing; do not wait for it during the demo.

## Honest limits (say these)
- **Simulation only.** SITL with built-in physics (ArduCopter 4.7.3), headless. No Gazebo run yet.
- **Synthetic world.** The ground is a synthetic textured map. The satellite map and real terrain are not used.
- **VIO is an error model** (true displacement with injected scale and heading errors plus noise), not image-based visual odometry. The image VIO has a known north-axis fault that is not resolved.
- **Camera not calibrated.** The OV9281 profile is "hardware-detected, uncalibrated". No metric accuracy claims from the camera. The lens focal length is pending.
- **IMX477 not connected** (bench camera only; not detected in the current boot configuration).
- **OV9281 lens not confirmed:** the field of view (83 or 110 deg) and the focal length are pending calibration. Connector is CAM0.
- **No flight tests yet.** Nothing has been sent to a real flight controller. No propellers, no bench tests with a flight controller.
- **Filter not a full pass.** Nominal full-length passes (coverage 97.2 %, mean NEES 2.42). Fix removal 25 % misses the mean NEES limit by 0.01 (3.01). Fix removal 50 % and 75 % are too wide (coverage 100 %, mean NEES 1.00 and 0.67). Short routes pass only as "conservative" (mean NEES 1.35-1.67). The filter will be re-fitted on real flight data.
- **Latency.** Frame-to-send p99 about 185 ms in the nominal run; one send at 261 ms, above the 250 ms check. One main-loop stall of about 300 ms in the nominal run (cause not yet diagnosed). These are simulation numbers.
- **Failsafe demo** is a single run with the 2.8 mm simulated profile.

## Next steps (say these)
1. Lens focal length and calibration of the OV9281 (Phase 2 for this camera), then a recomputed envelope.
2. Real VIO on the camera (OpenVINS or a custom pipeline), replacing the error model.
3. Diagnose the main-loop stall and the 250 ms tail; then the postponed seed-1 short cases and the consolidation of the simulation code.
4. Recording flights with the operator, safety pilot and DGCA rules, after all of the above passes its gates.

## Fallback files (copies in `demo/fallback/`)
- `01_nominal_flight_sitl_replay.mp4`, `01_nominal_flight_report.md`
- `02_forced_lost_30s_OLDER_RUNNER_*` (older runner; has a 759 ms latency anomaly documented in its report)
- `03_stream_stop_failsafe_*` (new failsafe run from the dry-run); `03_stream_stop_OLDER_RUNNER_*` is the older run
- `05_camera_headless_dryrun_summary.json`
- `04_fix_removal_50pct_*`
- `results_summary.md`, `test_register.md`

## Dry-run results
Run on 26 Nov 2026, headless, nothing else running. Commit 95502a7 + demo scripts (this commit set).

| Script | Result | Evidence |
|---|---|---|
| `demo/run_sitl_demo.sh` (no IP) | PASS. Route completed (1811 route ticks), landing, disarm; 193 of 405 VPS fixes accepted; filter error median 0.75 m (p95 1.15 m); EKF error median 0.89 m (p95 2.21 m); frame-to-send p99 185 ms, max 261 ms (1 send above 250 ms); 1 stall over 300 ms. Report and video produced in about 4.5 min after landing | `logs/closed_loop/demo_nominal_112307/`; `demo/fallback/01_*` |
| `demo/run_failsafe_demo.sh` (no IP) | PASS for the failsafe. GPS_INPUT stream stopped at 159.8 s (60 s after route start at 99.7 s); EKF "Failsafe: changed to Land Mode" at 167.8 s (8 s after the stop); disarm on the ground at 289 s. Report and video produced. Known issue: the runner's stop reason is `timeout` (its 480 s wall-clock limit): after a failsafe landing it stays in the route phase and does not end on disarm. The EKF error grows to a median of 27 m after the stream stops (no position aiding), while the filter stays at 0.75 m median (its own estimate, not the EKF's) | `logs/closed_loop/demo_failsafe_113519/`; `demo/fallback/03_stream_stop_failsafe_*` |
| `demo/run_camera_demo.sh --headless` (30 s) | PASS. 2385 frames, 0 estimated missing, loop 79.4 fps, 39.7 Hz tracking, GOOD 89 %, processing p50 10.3 ms and p99 24.9 ms, capture jitter p99 13.9 ms (max 17.5 ms) in this run; the earlier 30 s run had p99 about 3 ms. Jitter is measured against the kernel timestamp; absolute latency is not available (driver time base offset) | `demo/fallback/05_camera_headless_dryrun_summary.json` |

Not run live in this dry-run: the on-screen window (`--show`), which needs the Jetson desktop. Run it from the desktop terminal before the demo and check the window once.
Laptop forwarding (`run_sitl_demo.sh <laptop-IP>`) was not tested: no laptop IP was given. Test it once with the laptop on the same network before the demo (the MAVProxy log in the run folder shows the output lines).


## Demo-v2 re-run (26 Nov 2026, after the fixes, nothing else running)

| Script | Result | Evidence |
|---|---|---|
| `demo/run_sitl_demo.sh` (no IP) | PASS: route 1811 ticks, landing and disarm; EKF max 3.0 m; frame-to-send p99 197 ms, max 244 ms; report and video | logs/closed_loop/demo_nominal_133817/; demo/fallback/01_nominal_flight_*_final.* |
| `demo/run_failsafe_demo.sh` (no IP) | PASS: stream stop 159.8 s; EKF LAND 168.0 s (8.2 s later); disarm 294.9 s; stop_reason disarmed_in_route (no timeout); report and video | logs/closed_loop/demo_failsafe_135019/; demo/fallback/03_stream_stop_failsafe_*_final.* |
| `demo/run_camera_demo.sh --headless` (30 s) | PASS: 2385 frames, 0 missing, GOOD 98 % | logs/20261126_132345_track/ |

Known for the demo: a nominal flight can, rarely, trigger an EKF failsafe LAND and then hover in LAND (SAFETY S-1, 1 in 14 nominal-type runs). The forced-LOST demo shows an 18 m EKF jump when fixes resume (SAFETY S-2). Say these openly if they happen.
Fallback set (demo/fallback): 00 solo reference (full rendering), 01 nominal, 02 forced LOST (new run), 03 failsafe (new run), 04 50 % fix removal, results_summary.md, test_register.md.

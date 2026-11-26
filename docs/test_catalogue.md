# Test catalogue (sweep of 26 Nov 2026, branch dev)

Every test has an ID, a module, what it checks, how it runs and its pass criterion. Results and evidence go in `docs/health_board.md`.
Labels: SYNTHETIC / SITL / VIO ERROR MODEL / uncalibrated apply to every simulation result.

Modules: A map package · B calibration tools · C VIO · D VPS · E particle filter · F MAVLink / GPS_INPUT · G health monitor and coast limits · H camera profiles and envelope · I infrastructure (capture, logging, reports, launchers, locks).

## R. Rule for every filter verdict (new, 26 Nov 2026)

- **R-1 Repeatability.** A single simulation run cannot decide PASS or FAIL for the filter. The same nominal case (seed 0, same flags) gave mean NEES 2.42 (coverage 97.2 %) in one run and 0.95 (coverage 100 %) in another. Every filter verdict made from one run is labelled "single run, not repeatable".
- **Judging a filter case:** 3 repeats of each case (nominal, drop 25 %, drop 50 %, drop 75 %). The verdict uses the mean and the spread (min to max) of coverage and mean NEES across the repeats. Coverage 90-99 % and mean NEES 1.5-3 must hold for the mean; a spread of the mean NEES wider than about 1.0 is reported as "not repeatable" even if the mean passes.
- **Reports:** during the sweep only summary.json and raw logs are kept (`~/vnav/sweep/SKIP_REPORTS` present); reports and videos are generated afterwards in one batch.

## U. Unit tests (`python3 -I -m unittest discover -s tests -t .`)

| ID | Module | File | Checks | Pass criterion |
|---|---|---|---|---|
| U-A1 | A | test_map.py | tiles cover the raster exactly; metadata fields; checksums detect tampering; pixel to WGS84 round trip; matchability textured vs blank | all 5 pass |
| U-B1 | B | test_calib.py | board geometry; printable PNG exact physical size; detection vs ground truth; detection rate; focal recovery within 1 %; fit and held-out errors; YAML complete; envelope formulas; bench criteria logic | all 9 pass |
| U-C1 | C | test_vio_axes.py | east and north moves increase E and N; scale within 2 %; attitude changes (1.5-2 deg; 8-10 deg swings) do not leak into E | all 4 pass |
| U-C2 | C | test_vio_closedloop_path.py | heading sweep north then east; tilt creates no motion; tilt moves the ground point in the right direction | all 3 pass |
| U-C3 | C | test_tracker.py | flags GOOD/LOW/LOST; uniform image gives LOST; static texture GOOD and accurate; known translation tracked; track age bounded; static mask; fixed patch removed; digest deterministic | all 8 pass |
| U-D1 | D | test_vps? (none) | VPS localisation has no dedicated unit test | NOT IMPLEMENTED as unit test (covered by S-matrix and vps evaluation scripts) |
| U-E1 | E | test_pf.py | interpolation and bounds; fix shifted to now with VIO motion; stale fix rejected; convergence; outlier gated; coasting grows uncertainty; resampling keeps mean | all 7 pass |
| U-E2 | E | test_pf_v4.py | floor raises spread to measured error; floor does not shrink wide spread; coast spread grows with max speed | all 3 pass |
| U-F1 | F | test_health_mavlink_vio.py | GPS_INPUT: GOOD fix with honest accuracy; DEGRADED larger accuracy; LOST sends no fix; companion down; VIO east/north axes | all pass |
| U-G1 | G | test_health_mavlink_vio.py | health states: GOOD, DEGRADED by sigma and by VPS envelope, LOST on VIO failure, UNRECOVERED after 30 s, LOST on large sigma or multimodal, COMPANION_DOWN | all pass |
| U-G2 | G | test_coast_limits.py | no coast when fix or VIO; DEGRADED at 5 s and LOST at 20 s; distance bound before time when fast; never improves a worse state | all 4 pass |
| U-H1 | H | test_profile.py | active profile loads; nominal focal length matches formula; ID mismatch raises; static mask empty / scaled | all 5 pass |
| U-H2 | H | test_ov9281_profiles.py | FOV-based focal lengths; bands match the MoP table for both resolutions | all 2 pass |
| U-I1 | I | test_capture_backend.py | V4L2 struct layout matches kernel (64-bit); ioctl numbers; unknown backend refused | all 3 pass |
| U-I2 | I | test_opencv_build.py | cv2 has GStreamer YES; cv2 not from venv pip | both pass |
| U-A2 | A | test_geo.py | WGS84/ENU conversions (module geo, used by map and runner) | all 10 pass |

## S. Simulation (SITL, one instance each; `scripts/run_instance.sh`; PASS criteria from docs/results_summary.md)

| ID | Module(s) | Case | Pass criterion |
|---|---|---|---|
| S-1 | C D E F G | sw_nominal (full route, landing) | route completed; landing and disarm; filter coverage 90-99 % and mean NEES 1.5-3 (full length); frame-to-send max < 250 ms; 0 stalls |
| S-2 | F G | sw_failsafe (GPS_INPUT stops at 60 s after route start) | EKF failsafe to LAND within 15 s of the stop; disarm on the ground; report and video produced; stop_reason completed (not timeout) |
| S-3 | E G | sw_forced_lost (LOST 30 s from 20 s after route start) | health LOST during the window; recovery to a fix after the window; EKF no jump above 2.5 m per tick |
| S-4 | E | sw_drop25 | 90-99 % coverage and mean NEES 1.5-3 (full length) |
| S-5 | E | sw_drop50 | as S-4 (expected: too wide, FAIL is the known result) |
| S-6 | E | sw_drop75 | as S-4 (expected: too wide) |
| S-7..S-11 | E | sw_h0.5_s1.5, sw_h1.0_s1.5, sw_h2.0_s1.5, sw_h1.0_s0.5, sw_h1.0_s3.0 (seed 0, short) | coverage 90-100 % and mean NEES 1.3-1.7 (conservative accepted) |
| S-12..S-16 | E | sw_seed1_* (same five cases, seed 1) | as S-7..S-11 |

## C. Camera (OV9281, V4L2; run only when no simulation is running)

| ID | Module | Check | Pass criterion |
|---|---|---|---|
| C-1 | I, C | 60 s timing (4800 frames, `v4l2-ctl --verbose`, MoP Appendix A) | 0 missing sequence numbers; interval 12.5 ms +/- 0.1 |
| C-2 | I, C | 30 s tracking, headless (`track_view.py --profile OV9281_hw_lens_pending`) | 0 estimated missing frames; GOOD share reported (no fixed target); processing p99 reported |
| C-3 | I | Argus capture of the IMX477 (`probe_argus_gray.py` / `nvarguscamerasrc sensor-id=0`) | one frame delivered (**expected FAIL: IMX477 not connected**; recorded, not a regression) |

## D. Demo scripts (`demo/`, headless, no laptop IP; each run after the simulation lanes)

| ID | Script | Pass criterion |
|---|---|---|
| D-1 | demo/run_sitl_demo.sh | route, landing, report and video (same as S-1 path) |
| D-2 | demo/run_failsafe_demo.sh | LAND within 15 s of the stop; report and video |
| D-3 | demo/run_camera_demo.sh --headless (SECONDS_RUN=30) | runs to the end; 0 missing frames (same as C-2) |

## O. Operator (NEEDS OPERATOR; not run by the sweep)

| ID | Item | Why it needs the operator |
|---|---|---|
| O-1 | On-screen camera window (`demo/run_camera_demo.sh`) | needs the Jetson desktop |
| O-2 | Laptop telemetry forwarding (`demo/run_sitl_demo.sh <laptop-IP>`) | needs the laptop on the network |
| O-3 | Printed calibration board, scale check and calibration run (`scripts/calib_capture.py`, `calib_run.py`) | needs the printed A3 board and physical capture |
| O-4 | Operator batch (wall and polythene runs, paper defocus, slide test, power-supply label) | physical |
| O-5 | Lens focal length and field of view of the OV9281 | pending from the operator; calibration will measure it |
| O-6 | Land vs AltHold for test flights with a safety pilot | operator decision (FS_EKF_ACTION stays 1) |

## N. Not implemented (do not build now; recorded for the health board)

| ID | Item | Plan reference |
|---|---|---|
| N-1 | Honest simulation (map vs view differences, boresight, AGL error, timestamp jitter, look-alike map) | status.md Part 3 |
| N-2 | Look-alike periodic map through the full filter (wrong-fix rejection) | status.md Part 3 |
| N-3 | Short-loss recovery test (force LOST shorter than the EKF failsafe, re-anchoring) | status.md Part 4 |
| N-4 | Source switching with RC option 90 (EKF_SOURCE_SET) | status.md Part 4 |
| N-5 | Gazebo closed loop on the physics world | status.md Part 5 |

## I. Infrastructure

| ID | Item | Check | Pass criterion |
|---|---|---|---|
| I-1 | Port and case locks (`scripts/case_lock.sh`) | refuses a busy port; releases stale locks | tested by hand (26 Nov); re-check in sweep: the instance lock refuses a second use |
| I-2 | Report and video generator (`scripts/make_run_report.py`) | report.md and sitl_replay.mp4 produced for each sim run | both files exist and the video decodes |
| I-3 | Launchers (`scripts/launch_unit.sh`, `demo/lib_flight.sh`, `scripts/run_instance.sh`) | units start, stop only their own processes | all sim runs in the sweep |
| I-4 | Logging (stall_log, ticks, sends, summary.json) | files complete for every run | summary.json present and parsed for every run |

# Test register (SITL, Gazebo and simulation)

Labels used everywhere: **SITL** (ArduCopter 4.7.3, built-in physics or JSON model), **synthetic world** (procedural
ground texture), **calculated profile** (OV9281 2.8 mm from f_mm / 0.003 mm), **VIO error model** (SIM truth
displacement plus stated errors, NOT image-based VIO) or **image VIO** (vnav_vio). Nothing here was sent to a real flight controller.
"Commit" is the commit the code was in when the run was made; "n/a" = run made before the register existed.

| ID | Date (2026) | Commit | What was tested | Configuration | Pass criteria | Result | Key numbers | Evidence |
|---|---|---|---|---|---|---|---|---|
| T001 | 23 Nov | 2724c67 | Gazebo install dry-run (no install) | Jetty on noble, apt -s | Second MoP check prints nothing; package count recorded | **PASS** | 357 packages; 136 MB download; 806 MB installed | docs/gazebo_dry_run.md |
| T002 | 23 Nov | 4819f53 | Gazebo install of the exact approved list | apt install --no-install-recommends, no upgrades | Holds unchanged; kernel unchanged; cv2 GStreamer YES; Argus mode 2 capture; disk > 8 GB | **PASS** | 357 installed; 68 holds; 17-18 GB free; 60-frame Argus capture OK | docs/status.md 5R; stills/post_gazebo_059.jpg |
| T003 | 23 Nov | 4819f53 | Gazebo smoke test MoP 11.2 (headless gz sim -s, sim_vehicle JSON, takeoff 5) | iris_runway, gazebo-iris JSON | Takeoff to about 5 m and hold; arming checks on | **PASS** | 5.0 m held 45 s; land and disarm at 0.0 m; RAM 3500/7547 MB; SoC 48-49 C; board about 6 W | logs/gz_mavproxy_takeoff.log; logs/gz_tegrastats_hover.txt |
| T004 | 24 Nov | 7b2ca40 (+ uncommitted telemetry recorder) | Gazebo smoke test, telemetry recorded (MAVProxy launcher, UDP forward) | same as T003 | Mode 4 and armed seen; altitude 5 m held in recording | **PASS** (telemetry only) | 960 rows: all at 4.9-5.1 m; mode 4, armed | logs/gazebo/smoke_rec3/report.md |
| T005 | 23 Nov | n/a | Closed-loop nominal, first attempt | SITL, image VIO (EKF attitude) | Route flown; filter error bounded | **FAIL** | VPS 0 accepted; filter 227 m median; route not flown; timeout | logs/closed_loop/nominal/ |
| T006 | 23 Nov | n/a | Climb diagnostics: 9 runs (climb_dbg, _dbg2, _dbg3, _frames, _imu, _int, _prop, _truthatt, climb_v2) | SITL, image VIO, various attitude sources | Track the truth during climb | **FAIL** (diagnostic) | north motion wrong on the climb; led to the sign fix (T010) and error model | logs/closed_loop/climb_*/ |
| T007 | 23 Nov | n/a | Arm check with the early home-point setup | SITL, GPS_INPUT only | Arm accepted | **FAIL** (historic) | arm refused 6 times (home point not set) | logs/closed_loop/nominal_vv/ |
| T008 | 24 Nov | 8bae4f4 | Nominal route with the 1.8 km loop, landing included (first labelled run) | SITL, VIO ERROR MODEL, calculated 2.8 mm profile | 1 km route; EKF and filter errors; latency < 250 ms; 2-sigma coverage >= 90 % (MoP 9.2) | **PARTIAL**: route PASS, landing not completed (90 s limit), 2-sigma FAIL | route 1860 ticks; filter median 3.8 m, p95 7.3 m; EKF median 5.1 m, p95 8.1 m; 2-sigma coverage 59 %; latency median 84 ms, p99 157 ms, max 179 ms; 198 of 198 VPS in envelope | logs/closed_loop/nominal_model/report.md; sitl_replay.mp4 |
| T009 | 24 Nov | 7b2ca40 | Full unit suite | Python venv, system OpenCV | All pass | **PASS** | 61 tests | git log |
| T010 | 23-24 Nov | 8bae4f4 | VIO axis tests (4) and closed-loop mapping tests (3) | synthetic renders, calculated 2.8 mm | East/north within 2 %; attitude swings within 2 %; heading sweep; tilt ground point direction | **PASS** | heading sweep 0/90/180/270 deg; ground-point direction for pitch and roll | tests/test_vio_axes.py; tests/test_vio_closedloop_path.py |
| T011 | 24 Nov | 7b2ca40 | MAVProxy `mode GUIDED` by name | SITL, mavproxy_vnav.py launcher | ACCEPTED, mode GUIDED | **PASS** | cause: pymavlink default FIXED_WING type; numeric mode worked | logs/mavproxy_fixed_mode.log |
| T012 | 24 Nov | 7b2ca40 | OpenCV build (GStreamer YES, not from venv) | venv | Both checks pass | **PASS** | cv2 4.8.0, GStreamer YES | tests/test_opencv_build.py |
| T013 | 24 Nov | 7ff58ae | Parameters read back after restart | SITL | GPS1_DELAY_MS = measured median; WP_SPD | **PASS** | GPS1_DELAY_MS 85.0; WP_SPD 1000.0 | logs/closed_loop/nominal_model (params.json not written by this run) |

Open tests (not run yet): failsafes (25/50/75 % fix removal, forced LOST, stream stop), source switching with RC option 90,
landing re-run with the 180 s limit, honest simulation (Part 4), image VIO climb test (Part 5).

# Health board (branch dev, sweep started 26 Nov 2026 11:58)

Result labels: PASS · FAIL · PARTIAL · NOT IMPLEMENTED · NEEDS OPERATOR · PENDING (sweep running).
Every simulation result is SITL, SYNTHETIC world, VIO ERROR MODEL (not image VIO), calculated 2.8 mm profile for the sims; the camera is OV9281, uncalibrated.
Test definitions: `docs/test_catalogue.md`. Root causes: `docs/health_board_rootcause_draft.md` (on branch fix-prep).

## Step 1 results (sweep)

| ID | Module | Test | Result | Key numbers | Evidence |
|---|---|---|---|---|---|
| U-all | A-I | Full unit suite (76 tests) | PASS | 76 OK, 20 s | logs/sweep_unit_suite.log |
| S-1 | C D E F G | sw_nominal (full route) | PENDING | | logs/closed_loop/sw_nominal/ |
| S-2 | F G | sw_failsafe (stream stop 60 s) | PENDING | | logs/closed_loop/sw_failsafe/ |
| S-3 | E G | sw_forced_lost (30 s) | PENDING | | logs/closed_loop/sw_forced_lost/ |
| S-4 | E | sw_drop25 | PENDING | | logs/closed_loop/sw_drop25/ |
| S-5 | E | sw_drop50 | PENDING | | logs/closed_loop/sw_drop50/ |
| S-6 | E | sw_drop75 | PENDING | | logs/closed_loop/sw_drop75/ |
| S-7..11 | E | sw_h0.5_s1.5, sw_h1.0_s1.5, sw_h2.0_s1.5, sw_h1.0_s0.5, sw_h1.0_s3.0 (seed 0) | PENDING | | logs/closed_loop/sw_h*/ |
| S-12..16 | E | sw_seed1_* (seed 1) | PENDING | | logs/closed_loop/sw_seed1_*/ |
| C-1 | I, C | OV9281 60 s timing | PENDING (after the sims) | | |
| C-2 | I, C | OV9281 30 s tracking, headless | PENDING (after the sims) | | |
| C-3 | I | IMX477 Argus frame | FAIL (expected: IMX477 not connected) | "No cameras available" | logs/ov9281_bringup/ |
| D-1 | demo | run_sitl_demo.sh (dry-run, 26 Nov) | PASS (earlier, demo-v1) | route completed, landing, report and video | logs/closed_loop/demo_nominal_112307/ |
| D-2 | demo | run_failsafe_demo.sh (dry-run, 26 Nov) | PARTIAL | LAND 8 s after stream stop; stop_reason "timeout" (H-2) | logs/closed_loop/demo_failsafe_113519/ |
| D-3 | demo | run_camera_demo.sh --headless 30 s | PASS (earlier, demo-v1) | 0 missing frames; GOOD 89 % | logs/20261126_115016_track/ |
| N-1..5 | — | Not implemented (honest sim, look-alike map, short-loss, source switching, Gazebo) | NOT IMPLEMENTED | specs: docs/not_implemented_specs.md | |
| O-1..21 | — | Operator items (window, laptop forwarding, calibration board, batch, decisions) | NEEDS OPERATOR | docs/operator_checklist.md | |
| I-2 | I | Report and video generator (per run) | PASS (checked per run; all demo and sweep runs) | | |
| I-3 | I | Launchers and locks (run_instance.sh, lib_flight.sh, launch_unit.sh) | PASS (batch test 26 Nov, one exit-134 defect) | | logs/closed_loop/dummy_par_inst0,1 |

## SAFETY S-1: EKF failsafe LAND in a nominal run, and no landing afterwards (found 26 Nov 12:57)

- Run: rep1_nominal (reduced rendering, 3 parallel, seed 0). 1 of 11 nominal-type runs (sw_nominal, v7_nominal, demo nominal, rep2/rep3 and the drop runs: none).
- Sequence: t = 196-208 s the EKF position lags the filter (which stays within 0.1 m of truth) and the EKF error grows 0.3 m to 12 m in 12 s, on a leg of 8-10 m/s. At 206 s "GPS Glitch or Compass error"; 208.3 s "EKF variance", "EKF Failsafe: changed to Land Mode". The failsafe cleared at 209.6 s, but the vehicle stayed in LAND mode, hovered at 16-29 m AGL for about 270 s, and the run ended as "timeout" (480 s).
- Checked in code (26 Nov, 12:58): the sent velocity is the 5-tick mean of the model displacement (sitl/closed_loop_v7.py lines 393-395). At 8-10 m/s it is within about 0.2 m/s of truth, so the velocity arithmetic does NOT explain a 12 m lag. Cause still open. Next step: log the sent velocity and the EKF velocity for every tick of a repeat, and look at the EKF's own innovation log (dataflash) for 196-209 s.
- Second question, not explained: why the vehicle does not complete LAND after the failsafe cleared. Not investigated.
- Severity: SAFETY. Impact on the demo: the nominal demo can, rarely, trigger a failsafe LAND and then hover; the acceptance script must say so.
- Files: sitl/closed_loop_v7.py (velocity into GPS_INPUT, vel_hist); src/vnav_mavlink.py (velocity fields); the run's dataflash.BIN (EKF innovations).
- Depends on: a log of sent velocity against truth (new log field), then the fix.

## H-0: two SITL flights in parallel are not valid for full-length cases (found 26 Nov 12:11)

| run (2 instances in parallel) | stop_reason | route ticks (solo: 1826 / 1833) | pipeline p99 ms (solo: 139 / 134) | frame-to-send max ms | EKF max m | sends >250 (render / pipeline) |
|---|---|---|---|---|---|---|
| sw_nominal | timeout (480 s wall limit) | 3338 | 220 | 409 | 83.2 | 178 / 7 |
| sw_drop25 | timeout | 3362 | 223 | 464 | 111.3 | 188 / 16 |

Cause: the runner's tick loop runs in wall-clock time with a 480 s limit. With two flights on 6 cores (load 14) every tick is slower, so the route cannot finish in time. These runs are discarded: moved to `logs/closed_loop_invalid_parallel/`. The sweep was restarted as one serial lane on instance 0. Parallel batches are allowed only for short routes and must not be used for the full-length cases.

## F-1: filter verdicts are not repeatable from single runs (found 26 Nov 12:25)

| run | mean NEES | coverage % | filter median m | EKF median m |
|---|---|---|---|---|
| v7_nominal (earlier, same flags and seed) | 2.42 | 97.2 | 0.87 | 1.06 |
| sw_nominal (serial sweep) | 0.95 | 100.0 | 0.49 | 0.94 |

Cause (hypothesis): the runner's VPS and tracker work run in threads with wall-clock timing, so the fix timing and the tick order vary between runs even with the same seed. Consequence: every filter PASS/FAIL so far is a single-run verdict. New rule R-1 (test catalogue): 3 repeats per case, judged on mean and spread.

## Known items (from the brief)

| ID | Module | Item | Result | Key numbers | Triage |
|---|---|---|---|---|---|
| H-1 | G / I | v7 main-loop stall (~300 ms) | FIXED on fix-prep (commit H-1), test passes | all 11 stall events were end-of-run file writes (dataflash copy, sends file, fsync); none in the flight loop; one in-loop 323 ms event (killed session, unexplained) | HOUSEKEEPING |
| H-2 | F / sim | Failsafe run ends as "timeout" | FIXED on fix-prep (commit H-2), test passes | route phase did not end on disarm; ends now after 5 s disarmed | DEMO |
| H-3 | I | Exit code 134 at shutdown | OPEN (hypothesis) | 1 of 3 runs; outputs complete; native thread destroyed while joinable | HOUSEKEEPING |
| H-4 | D / sim | Frame-to-send above 250 ms | LABELLED (metric honesty) | with render: 0-3 sends per run; pipeline-only: 0 in all v7 runs; render up to 79 ms per tick | ACCURACY |
| H-5 | E | Filter too wide at 50 / 75 % removal | OPEN (decided: re-fit on real data) | coverage 100 %; mean NEES 1.00 / 0.67; spread grows with fix age (0.8 → 1.5 m) | ACCURACY |
| H-6 | E | 25 % removal, mean NEES 0.01 over the limit | OPEN (decided) | mean NEES 3.01 vs limit 3.0 | ACCURACY |
| H-7 | A-H | Lens focal length pending | OPEN (needs calibration) | profile OV9281_hw_lens_pending, intrinsics null | ACCURACY (operator) |
| B-1 | B | calib_capture used the Argus path only | FIXED (partial) on fix-prep, test passes; exposure units still open | | DEMO (blocks calibration) |
| B-2 | B / H | focus_check.py is Argus-only | OPEN | replaced by scripts/ov9281_sharpness.py | DEMO (blocks focusing) |
| H-8 | I | Stop_reason label and summary for demo runs | see H-2 | | HOUSEKEEPING |
| H-9 | F | GPS_INPUT: 2.9 m EKF jump per tick in the nominal demo run (max) | OPEN (check against limit) | 2.9 m (nominal demo), 2.2 m (v7_nominal) | SAFETY? needs the limit from N-3 |
| H-10 | G | Stall log: one truncated line seen in an earlier run | OPEN (not reproduced in this sweep yet) | json unterminated line in one stall_log | HOUSEKEEPING |

## Step 2: triage (grouped by module; severity: SAFETY, DEMO, ACCURACY, HOUSEKEEPING)

Populated after the sweep results are in. Current list (provisional):

- **SAFETY:** none found so far. The EKF failsafe LAND works in sim (S-2 and D-2). Still to check: the EKF jump limit (H-9) and the forced-LOST behaviour (S-3).
- **DEMO:** H-2 (fixed), B-1 (fixed, partial), B-2 (open: focusing tool for the OV9281).
- **ACCURACY:** H-4 (labelled), H-5 and H-6 (filter width, decided not to tune), H-7 (lens pending).
- **HOUSEKEEPING:** H-1 (fixed), H-3 (exit 134), H-8, H-10.

## Operator checklist
See docs/operator_checklist.md.

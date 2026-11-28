# Health board: before vs after (26 Nov 2026, branch dev, demo-v2 candidate)

Result labels: PASS · FAIL · PARTIAL · NOT IMPLEMENTED · NEEDS OPERATOR.
Every simulation result is SITL, SYNTHETIC world, VIO ERROR MODEL (not image VIO), calculated 2.8 mm profile. Reduced-rendering runs are NOT for latency claims. The camera is OV9281, uncalibrated, lens focal length pending.

**Filter rule (R-1, docs/test_catalogue.md):** a single run does not decide the filter. Filter verdicts use 3 repeats: mean and spread of coverage and NEES. Today's fixes do not change the filter, so the repeat verdicts from the sweep stand as the filter verdict.

## 1. Unit suite and infrastructure

| ID | Module | Test | Before (26 Nov, morning) | After (dev, 13:30) | Evidence |
|---|---|---|---|---|---|
| U-all | A-I | full unit suite | PASS, 76 | PASS, 86 (adds stall watch, route disarm, render on demand, end at route end, calibration helper) | logs/sweep/unit_dev_after_ff.log |
| I-1 | I | port and instance locks | PASS (by hand) | PASS (3 workers on instances 0-2, no clash) | logs/sweep/red_w*.log |
| I-2 | I | report and video generator | PASS (per run) | PASS for the 22 runs of today (reports); videos for the 5 fallback runs | logs/sweep/reports_batch.log |
| I-3 | I | launchers (run_instance, lib_flight, launch_unit) | PASS (batch test, one exit-134 defect) | PASS (all sweep, regression and reference runs; exit 134 still open) | logs/closed_loop/dummy_par_inst0,1 |
| I-4 | I | logging (summary.json, stall log, ticks) | PASS | PASS; one stall-log line truncated in an earlier run (not reproduced) | |
| I-5 | I | Argus capture of the IMX477 | FAIL (not connected) | FAIL (expected, not connected) | logs/ov9281_bringup/ |

## 2. Camera (OV9281, V4L2, kernel timestamps)

| ID | Module | Test | Before | After | Evidence |
|---|---|---|---|---|---|
| C-1 | I, C | 60 s timing (4800 frames) | PASS: 0 missing, 12.514 ms, 79.91 fps | PASS: 0 missing, 12.514 ms, 79.91 fps (13:30) | logs/sweep/camera_timing_60s.txt |
| C-2 | I, C | 30 s tracking, headless | PASS: 2385 frames, 0 missing, GOOD 89 % | PASS: 2385 frames, 0 missing, GOOD 98 %, proc p50 10.6 / p99 24.1 ms, capture jitter p99 13.4 ms | logs/20261126_132345_track/ |
| C-4 | B | calibration capture on the profile path (B-1) | FAIL: Argus only | PASS (helper test); exposure units still unverified (partial) | tests/test_calib_controls.py |
| C-5 | B, H | focus check tool (B-2) | FAIL: Argus only | PARTIAL: scripts/ov9281_sharpness.py replaces it; focus_check.py not yet fixed | docs/calibration_ov9281.md |

## 3. Simulation: flight and failsafe

| ID | Module | Test | Before | After | Evidence |
|---|---|---|---|---|---|
| S-1 | C D E F G | nominal, full route and landing (solo, full rendering) | PASS (route 1815, landing) | PASS: solo reference ref_solo_full, route 1809, landing; frame-to-send p99 201 ms, max 251 ms | logs/closed_loop/ref_solo_full/ |
| S-1r | E F | nominal repeats, reduced rendering (rep1, rep2, rep3) | not run before | rep2 and rep3 route complete; rep1 hit an EKF failsafe (see S-1 safety) | logs/closed_loop/rep*_nominal/ |
| S-2 | F G | failsafe: GPS_INPUT stops at 60 s | PARTIAL: LAND 8 s after stop, stop_reason "timeout" (480 s) | PASS: LAND 8.1 s after stop, disarm on the ground, stop_reason disarmed_in_route (H-2) | logs/closed_loop/reg_failsafe/ |
| S-3 | E G | forced LOST 30 s | FAIL: timeout after 3768 route ticks (sweep case, before H-2) | PARTIAL: EKF failsafe LAND as expected (loss > 8 s), disarm, disarmed_in_route; but EKF jumps 18.2 m in one tick when fixes resume (S-2) | logs/closed_loop/reg_forced_lost/ |
| S-4 | F | EKF jump limit 2.5 m per tick (proposed rule) | not tested | FAIL in forced-LOST re-acquisition (18.2 m); 2.85 m in nominal and failsafe runs | ticks.jsonl of the regression runs |

## 4. Simulation: filter (repeats, judged on mean and spread, R-1)

Coverage is 100 % in every reduced repeat, so the spread is too wide in all cases. Mean NEES per repeat: nominal 0.50 / 1.19 / 2.00; drop 25 % 0.90 / 0.90 / 2.01; drop 50 % 1.19 / 0.76 / 0.84; drop 75 % 0.65 / 0.58 / 0.67.

| ID | Case | Before (single run, not repeatable) | After (3 repeats, reduced rendering) | Verdict today |
|---|---|---|---|---|
| F-n | nominal, full length | PASS in the matrix (coverage 97.2 %, mean NEES 2.42); serial solo run: mean NEES 0.95, coverage 100 % | mean 1.23, range 0.50-2.00; regression run after fixes: mean NEES 1.08, coverage 100 % | FAIL: not repeatable, too wide in 2 of 3 |
| F-25 | fix removal 25 % | FAIL borderline (mean NEES 3.01) | mean 1.27, range 0.90-2.01, coverage 100 % | FAIL: too wide |
| F-50 | fix removal 50 % | FAIL: too wide (single run) | mean 0.93, range 0.76-1.19, coverage 100 % | FAIL: too wide |
| F-75 | fix removal 75 % | FAIL: too wide (single run) | mean 0.63, range 0.58-0.67, coverage 100 % | FAIL: too wide (repeatable but over-wide) |
| F-s0 | short routes, seed 0 (5 cases, single run each) | PASS (conservative), single runs | mean NEES 1.16 (h0.5), 1.46 (h1.0 s1.5), 1.31 (h2.0), 1.45 (h1.0 s0.5), 1.47 (h1.0 s3.0); coverage 100 % (99.8 % for s0.5); single runs, not repeated | Four PASS (conservative), not repeatable; h0.5 below 1.3 (too wide) |
| F-s1 | short routes, seed 1 | not run (postponed) | not run | NOT RUN |

Under R-1 no filter case has a repeat-based PASS today. The fixes do not change the filter.

## 5. Latency

| ID | Item | Before | After | Note |
|---|---|---|---|---|
| L-1 | frame-to-send, solo full rendering | p99 184 ms, max 257 ms (one serial sample) | p99 201 ms, max 251 ms (ref_solo_full) | solo reference is the latency number |
| L-2 | pipeline-only (render removed), solo | p99 144 ms | p99 150 ms, max 212 ms, 0 sends above 250 ms | |
| L-3 | reduced rendering, 3 in parallel | not run | p99 162-206 ms; route completed in all runs | NOT for latency claims |
| L-4 | sends above 250 ms with render | 1 (nominal) | 2 (solo reference), 0 pipeline-only | |

## 6. Known items from the brief

| ID | Item | Before | After | Triage |
|---|---|---|---|---|
| H-1 | v7 main-loop stall (~300 ms) | 11 stall events, all in end-of-run file writes (dataflash copy, sends file, fsync) | FIXED on dev: watchdog stopped before end-of-run writes (test_stall_watch). Solo reference still logs 1 stall event: to be re-checked | HOUSEKEEPING |
| H-2 | failsafe runs end as "timeout" | stop_reason timeout after 480 s | FIXED: disarmed_in_route after 5 s disarmed (test_route_disarm); verified in the regression | DEMO |
| H-3 | exit code 134 at shutdown | 1 of 3 parallel runs; outputs complete | OPEN (native thread at exit, hypothesis) | HOUSEKEEPING |
| H-4 | frame-to-send above 250 ms | render cost inside the tick (up to 112 ms) | LABELLED: pipeline-only is the honest number | ACCURACY |
| H-5 | filter too wide at 50 / 75 % | single runs | repeats: too wide in every case (section 4) | ACCURACY (re-fit on real data) |
| H-6 | 25 % removal, 0.01 over | 3.01 (single run) | repeats: mean 0.90-2.01, too wide | ACCURACY |
| H-7 | lens focal length pending | pending | pending (operator; calibration) | ACCURACY (operator) |
| H-8 | parallel full-length flights invalid | not known before | 2 flights in parallel time out (route not complete); 3 with reduced rendering complete | HOUSEKEEPING (rule written) |
| F-1 | filter verdicts not repeatable | not known before | same nominal case: mean NEES 2.42 and 0.95; repeats 0.50-2.00 | ACCURACY (rule R-1) |

## 7. Safety findings (open)

| ID | Finding | Evidence | Status |
|---|---|---|---|
| S-1 | EKF failsafe LAND in a nominal repeat (rep1): the EKF lagged the filter up to 12 m in 12 s; LAND for about 270 s; the vehicle hovered at 16-29 m; run ended by timeout | logs/closed_loop/rep1_nominal/ | OPEN. The velocity arithmetic was checked and does not explain the lag. 1 of 14 nominal-type runs. Next: log sent versus EKF velocity; read the dataflash innovations |
| S-2 | EKF position jump of 18.2 m in one tick when GPS fixes resume after a 30 s forced LOST | logs/closed_loop/reg_forced_lost/ticks.jsonl (t = 150.0 s) | OPEN. The EKF re-anchors after 30 s of dead reckoning. Needs a limit (no unannounced jumps) and a re-acquisition rule, or a shorter loss |

## 8. Demo (demo-v1 scripts)

| ID | Script | Before (demo-v1 dry-run) | After (demo-v2) |
|---|---|---|---|
| D-1 | demo/run_sitl_demo.sh (no IP) | PASS (route, landing, report, video) | PASS (13:38 re-run): route completed 1811 ticks, landing and disarm; EKF max 3.0 m; frame-to-send p99 197 ms, max 244 ms; report and video written (logs/closed_loop/demo_nominal_133817/) |
| D-2 | demo/run_failsafe_demo.sh (no IP) | PARTIAL (LAND, but stop_reason timeout) | PASS (13:50 re-run): stream stop 159.8 s, EKF LAND 168.0 s (8.2 s), disarm 294.9 s, stop_reason disarmed_in_route; report and video (logs/closed_loop/demo_failsafe_135019/) |
| D-3 | demo/run_camera_demo.sh --headless 30 s | PASS (0 missing) | PASS (0 missing, GOOD 98 %) |
| D-4 | laptop telemetry forwarding | NEEDS OPERATOR | NEEDS OPERATOR |
| D-5 | camera window on the desktop | NEEDS OPERATOR | NEEDS OPERATOR |

## 9. Not implemented and operator items

| ID | Item | Status |
|---|---|---|
| N-1 | honest simulation (Part 3) | NOT IMPLEMENTED (spec: docs/not_implemented_specs.md) |
| N-2 | look-alike map (Part 3) | NOT IMPLEMENTED |
| N-3 | short-loss recovery (Part 4) | NOT IMPLEMENTED (needs the 2.5 m rule and the S-2 finding) |
| N-4 | source switching, RC 90 (Part 4) | NOT IMPLEMENTED |
| N-5 | Gazebo closed loop (Part 5) | NOT IMPLEMENTED (time box not used) |
| O-1 | camera window, laptop forwarding, calibration board, operator batch, decisions | NEEDS OPERATOR (docs/operator_checklist.md) |

## 10. Merge decision (demo-v2)

Condition: merge and tag only if nothing that passed before now fails. First assessment: not met (see below). **Superseded by the operator decision recorded at the end of this file: merge and tag demo-v2 with S-1, S-2 and the filter width listed as known limits.** The nominal filter verdict passed as a single run in the matrix; under the repeat rule it is withdrawn (repeats 0.50-2.00, not repeatable). S-1 and S-2 are open safety findings. **No merge to main, no demo-v2 tag.** demo-v1 is unchanged.

## What remains open
S-1 and S-2 (safety); H-3 (exit 134); H-4 label; H-5 and H-6 (filter width, re-fit on real data); H-7 (lens); B-2 (focus tool); seed-1 short cases; N-1 to N-5; operator items.

## Merge decision (recorded 26 Nov 2026, operator decision)

The operator decided to merge dev into the trunk and tag demo-v2, with these open items listed as known limits of demo-v2:
- S-1: EKF failsafe LAND in one nominal repeat; the vehicle stayed in LAND for about 270 s (open).
- S-2: EKF position jump of 18.2 m when GPS fixes resume after a 30 s loss (open).
- Filter width: coverage 100 % and too wide in every repeated case (open; re-fit on real flight data).

Reasoning given by the operator: the merge condition was not broken by today's fixes. The filter verdict changed because of the stricter repeat rule R-1 (the single-run pass was judged on one run), and S-1 and S-2 already existed in demo-v1, so they are not regressions caused by today's changes. The earlier decision (no merge) is superseded by this one.

Trunk note: the repository has no branch named "main"; the trunk is "master". The merge went into master.

## Part 1 result (26 Nov 16:30, after the operator's go-ahead)

- S-1 velocity hypothesis: NOT CONFIRMED. Old and new velocity arithmetic give the same error (median 0.35 m/s; p99 about 5.4 m/s). The error metric is contaminated by S-3 below. Branch s1-velocity not merged.
- S-1 three nominal repeats with the velocity change: route complete 3 of 3; no EKF failsafe 3 of 3 (1 of 14 runs before had one, rep1).
- S-1b: EKF tracked the truth within about 1 m; LAND did not descend after 340 s and rose slowly to 27 m by 460 s; dataflash flight messages stop at 352.5 s. Cause open.
- S-2: CLASSIFIED as a correct but abrupt re-anchoring (EKF 18.4 m off and frozen during the loss, then 1.1 m off). Open: step size safety.
- S-3 (new): truth sampling glitch: 6 % of ticks show a truth speed of 13-16 m/s that returns on the next tick. Affects the rendered camera images and the truth-based metrics. Open.
- H-3 (exit 134): fixed for the closed-loop runner and the camera tool (vnav_shutdown.exit_clean). Confirmed by the Part 0 run (RUNNER_EXIT 0, no abort) and by the camera SIGINT test.

## Batch 2 (26 Nov 17:00): fixes and runs

| ID | Item | Before | After | Evidence |
|---|---|---|---|---|
| S-1b-a | runner sends guidance in every mode | sent position targets after the EKF failsafe LAND | FIXED: guidance only in GUIDED (test_guidance_mode); forced-LOST run landed and disarmed (disarm 255 s) | logs/closed_loop/f1_lost_failsafe/ |
| S-3 | truth position glitch (1.4 m jumps in ~5 % of ticks, from arrival-time reset) | 5.0-5.9 % of ticks with truth speed >13 m/s | FIXED (blend, test_truth_blend): 0.1-0.2 % | ticks of f1_nominal_2, f1_lost_failsafe |
| S-1 | sent-velocity error (old 5-tick arithmetic, fixed truth) | median 0.34 m/s, p99 1.5-1.7 m/s | unchanged by the velocity change (branch s1v2: median 0.34, p99 1.5-1.6); velocity change NOT merged | logs/closed_loop/s1v2_nominal_1,2/ |
| S-1 | EKF failsafe in nominal runs | 1 of 14 earlier runs (rep1, glitch-era code) | 0 of 3 fixed-code nominal runs (f1_nominal_1, f1_nominal_2 route complete, no failsafe) | logs/closed_loop/f1_nominal_*/ |
| S-2 | 18 m EKF re-anchoring after 30 s loss | classified correct but abrupt | step test POSTPONED | |
| Demo | frozen demo | demo-v2 tag | ~/vnav-demo (branch demo-v2-frozen) with relative paths; camera headless test OK | docs/status.md |
| OpenVINS | apt dry-run | not done | 24 new packages, 0 removed, no locked packages; NOT installed; waiting for approval | docs/openvins_dryrun.md |
| Imagery | licence list for India | not done | done (VERIFIED / PARTIAL / NOT CHECKED per source); not legal advice | docs/imagery_sources_india.md |
| Footage | real-data VPS tool | not done | prototype; synthetic test: 15/15 matched, error median 0.35 m; flipped sign 4/15 | docs/footage_vps_tool.md |

## Overnight soak (26-27 Nov 2026): S-1 evidence on the fixed code (demo-v3 code path)

Code: dev with the S-1b guidance guard and the S-3 truth blend (demo-v3 contains both). Reduced rendering, route ends at route completion (filter cases), 3 instances in parallel, systemd units. The first soak was killed at the session end (lingering is off); its partial folders are kept as `*_KILLED_session_end`. The restart ran all 35 cases (30 nominal, 5 seed-1 short).

| Item | Result |
|---|---|
| Nominal runs completed | 30 of 30 (route_complete) |
| EKF failsafe LAND in nominal runs | **0 of 30** (before the fixes: 1 of 14 nominal-type runs; the failure is not seen in 32 fixed-code nominal runs in total) |
| EKF max error (nominal) | median 2.9 m, max 3.9 m |
| Filter coverage (95 %, full covariance), nominal | min 90.8 %, median 100 % |
| Filter mean NEES, nominal (30 repeats) | median 1.31, min 0.79, max 3.34 (spread wide: single runs still not repeatable, rule R-1) |
| Seed-1 short cases (5) | route_complete 5 of 5; no failsafe; coverage 99.8-100 %; mean NEES 0.44 to 1.92 (h0.5 0.44, h1.0 1.43, h2.0 1.92, h1.0 s3.0 1.80, h1.0 s0.5 1.59) |

Reading: S-1 (EKF failsafe in nominal flight) does not reproduce in 30 soak runs after the truth fix. The earlier single failure is consistent with the S-3 glitch. The filter is still too wide in most repeats (R-1 verdict unchanged). Per-run summary: logs/sweep/soak_nominal_summary.json.

## S-1 status (27 Nov 2026): FIXED, MONITORED

- Status: **fixed, monitored.** Cause found and removed: truth-position jumps of about 1.4 m in about 5 % of ticks (S-3, arrival-time reset), which fed the VIO error model and the GPS_INPUT stream. Fix: truth blended with the SIM velocity (vnav_truth). Truth glitch now 0.1-0.2 % of ticks.
- Evidence: EKF failsafe LAND in nominal flight: **0 of 30** soak runs after the fix (before: 1 of 14 nominal-type runs).
- Honest note: 0 of 30 alone has about a 1-in-9 chance even without a fix if the true failure rate were 1 in 14 (0.93^30 is about 0.11). The evidence is the cause found and removed, plus the soak. It is not a statistical proof.
- Monitoring: every future run counts EKF failsafes (events.json, "Failsafe: changed"); the count is reported with each batch.

## v2 health board (28 Nov 2026): the checks the product depends on

Result labels: PASS · FAIL · PARTIAL · NOT IMPLEMENTED · NEEDS OPERATOR. Labels: SITL; SYNTHETIC or real imagery with a simulated flight;
DECLARED platform values; Jetson tests not run.

| Check | Result | Evidence |
|---|---|---|
| Integrity: protection level above 50 m stops GPS_INPUT (SR-07) | PASS on v2 (split flight with a 30 m map shift); FAIL as a bound on the error on the algo-a branch | Update 11; open item A2 |
| Map georeference take-off check (SR-37, labelled deviation) | PASS (30 m shift refused; fixes refused after MAP_OFFSET) | Update 11 |
| Continuous GNSS comparison (SR-38) | NOT IMPLEMENTED (not wired; no GNSS source in SITL) | open item C1 |
| Near-ground hold (SR-39) | PASS (unit tests; nominal flights land) | `tests/test_v2_near_ground.py` |
| Position-only GPS_INPUT (SR-40) | PASS (unit tests; BIT reads back EK3_SRC1_VELXY) | `tests/test_v2_position_only.py` |
| Camera frozen (SR-41) | PASS in SITL (hover 0.05 s; moving 0.42 s; 0 false alarms); PARTIAL on the real sensor (NEEDS OPERATOR: Jetson thresholds) | Update 15, 17 |
| Truth criteria (SR-42) | PASS on the reference and the Stage B re-runs with records; FAIL on the algo-a A+B flight (1,119 m) | Update 14, 15 |
| Boresight before the prior check (3 km) | PASS (unit test); the 160 m reference re-run is BLOCKED by open item A1 | `tests/test_v2_boresight_order.py` |
| Lane lock (one run per lane) | PASS (tests; the integration lane refused a second run during the merge test) | `tests/test_v2_lanelock.py` |
| Landing on the live reference path | FAIL (open item A1) | Updates 16 and 18 |
| Landing on the split path (noise on) | PASS (hover-freeze flight landed and disarmed at 470.6 s) | Update 17 |
| Signed map package and BIT | PASS (BIT named no-go per fault; map signature) | Update 12, 13 |
| Jetson camera, TensorRT, thermal, TELEM2, soak | NOT RUN (NEEDS OPERATOR) | `docs/jetson_handoff.md` |


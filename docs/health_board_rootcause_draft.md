# Root-cause draft for the known items (26 Nov 2026, fix-prep worktree; read-only analysis of existing logs)

## 1. Main-loop stall (~300 ms): reported as an in-loop stall, actually end-of-run I/O
Evidence: every stall_log.jsonl stall (10 v7 and demo runs, 11 events), main-thread innermost frame:
- `shutil.copy(bins[-1], bin_copy)` (dataflash copy at run end): 3 runs
- `json.dump(... gps_input_sends ...)` (sends file, end of run): 4 runs
- `fh.flush(); os.fsync(fh.fileno())` (sends file, end of run): 3 runs
- one in-loop case (v7_h1.0_s1.5, killed session): `cv2.calcOpticalFlowPyrLK` in the VIO tracker, 323 ms. Cause not established (the session was killed at the same time).
Root cause (main case): the StallWatch watchdog is still running while the runner writes its end-of-run files; the main loop does not beat during those writes, so the watchdog logs them as stalls. The SD-card write latency (about 300 ms) is real, but it is not a flight-loop stall.
Severity: HOUSEKEEPING (no effect on the flight; it misleads the health numbers).
Files: sitl/closed_loop_v7.py (StallWatch start/stop; end-of-run writes at about lines 560-600).
Proposed fix: stop the watchdog (watch.stop()) before the end-of-run writes; keep the watchdog for the flight loop. Test: a unit test that the stall log has no events after stop.
Depends on: nothing.

## 2. Failsafe run ends as "timeout"
Evidence: demo_failsafe_113519: EKF Land Mode at 167.8 s; disarm 289.2 s; stop_reason "timeout" at MAX_RUN_S = 480 s.
Root cause: the route phase (sitl/closed_loop_v7.py around lines 488-505) leaves only when the waypoints are completed (truth-based distance) and never checks for disarm. After a failsafe landing the route phase keeps sending position targets until MAX_RUN_S. The land phase (line ~506) would end on disarm, but it is never entered.
Severity: DEMO (the run takes 9 min instead of about 5; the label "timeout" is wrong).
Files: sitl/closed_loop_v7.py.
Proposed fix: in the route phase, if the vehicle is disarmed for more than 5 s after it was armed, end with "disarmed_after_failsafe" (or "landed"). Test: a pure function `end_reason_for_route(armed, disarmed_for_s)` with a unit test (fails before, passes after).

## 3. Exit code 134 at shutdown
Evidence: dummy_par_inst0 (parallel batch test): all outputs written, summary.json complete, stderr "terminate called without an active exception", then "Aborted" (core dumped). Other runs exit 0 (nominal, failsafe, inst1). Intermittent: 1 of 3 runs.
Root cause: unknown. "terminate called without an active exception" means a native std::thread was destroyed while still joinable at process exit (or a noexcept function threw nothing). Candidates in this process: OpenCV parallel threads (SIFT matcher, LK optical flow), the cv2.VideoWriter used in the report path (not in the runner). Hypothesis only.
Severity: HOUSEKEEPING (outputs are complete; batch scripts count completion from summary.json).
Files: sitl/closed_loop_v7.py (imports cv2 and uses SiftMatcher in vnav_vps.py; vnav_tracker.py optical flow).
Proposed fix: call os._exit(0) after the final file writes and flush (explicit end), or find the thread with a core dump. Test: run the runner 3 times; exit 0 each time.

## 4. Frame-to-send above 250 ms
Evidence (v7 and demo summaries): with render, 0-3 sends above 250 ms per run; pipeline-only: 0 in all runs. The difference is render_ms (up to 79 ms per tick), which the runner adds to the send age.
Root cause: the simulation renders the camera image inside the tick, so the send age includes the render. In the real system the camera supplies frames and the render does not exist.
Severity: ACCURACY (metric honesty), not a flight defect.
Files: sitl/closed_loop_v7.py (render inside the tick); scripts/build_matrix_table.py.
Proposed fix: none to the code; report the pipeline-only metric as the latency figure and keep the render figure labelled. Test: the report states both numbers (already done).

## 5. Filter too wide at 50 % and 75 % removal; 25 % just over
Evidence (v7 ticks, route phase): posterior sigma by age of the last accepted fix:
- nominal: <1 s 0.78 m; 1-5 s 0.87 m
- drop50: <1 s 0.87 m; 1-5 s 1.09 m; 5-20 s 1.47 m
- drop75: <1 s 0.93 m; 1-5 s 1.16 m; 5-20 s 1.60 m
The error (filter median) stays at 0.5-1.0 m in all cases.
Hypothesis (not yet measured by decomposition): right after a fix the spread is 0.8 m against the 0.5 m floor, so 0.3-0.6 m comes from the particle spread (per-particle scale 1 % and heading 1.5 deg priors propagated along the path). The spread then grows with the age of the fix (coast term and the prior together). The floor (0.5 m) is the bias part of the VPS error; it is not the dominant term at 50-75 %.
Severity: ACCURACY.
Files: src/vnav_pf_v4.py (apply_floor, coast_diffuse, per-particle scale and heading); sitl/closed_loop_v7.py (--pf-scale-sd, --pf-heading-deg, --vps-floor-m, --vio-max-speed).
Proposed fix: none now (decided: no more filter tuning until real flight data). Recorded as ACCURACY, re-fit on real data (Phase 7-9).
Test: a decomposition test (sigma with and without the prior spread) would need a re-run; NOT done in this sweep.

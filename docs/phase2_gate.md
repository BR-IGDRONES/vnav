# Phase 2 gate (27 Nov 2026): NOT PASSED

Labels on every number: SITL 4.7.3 binary on the VPS, SYNTHETIC world, HONEST SIMULATION (camera view differs from the map;
boresight 1.5 deg in the render, treated as calibrated with a 0.2 deg residual, D-015), interim VIO (flow, no IMU).
Nothing was sent to a flight controller. Nothing here is a flight result.

## Gate criteria and status

| Criterion (v2 brief, Phase 2 gate) | Status | Evidence |
|---|---|---|
| Nominal route and landing reproduce demo-v4 | NOT PASSED | Run 24: route completed (999/1000 points), VPS 199/199 accepted, max AGL 163.8 m, but 1 EKF failsafe during descent (nominal pass requires 0). `docs/evidence/phase2_nominal_run24_result.json` |
| Stream-stop failsafe LAND (demo-v4) | PASSED on the earlier harness | Stream stopped at 161.9 s; first LAND-mode tick 8.1 s later (demo-v4: 8.2 s). Disarm 136 s after the stop (demo-v4: 135 s). `docs/evidence/phase2_failsafe_result.json`. Run with the harness before the double-step and disarm-time fixes |
| Same seed gives the same result twice (bit-for-bit) | PASSED for the replay path | `sim/v2/replay.py`: two replays of the recorded inputs are identical. Live and replay agree on position, sigma and ladder for the checked recording (positions 0.0 m difference, sigma 0.0, ladder 0 mismatches). Live-run determinism is not claimed (D-002) |
| Installer dry-run, install, rollback, uninstall | PASSED (tests) | 7 installer tests (`tests/test_v2_installer.py`). Re-run on the final tree is still to do |
| Pre-flight BIT passes in SITL and fails correctly on injected faults | NOT DONE | The checklist and no-go logic are unit-tested (`services/supervisor/core.py`). No SITL run yet |
| CI green | PARTLY | Last CI run on the earlier commit was green (lint, types, unit, contract, installer, traceability, secret scan). Runs after later commits not checked |
| Coverage at least 85 % in vnav_core and fusion | NOT MEASURED | Needs coverage tooling run |

## Known open items that block the nominal gate
1. EKF failsafe during the coast-only descent below the VPS band (146 m). VIO drift grows during the descent until the EKF rejects GPS.
2. Online boresight estimation (A1) is not built. A calibrated residual of 0.2 deg (target) is assumed, not measured.
3. Service runners (`services/<name>/__main__.py`) referenced by the systemd units are not written.

## What this gate does not cover
Phases 3 (honest benchmark), 4 (algorithms A1 to A10) and 5 (handoff) have not started. The Jetson has not been used.

## Update (27 Nov 2026): Track 1 closed; first nominal pass on the strict criteria

Run 35 (commit f8143fb, error-model VIO with demo-v4 parameters, boresight calibrated with 0.2 deg residual, seed 7,
SITL 4.7.3, VPS machine): PASSED the strict nominal criteria.
- zero EKF failsafe messages; 201 of 201 VPS fixes accepted; route complete (999/999 points)
- takeoff reached 144 m; max AGL 160.2 m; LAND commanded at 304.0 s; disarm at 428.0 s (after landing)
- evidence: `docs/evidence/phase2_nominal_run35_result.json`

How run 33's no-disarm was resolved (D-022 to D-024): land detector flags read from the dataflash log; the fix at
D-023 (GPS_INPUT ignores altitude and vertical velocity; barometer height) was tested in run 34 and made the EKF worse
(five failsafe messages); the cause of the EKF yaw resets was the 2 s velocity slope lagging at route corners (D-024), and
the velocity from the VIO step (0.5 s window) cleared them in run 35.

Still open for the gate: repeatability (two more nominal runs, seeds 7 and 8, and the failsafe run, are running in a
sequence unit `vnav-gate-sequence`), the image-VIO mode (Stage D, A5), services as separate processes (Stage B), the
fault injections, pre-flight BIT, coverage, and the installer re-run.

## Update 2 (27 Nov 2026): nominal and failsafe in the error-model mode

Commit f8143fb, error-model VIO (demo-v4 parameters), boresight calibrated 0.2 deg residual, VPS machine, SITL 4.7.3.

| Run | Mode | Seed | Criteria | Key numbers | Evidence |
|---|---|---|---|---|---|
| 35 | nominal | 7 | PASSED | 0 EKF failsafe msgs; 201/201 VPS; route 999/999; LAND 304.0 s; disarm 428.0 s | phase2_nominal_run35_result.json |
| 37 | nominal | 7 | PASSED | same as 35 to within 2 s (disarm 430.0 s) | phase2_nominal_run37_result.json |
| 38 | nominal | 8 | PASSED | 0 EKF failsafe msgs; 201/201 VPS; route 999/999; LAND 306.0 s; disarm 430.0 s | phase2_nominal_run38_result.json |
| 36 | failsafe (stream stop 60 s after route start) | 7 | PASSED | stream stop 166.2 s; LAND 8.0 s after the stop (demo-v4: 8.2 s); disarm 303.0 s, 137 s after the stop (demo-v4: 135 s); one EKF failsafe message, which is the expected response to the stop | phase2_failsafe_run36_result.json |

Speed headroom: each flight ran alone at about 1 s wall per 1.3 s simulated on the VPS (sim_s_end 430 s in about 324 s wall
for the flight loop). The sequence ran one lane at a time. Parallel lanes were not used for these results (earlier parallel
runs slowed SITL enough to cause a timeout), so the 3-lane parallel repeat in the plan is still open.

What this gate still does NOT cover: the image-VIO mode (Stage D, A5); the services running as separate processes (Stage B);
fault injection; pre-flight BIT against SITL; coverage; the installer re-run on the final tree; the 3-lane parallel repeat.

## Update 3 (27 Nov 2026): vertical honesty, D-025 (the new reference)

Configuration: GPS_INPUT altitude is a zero sentinel and vertical velocity is zero and both are ignored (ALT 1, VEL_VERT 16,
VERTICAL_ACCURACY 128, checked in the installed pymavlink and the 4.7.3 source); EK3_SRC1_POSZ = 1 (barometer), EK3_SRC1_VELZ = 0 (none),
both echoed back by the autopilot; VIO error model with demo-v4 parameters; boresight calibrated (0.2 deg residual).

| Run | Code commit | Seed | Result |
|---|---|---|---|
| d25_n7 | 4644e98 | 7 | PASSED: 0 EKF failsafe msgs; 201/201 VPS; route 999/999; LAND 306.0 s; disarm 430.0 s |
| d25_n8 | 3266462 | 8 | PASSED: 0 EKF failsafe msgs; 201/201 VPS; route 999/999; LAND 306.0 s; disarm 430.0 s |
| d25_f7 | 3266462 | 7 | PASSED: stream stop 166.2 s; LAND ~8 s after the stop; disarm 302.0 s (136 s after the stop); 1 EKF failsafe msg (expected for this mode) |

Note on commits: the two commits differ only in runner, bus and test files that the harness does not import (checked with
git diff). Evidence: `docs/evidence/phase2_d25_*_result.json`.

Before/after reference: runs 35, 37, 38 and 36 sent the same vertical ignore flags and the same parameters, but carried
placeholder values (altitude 584 m, vd 0). D-025 changes only the values sent in ignored fields. The results are the same
within a second, which confirms the placeholder never influenced the autopilot.

Run 34 (vertical change without D-024) is NOT evidence about the vertical configuration: it still had the corner yaw
resets that D-024 fixed, so its failure cannot be attributed to the vertical change.

## Update 4 (27 Nov 2026): Stage B code and checks, partial

Stage B criteria (finish_plan.md) and their status. Evidence is on the VPS, not on the Jetson.

| Criterion | Status | Evidence |
|---|---|---|
| 1a one service base, no behaviour change | PASSED | services/common/service.py is the only base; runner.py removed; full v2 suite green (commit c7d65d4) |
| 1b shared-memory frame transport: seq, capture timestamp and epoch per frame; stale, overwritten, torn frames reported, never used; writer and reader restart tested | PASSED (unit tests) | services/common/frame_ring.py; tests/test_v2_frame_ring.py (10 tests, incl. writer restart, reader restart) |
| 1c vio and vps start with the frame source and pass startup tests | PARTIAL | capture, vio read and write the rings (tests/test_v2_services_runners.py). vps reads the ring but its map tile source and matcher are NOT wired: its process entry stops with a named reason. |
| 1 all 12 runners on the shared base, unit-tested without SITL | PASSED (unit tests) | tests/test_v2_services_runners.py, tests/test_v2_runner*.py |
| Bug found and fixed | — | signing-key loader stripped whitespace bytes from raw random keys (about 5 % of keys shortened); fixed in c2062a1, a test that failed intermittently now passes every time |
| B2 separate-process nominal (seeds 7, 8) and failsafe gates | NOT RUN | needs the SITL harness split into camera, IMU and state publishers, the map wiring for vps, and a BIT; not done |
| B2 fast-path latency median and p99 | NOT MEASURED | depends on B2 |
| B3 fault injection (vps, flight_memory, recorder, fusion) and recovery | NOT RUN | depends on B2 |
| B4 pre-flight BIT against SITL, each injected fault | NOT WRITTEN | services/supervisor/core.py has preflight(); no SITL checks yet |
| B5 coverage >= 85 % (vnav_core, fusion) | PASSED (measured, branch coverage, unit tests only) | vnav_core 95 % (235 statements, 12 missed); fusion package 89 % (317 statements, 35 missed; services/fusion/__main__.py 0 %, runner 75 %, core 95 %). Tool: coverage 7.6.1 on the VPS venv. |
| B5 installer re-run on the tree | PASSED for the lifecycle, with the test-mode (--no-pip) install | dry-run; install and self-test (vnav_core 2.0.0.dev0); status; two-release install and rollback (current back to dev0, self-test PASS); guarded uninstall on a throwaway prefix. The full pip install from the lockfile was not run in this pass. |

Speed headroom and VPS labels: no SITL run in this update. Nothing here is a flight result.

Repository hygiene this update: repo identity set to "IG Defence VNAV" with the BR-IGDRONES noreply address (local config,
no rewrite); the push rule (BR-IGDRONES as active gh account) is recorded in docs/finish_plan.md.

## Update 5 (27 Nov 2026): BIT and map wiring, and what the gates still need

| Item | Status | Evidence |
|---|---|---|
| 0 origin pinned to BR-IGDRONES with a repo-local credential helper that asks for that account's token | PASSED | dry-run push up to date; helper returns the BR-IGDRONES token whichever account is active |
| 1b map wiring: vps gets its tiles and matcher from the verified package; matches only after MapState names the same package | PASSED (unit tests) | services/map/tiles.py, services/vps/matcher.py, tests/test_v2_map_vps.py: the SIFT matcher recovers a nadir view's position within 3 m on a synthetic package; tampered and wrong-key packages refused; vps startup from the environment |
| 1c pre-flight BIT: every P2 check with a named no-go reason; missing input = NO_INPUT | PASSED (unit tests, synthetic measurements) | services/supervisor/bit.py, tests/test_v2_bit.py: healthy go; camera stalled STALE_INPUT; no IMU NO_INPUT; map not covering the route COVERAGE; tampered map CHECKSUM; wrong ArduPilot parameter PARAM_WRONG; no FC link LINK_LOST; unhealthy service SERVICE_DOWN |
| 1a harness split into simulator-side publishers | NOT DONE | sim/v2/live.py is one lockstep loop (truth, render, pipeline, GPS_INPUT in one process). Splitting it needs the camera, IMU and state publishers to share a clock with the services; that design is not written |
| 2 separate-process gates (nominal 7 and 8, failsafe), latency, fault injection, SITL BIT | NOT RUN | blocked by 1a |

Labels: all results above are unit tests on the VPS. No SITL run in this update. Nothing here is a flight result.

## Update 6 (27 Nov 2026): split processes (D-026), stage S1 — NOT PASSED

Stage S1 (fast path as separate processes: sim_bridge, sim_camera, sim_vio error model, fusion, fc_bridge, recorder, director)
has not passed. Arming fails with "PreArm: GPS 1: Bad fix" in every flight (runs s1d to s1i; evidence in
docs/evidence/phase2_split_*_director.json).

Established on SITL 4.7.3 (each one measured, not assumed):
- SITL opens port 2 and port 3 only after port 1 is connected; port 1 must never be probed with a connect-then-close (the
  simulator clock stops). fc_bridge owns port 1 and stays connected. [fixed]
- The flight link must request GLOBAL_POSITION_INT and EXTENDED_SYS_STATE. [fixed]
- Once a signing key is set, the autopilot rejects UNSIGNED commands on every link, so the simulator bridge and the director
  sign (sign_mavlink_link). [fixed; simulator link then streams SIM_STATE and GLOBAL_POSITION_INT]
- The first stream request right after connect is dropped; requests are sent after a 2 s settle. [fixed]
- GPS_INPUT time_usec is UNIX time, as MAVLink specifies. [fixed]
- Parameters set by the director are held by the autopilot (read-back: SIM_GPS1_ENABLE 0, GPS1_TYPE 14, GPS1_DELAY_MS 85,
  EK3_SRC1_POSZ 1, EK3_SRC1_VELZ 0).
- Sent GPS_INPUT: 5.0 Hz (1277 messages in 272 s), 0 suppressed, fix 3, 10 satellites, horizontal accuracy about 1.0 m.
- The autopilot's own GPS_RAW_INT in the flight reports fix type 1 and 3 satellites for the whole flight.

Not yet established: why the autopilot does not use the GPS_INPUT stream inside the full flight. Tested and ARMED
(so these are ruled out as the sole cause): the fc_bridge body alone with a recorded fused state; the same with GUIDED mode;
with the director's parameter path; with a second signed client on port 2; the fc_bridge process run as its own unit;
arming delayed to 160 s. The remaining differences are the other flight processes running during the flight (sim camera,
sim VIO, fusion, recorder) and the flight-time content of the messages. Next step: run the flight with those processes
removed one at a time to find the one that changes the autopilot's GPS view.

## Update 7 (28 Nov 2026): stage S1 PASSED (split processes, D-026/D-027)

Stage S1 = fc_bridge (companion identity), sim_bridge, sim_camera, sim_vio (error model), fusion (validated pipeline), recorder,
and the director (ground-station identity), each a separate process under a named systemd user unit.

| Run | Identities | Result | Evidence |
|---|---|---|---|
| s1k | single shared key, default identities | PASSED: armed, takeoff 36.2 m AGL, route complete, disarm after landing 140 s, 0 EKF failsafes | docs/evidence/phase2_split_s1k_director.json |
| s1l | separate identities (D-027), code commit on push of this update | PASSED: armed at 65 s, 36.2 m, route complete, disarm 140 s, 0 EKF failsafes | docs/evidence/phase2_split_s1l_director.json |

Root cause of the earlier failures (s1d to s1j): the autopilot's GPS 1 was the simulated u-blox receiver, not MAVLink, because
GPS1_TYPE set at run time does not re-initialise it. Fixed by loading deploy/sitl/vnav_s1.parm at SITL boot. The signing
hypothesis was tested with a capture (tools/pcap/decode.py): all signed frames verify, timestamps are monotonic per stream,
no replay; it is not the cause.

Strict criteria for S1 (route, zero EKF failsafes, landing, disarm after landing) are met in both runs. Speed headroom and
latency were not measured for S1 (the flight is short: 36 m cruise, one leg). S1 is a fast-path check, not a gate.

Not done: S2 (map, vps, capture), S3 (supervisor with BIT, flight memory, gcs status, web view, imu service), the Stage B gates
(nominal seeds 7 and 8 with all 12 services, latency median and p99, fault injection, SITL BIT, replay determinism),
and Stages C, D, E.

## Update 8 (28 Nov 2026): S2 runs, one INVALID, and the NO_MATCH diagnosis

Incident (recorded by Session 2 in its docs/algo_a_results.md): around 03:20 a misconfigured run of another session
connected to this session's SITL on port 5760 for about one minute, sent parameter writes and a SETUP_SIGNING with a
different key, logged no ticks and did not arm. Rule now in force: lane guard (sim/v2/split/lanes.py) for every connect;
SITL stored state removed before each start; the SITL runs with -w (wipe).

| Run | Window | Status | Reason |
|---|---|---|---|
| s1x-s2h (eighth, query dump) | ends 03:24:27 | INVALID | overlaps the 03:15-03:25 incident window; to be rerun |
| s1x-s2f, s2g | end 02:57 and 03:05 | valid, before the window | VPS attempts all NO_MATCH (diagnosed below) |

NO_MATCH diagnosis (evidence: the dumped flight query `split-s1x-s2h/vps_dump/query_0.npz`, valid up to the dump, and the
offline checks):
- The matcher is not the problem: the flight query matched the map from every prior in a 5x5 grid around the prior, with
  404 to 476 inliers; the match geometry is scale 1.001, rotation 0.02 deg, skew 0.0.
- The cause: the vps passed grazing 0 deg to verify(); verify() rejects grazing below 25 deg. The camera is nadir, so the
  grazing angle is 90 deg (the reference rule). With 0 deg the verdict is NO_MATCH; with 90 deg it is accepted.
- The four convention checks: (1) units: FC relative_alt is millimetres, converted to metres (fc_bridge); heading is not
  used by vps. (2) orientation: sim_camera renders north-up and the matcher does not derotate, as in the reference.
  (3) geometry: 400x640 frames, f = 933.3 px, uint8 grey, all the same as the reference. (4) frame: prior and map window are
  both ENU about the take-off point; the match fix lies 3.8 m from the prior, which is the boresight error (1.5 deg at 147 m).
- Also fixed in this round: the vps body crashed on its first rejected fix (OK must not carry a reason); the one-attempt-
  per-second rule and the boresight correction now match the reference; the map identity is republished each second.
Next: rerun the eighth flight on a clean SITL (S2i) with the grazing fix.

## Update 9 (28 Nov 2026): stage S2 PASSED (run s1x-s2j); NO_MATCH resolved

| Run | Session tag | Result | Evidence |
|---|---|---|---|
| s1x-s2j | Session 1, clean SITL, lane guard on | PASSED: armed 75 s, takeoff to 144 m, reference route complete, disarm 461 s, 0 EKF failsafes, **VPS 201 of 201 fixes accepted** (reasons NONE) | docs/evidence/phase2_split_s2j_director.json; /srv/victim/sitl_work/split-s1x-s2j |
| s1x-s2h | INVALID | the run overlapped the 03:15-03:25 incident window (ended 03:24:27) | not used |

The reference monolithic runs 35, 37 and 38 had 201 of 201 accepted. S2j matches that count.
Root causes of the earlier NO_MATCH (all measured): the vps passed grazing 0 deg to the verify gate (verify needs >= 25 deg;
the nadir camera is 90 deg); the matcher itself was correct (474 inliers from every prior in a grid). Also fixed on the way:
frame staleness judged on the simulation clock (now the shared monotonic write time), the map identity announced once and lost
to late subscribers (now every second), the vps status OK-with-reason crash, and the ring unlink by an attached reader.

S2 is a fast-path check with the VPS and capture live, not yet a Stage B gate: it has no supervisor, recorder-based replay,
flight memory, gcs status, web view, IMU service, fault injection, latency measurement, or SITL BIT run yet.

BIT additions (28 Nov 2026): signing_key (a signed command from the companion must be acknowledged, else KEY_MISMATCH) and
single_fc_client (exactly one client on the flight link, else UNEXPECTED_CLIENT). Both are unit-tested; the SITL run of the
BIT with each injected fault is still to do.

## Update 10 (28 Nov 2026): SUPERSEDED entries and the corrected-build gates

SUPERSEDED (ran without the boresight correction, because the vps entry point never passed the calibrated estimate; found
28 Nov 2026 and fixed in the commit "vps entry point passes the calibrated boresight estimate"):
- S2 stage pass (run s1x-s2j, VPS 201/201 accepted): SUPERSEDED. Its fixes carried a 3.8 m boresight bias. Not used as evidence.
- S3 flight s1x-s3a (passed the director criteria, VPS 202/202): SUPERSEDED. It was also run before the TIMESYNC/param reader fix,
  so its BIT no-go reasons were measurement faults, not the vehicle.
- S3 flight s1x-s3b (BIT GO at end, VPS 210/210): SUPERSEDED. No boresight correction.

Corrected-build gates (all with the 12 services and the 4 simulator-side and GCS processes as separate processes):
- nominal seed 7: PASSED (run gate-nominal-s7). Director: armed, route complete, disarm 471 s, 0 EKF failsafe messages. VPS 209 of
  209 accepted. GPS_INPUT sent 2040. Latency fused-state publish to GPS_INPUT send: median 50.2 ms, p99 100.9 ms, max 114.8 ms.
  BIT: GO at end, no failed checks.

## Update 11 (28 Nov 2026): fault injection and a ladder-reason bug

Corrected-build flights (all: 16 processes as separate units, seed 7, route s2, cruise 160 m, fault injector as its own unit):
- nominal seed 8: PASSED. Director: armed, route complete, disarm 471 s, 0 EKF failsafe. VPS 202/202. GPS_INPUT 2041. Latency
  fused-state publish to GPS_INPUT send: median 49.9 ms, p99 100.9 ms, max 119.1 ms. BIT GO at end.
- failsafe, stream stop at route 60 s (seed 7): PASSED on the corrected criterion. Stream stop at 207.0 s; the autopilot's own
  LAND at 214.9 s (7.9 s after the stop; criterion 8 s); disarm at 343.4 s (136 s after the stop; demo-v4 135 s). One EKF failsafe
  message (expected in this mode). The criterion was corrected from the director's route-end LAND command to the autopilot's LAND
  (measurement fix, recorded here; the run was re-evaluated, not rerun, with the same numbers).
- VPS kill and restart at cruise (30 s outage): GPS_INPUT continued (2042 sends, largest gap 0.206 s, 149 sends inside the outage);
  no EKF failsafe; the ladder reported COAST_TIME at L1 to L3 during the outage and NONE at L0 after the restart. Two entries
  reported NONE or WRONG_FIX_RISK inside the window: the NONE at L2/L3 is the bug fixed below.
- flight_memory kill and restart at cruise (30 s): GPS_INPUT continued (largest gap 0.208 s, 149 sends); no EKF failsafe; director
  passed. Keyframes: none before the stop (the route had not yet moved 35 m), 19 after the restart (the restarted process resumes).
  OPEN ITEM: keyframe 0 (take-off) is not recorded in any run, including nominal: the first message of a publisher is dropped
  before the subscriber connects (PUB/SUB slow joiner). Not a safety path (the flight memory keeps keyframe 0 internally). To fix
  in Stage B/S3 the way MapState was fixed: announce keyframe 0 periodically.

Ladder bug (found in the VPS-outage run, fixed 28 Nov 2026): a degraded level was reported with reason NONE while the ladder was
held worse than the evidence during recovery. Cause: step() reported the reason of the current tick's evidence, not the reason
that set the held level. Fix: the reported reason follows the degradation that set the held level and returns to NONE only at L0.
Tests: tests/test_v2_ladder_reason.py (invariant over dropout and recovery; the tests fail on the previous core with
"L3 reported with reason NONE"). The ladder levels themselves did not change: the nominal runs already passed with the same levels.

## Update 12 (28 Nov 2026): Stage B gate status on the corrected build

Labels for every result below: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (simulated VIO, shadow VIO not
gated), VPS MACHINE (the latency is on the VPS, the Jetson must confirm it), not a flight result. All flights: 16 processes as
separate systemd user units under the session's unit names (vnav-s1x-*), recorder first.

| Criterion (finish_plan.md, Stage B) | Result | Evidence |
|---|---|---|
| Nominal seed 7, all services separate | PASSED | gate-nominal-s7: director armed, route complete, disarm 471 s, 0 EKF failsafe; VPS 209/209; GPS_INPUT 2040 |
| Nominal seed 8 | PASSED | gate-nominal-s8: director armed, route complete, disarm 471 s, 0 EKF failsafe; VPS 202/202; GPS_INPUT 2041 |
| Failsafe gate (stream stop at route 60 s) | PASSED (corrected criterion, see note) | gate-failsafe-s7: stream stop 207.0 s; autopilot LAND 214.9 s (7.9 s; limit 8 s); disarm 343.4 s (136 s after the stop; demo-v4 135 s); 1 EKF failsafe message (expected in this mode) |
| Fast path latency, fused-state publish to GPS_INPUT send (median, p99) | MEASURED: median 49.9 to 50.2 ms, p99 100.9 ms (VPS machine) | 2040 and 2041 samples; max 114.8 and 119.1 ms |
| Fault: kill and restart vps; GPS continues, no EKF failsafe, ladder correct | PASSED | gate-fault-vps: GPS max gap 0.21 s, 149 sends in the 30 s outage; no EKF failsafe; ladder L1-L3 with COAST_TIME during the outage, L0 NONE after the restart |
| Fault: kill and restart flight_memory; GPS continues, no EKF failsafe | PASSED | gate-fault-flightmem: GPS max gap 0.21 s, 149 sends; no EKF failsafe; director passed; keyframes resumed after the restart |
| Fault: kill and restart recorder; GPS continues | PASSED | gate-fault-recorder: GPS sends counted on the flight link, 160 in the 30 s outage (the recording misses them while it is down, so the counter is the evidence); recording resumed after the restart |
| Fault: kill fusion; GPS stops; FC fails safe and lands; restart and recovery | PASSED | gate-fault-fusion: GPS_INPUT stopped 1.0 s after the kill (stale timeout); FC EKF failsafe 1 message; FC LAND 8.9 s after the kill; disarm after landing (285 s); GPS resumed after the restart |
| BIT against SITL, healthy: go | PASSED | bit-none: GO, no failed checks |
| BIT, camera stalled | PASSED: NO-GO STALE_INPUT (+ rate, usable) | bit-camera |
| BIT, no IMU | PASSED: NO-GO NO_INPUT | bit-imu |
| BIT, map not covering the route | PASSED: NO-GO COVERAGE | bit-map_route |
| BIT, wrong ArduPilot parameter | PASSED: NO-GO PARAM_WRONG (EK3_SRC1_POSZ read back 3) | bit-param |
| BIT, no FC link | PASSED after the fix: NO-GO, all FC checks NO_INPUT and SERVICE_DOWN (fc_bridge) | bit-no_fc2 (before the fix the link check passed on the last value: fixed, regression test) |
| BIT, unhealthy service | PASSED: NO-GO SERVICE_DOWN (vps) | bit-service |
| BIT, GPS driver not MAVLink | PASSED: NO-GO GPS_DRIVER_WRONG (FC fix 6, sent fix 3) and PARAM_WRONG | bit-gps |
| BIT, a second client on the flight link (single-client check) | PASSED: NO-GO UNEXPECTED_CLIENT (2 clients) | bit-client |
| BIT, signing key wrong (signing-key check) | **FAILED: the BIT reads GO** | bit-signing. The check is blind on channel 0: 4.7.3 accepts bad signatures there (accept_unsigned_callback), so the signed command is acknowledged with a wrong key. OPEN: the signing check must run on a non-zero channel. Not fixed in this update. |
| Coverage >= 85 % in vnav_core and fusion | PASSED | vnav_core 95 % (12 of 235 statements missed); fusion package 93 % (22 of 303 missed); branch coverage, full suite |
| Installer re-run on the final tree | PASSED for the lifecycle; pip install from the lock NOT run | dry-run; install (test mode, no pip); second release; rollback; status; guarded uninstall; installer tests |

Stage B is NOT PASSED: the signing-key BIT check fails (blind on channel 0). Also open: keyframe 0 of the flight memory is not
recorded (publishers now wait for the recorder, test added; the flight-memory fix is in place but the run was not repeated); the
pip install from the lockfile is not run. Merges: none yet (no algorithm has been reported KEPT by algo-a or algo-b; algo-a's
A5 gate is not passed; algo-b is in Stage C). Stage E: not started, because the gates above are not all passed; no tag.

Note on the failsafe criterion (measurement fix, not relaxed): the first failsafe evaluation compared the disarm with the
director's route-end LAND command. The vehicle landed at the autopilot's LAND (214.9 s), so the check now uses the autopilot's
LAND event, as the criterion intends. The run was re-evaluated with the same numbers.

## Update 13 (28 Nov 2026): Stage B record, final for this session

Corrections made in this update (each with its test or evidence):
- Companion on a non-zero channel in SITL (serial 1, port 5762); the simulator on serial 0 (5760, keeps the clock); the ground
  station and the signing probe on serial 2 (5763). The SITL build has three TCP serial ports; no serial 3 exists.
- Key provisioning is a separate ground step (sim/v2/split/provision.py). The companion never sends SETUP_SIGNING at normal start.
  Earlier signing results that depended on the companion setting the key are void: the check compared the key with itself.
- The signing check runs on a non-zero channel (a probe on 5763 with its own signing link ID). Measured: channel 2 acknowledges
  the correct key and not a wrong one; channel 0 acknowledges a wrong key (4.7.3 accept_unsigned_callback). The BIT now reads
  KEY_MISMATCH for a wrong key.
- BIT check CHANNEL_ZERO: the companion on channel 0 is no-go (USB on the aircraft).
- The companion publishes its state every period, so a negative probe result reaches the BIT (it was NO_INPUT before).
- The signing-fault injector affected the simulator as well (it broke truth, camera and IMU); it now affects the companion only.
- Stale FC data is no input (supervisor), with a regression test.
- Publishers wait for the recorder before their first message (launched runs); the recorder starts first in every stage;
  test: the recorder captures the first message of every service.

Stage B criteria, final (all runs on the merged tree of 28 Nov 2026 unless noted; SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION,
VIO ERROR MODEL for the gated source, VPS MACHINE for the latency):

| Criterion | Result |
|---|---|
| Nominal seeds 7 and 8, all services separate | PASSED (seed 7 gate-nominal-s7; seed 8 gate-nominal-s8; post-merge seed 7 gate3-nominal-s7-postmerge and confirmation gate2-nominal-s7: identical criteria) |
| Failsafe gate | PASSED (gate-failsafe-s7, autopilot LAND 7.9 s after the stop, criterion 8 s; 1 EKF failsafe message, expected) |
| Fast-path latency, fused-state publish to GPS_INPUT send | median 49.9 to 52.2 ms, p99 100.4 to 101.6 ms (VPS machine; the Jetson must confirm) |
| Fault: vps, flight_memory, recorder kill and restart | PASSED (GPS continuity, no EKF failsafe, ladder correct, recovery) |
| Fault: fusion kill | PASSED (GPS stop 1.0 s after the kill, FC EKF failsafe and LAND 8.9 s after the kill, disarm after landing, GPS resumes after restart) |
| BIT against SITL: healthy GO | PASSED (none) |
| BIT faults: camera, imu, map coverage, parameter, FC link, service, GPS driver, second client | PASSED (each gives its named no-go; see Update 12 and the bit3/bit4 runs) |
| BIT fault: signing key wrong | PASSED after the redesign: KEY_MISMATCH (bit4-signing); the earlier GO was blind on channel 0 and is void |
| Coverage >= 85 % (vnav_core, fusion) | PASSED: vnav_core 95 %; fusion package 92.7 % (branch coverage, merged tree) |
| Installer re-run on the final tree | lifecycle PASSED (dry-run, install, second release, rollback, status, guarded uninstall; installer tests). The pip install from the lock is NOT run |

Open items that keep Stage B from a full pass (recorded, not hidden):
1. The keyframe-0 publish is fixed in the code (publisher waits for the recorder; test passes), but no flight has re-run the
   flight-memory fault since the fix.
2. The pip install from deploy/lock is not run on this VPS in this update (the lifecycle is).
3. The signing check is verified in SITL on channel 2; the aircraft check on TELEM2 must be verified on hardware.

Merges: algo-b merged into v2 as optional components (SIFT stays the default; post-merge nominal identical). algo-a is NOT merged:
it has not reported any algorithm as KEPT, and its pipeline change is to be reviewed at that point. Stage E: not started; it
waits for the algorithm branches to report KEPT and for the open items above. No tag (v2.0-rc1 requires every gate to pass).

## Update 14 (28 Nov 2026): truth-based pass criteria; every recorded PASS re-checked

**Why.** Session 2's A+B flight (`optAB_s7`) was reported PASS by the harness: zero EKF failsafes, route index 999, landed, disarmed.
Measured from the simulator truth, the vehicle was 724 m off route and the estimate 1,119 m wrong. The EKF followed our own
wrong GPS_INPUT, so it raised nothing. No pass criterion compared the estimate with the truth. Every pass criterion before
today was a flight event.

**Criteria now on v2** (`sim/v2/truth_criteria.py`; used by `sim/v2/live.py` and `sim/v2/split/director.py`; simulation only):
| Criterion | Limit | Why this value |
|---|---|---|
| C1 max horizontal estimate error vs truth, airborne ticks (AGL above 1 m) | 25 m | The reference runs measure 1.0 to 6.6 m. 25 m is about 5 map pixels at 5 m, and far below the 1,119 m failure. |
| C2 max true deviation from the route (truth to route polyline), airborne ticks | 25 m | The reference runs measure 1.0 to 6.8 m; the route legs are 200 m and 300 m. The Session 2 failure was 724 m. |
| C3 protection-level violations: published ticks where the error is larger than the protection level | 0 | The protection level must bound the error. Any violation is an integrity failure (SR-43). |
Reported but not criteria: published ticks with error above the 50 m alert limit.
Failsafe runs: the criteria apply up to the injected stream stop; the error after the stop (coasting by design) is reported separately.
Split runs: the truth comes from `truth.jsonl` (written by the simulator bridge only, `VNAV_TRUTH_FILE`; not on any bus). A missing
truth file or recording is a FAIL.

**Re-evaluation of every recorded PASS** (from the saved records; `inputs_outputs.jsonl` for live runs):
| Run | Recorded | Truth criteria (C1 / C2 / C3) | Result |
|---|---|---|---|
| optAB_s7 (Session 2, A+B) | PASS (harness) | 1,119 m / 724 m / 2,039 violations | **FAIL** |
| f27 (failsafe) | PASS (old rule) | 1.3 m / 78.1 m / 0 (to stop at 161.7 s); disarm at 220 s, LAND at 301.5 s | **FAIL** (route deviation; disarm before touchdown) |
| f36 (failsafe, stop 166.2 s) | PASS | 1.0 / 1.1 / 0 | PASS |
| d25_f7 (failsafe, stop 166.2 s) | PASS | 1.0 / 1.0 / 0 | PASS |
| gate_failsafe (failsafe, stop 161.9 s) | PASS | 4.0 / 7.3 / 0 | PASS |
| baseline_nominal_s7, baseline_image_nominal_s7, b_base_image_s7, b_base_model_s7, b_camstall_image_s7, b_cruise250_wp500_model_s7, b_dup45_model_s7, b_dup60_160_model_s7, b_fs_model_s7, b_haze_image_s7, b_periodic50_model_s7, b_vpsblock40_model_s7 | PASS | all C1 2.0 to 6.6 m, C2 1.0 to 6.8 m, C3 0 | PASS |
| d25_n7, d25_n8, n35, n37, n38, ref-defaults-s7 | PASS | 1.9 to 2.1 m / 5.1 to 5.3 m / 0 | PASS |
| gate_nominal4, gate_nominal5 | "PASS" in the file | no route completion recorded (route index empty); early diagnostic runs (decisions.md) | **not a gate record**; the old flag is void |
| Stage B split PASSes: gate-nominal-s7, gate-nominal-s8, gate2-nominal-s7, gate3-nominal-s7-postmerge, gate4-nominal-s7-nearground, gate-failsafe-s7, gate-fault-vps, gate-fault-flightmem, gate-fault-recorder, gate-fault-fusion, split-s1k, split-s1l, split-s1x-s2a to s2j, split-s1x-s3a, s3b | PASS (flight events) | **no truth record** (the truth file did not exist before today) | **UNVERIFIED against truth; re-run needed** |

**Stage status after this check:** Stage A reference PASSes stand on the truth criteria, except f27 and optAB_s7 which FAIL. Stage B
PASSes that rest on flight events only are downgraded to UNVERIFIED against truth until the split flights are re-run with the
truth file. Nothing in Stage B is withdrawn as wrong; nothing is verified against truth yet either.

**Item 3: why the protection-level rule did not stop the stream on Session 2's flight.**
- The alert-limit rule (protection level above 50 m sends no GPS_INPUT, SR-07) is in v2 (`services/fc_bridge/core.py`,
  `gps_input_fields`, added 28 Nov). Session 2's branch `algo-a` (commit ae6af06) has `gps_input_fields(f, t_usec, unix_s, hz)`
  with no alert-limit check. The branch is not in v2's history. So the rule could not act on that flight.
- The protection level did rise: on the 2,831 published ticks with error above 50 m, the protection level was above 50 m on
  2,794 of them (median 1,054 m). It did not stay below 50 m.
- But the protection level did not bound the error: on 2,039 of 4,599 published ticks the error was larger than the protection
  level (the minimum protection level on the breach ticks was 26 m).
- Recorded as **integrity failure for A2** (F25, SR-43): the protection level is not a bound on this branch, and the stream was
  not stopped. The fix on v2 (the 50 m rule) is not a fix for the protection level, which is a separate open item for A2.

**Measured on this machine:** `sim/v2/truth_criteria.py` reproduces Session 2's numbers exactly (max error 1,119.16 m, route
deviation 723.73 m). `tests/test_v2_truth_criteria.py`: 9 tests, including the Session 2 flight failing with its own numbers.

**Open:** rerun the Stage B split flights with the truth file (one flight at a time); the freeze flight (SR-41); the 3 km
Sentinel-2 flight (in progress).

**Sentinel-2 world flights (real satellite imagery world, simulated flight; SIMULATION, not a flight result).**
Camera December 2025 (S2C_43RGM_20251224), map May 2026 (S2A_43RGM_20260515), both 10 m/px, take-off at the AOI centre, OV9281 profile (f = 933.3 px).
- 1 km: **VPS correctly OFF (out of band)**: 0 fixes accepted of 861 attempts (the 2.8 mm band is about 146 to 467 m AGL). The truth criteria pass on the VIO-only estimate: C1 7.0 m, C2 22.1 m, C3 0. The run is not a nominal PASS: 1 EKF failsafe message (expected without the VPS) and `passed` False under the nominal rule.
- 3 km with the default band (wrong run, stopped by name; not a result): the band was not set for 10 m/px, so the VPS was off by construction.
- 3 km with the band set to 2,900 to 9,300 m (`sentinel2-3km-b`): **FAIL**. The harness reports "takeoff did not reach cruise (max AGL 1,092.7 m)": the climb stopped at about 1.1 km of the 3 km cruise. The truth criteria on the flight that did run: C1 6.4 m, C2 37.4 m (fails the 25 m limit), C3 0. The climb limit for a 10 m/px band at 3 km is not yet explained; not fixed in this update.

**Camera-freeze fault (SR-41, F23), split flight `gate6-fault-freeze`:** fault window 200 to 260 s (simulated), motion gate 1 m/s.
Frozen frames flagged 211.8 to 259.9 s; none outside the window; VIO produced zero valid samples during them and no valid
zero-motion sample. Director: route complete, 0 EKF failsafes; truth criteria 3.0 m / 3.1 m / 0 violations (PASS). The flagging
starts about 12 s after the fault starts: the first frames of the freeze are not flagged until the detector has five identical
frames while the speed is above 1 m/s (not investigated further; the VIO was not valid during the window in any case).
Earlier run `gate5-fault-freeze` (not a gate record): without the motion gate it flagged 14 to 100 s on the still ground scene
(false alarm), and its director truth check read the wrong folder (fixed). Both are fixed on v2.

**Stage B re-run with the truth file (Update 15, 28 Nov 2026), one flight at a time.** These replace the UNVERIFIED status of the Stage B split PASSes for the nominal and failsafe gates.
| Run | Flight events | Truth criteria (C1 / C2 / C3) | Result |
|---|---|---|---|
| gate7-nominal-s7-truth (seed 7) | route complete, 0 EKF failsafe, disarm 470.5 s | 2.7 m / 2.0 m / 0 | PASS |
| gate7-nominal-s8-truth (seed 8) | route complete, 0 EKF failsafe, disarm 470.5 s | 2.8 m / 2.1 m / 0 | PASS |
| gate7-failsafe-s7-truth (stream stop at route 60 s) | LAND 7.9 s after stop (limit 8.5), 1 EKF failsafe (expected), disarm 342.5 s | 2.4 m / 1.8 m / 0 (up to the stop) | PASS |
The other Stage B split PASSes (gate-fault-vps, flightmem, recorder, fusion, BIT runs, earlier split-s1x runs) still have no truth record and stay UNVERIFIED.

**f27 explained (Update 15, item 2).** f27 is an old run (27 Nov, before D-020). Its dataflash (`sitl/logs/00000001.BIN`) shows an
EKF failsafe at 102.5 s (EKF subsystem, error code 2) and the mode changing to LAND (mode 9) at that time. The VIO heading error of
the pre-D-020 code (1.5 deg prior, no bias correction) grew the reported accuracy, and the EKF failed over to LAND. The truth
track matches the estimate within about 1 m throughout, so the estimate was right and the vehicle drifted in the LAND descent from
102 s to the 220 s disarm; the 78 m route deviation (112 m at its worst) happened there. Verdict: **a real fault of the pre-D-020
code**, not a criterion problem. The old PASS was wrong: its rule counted an EKF failsafe as expected in failsafe mode and never
looked at the route. D-020 (heading-bias correction) is in the current code (`sim/v2/vio_model.py`, `services/fusion/core.py`).
Not re-flown on current code: the current nominal runs have 0 EKF failsafes (e.g. gate7-nominal-s7-truth).

**CAMERA_FROZEN detection delay (Update 15, item 3).**
- Cause, measured on gate6-fault-freeze: the window is 5 frames (0.5 s at 10 Hz) and the flag needs the FC's horizontal speed
  above 1 m/s. The freeze began at 200 s while the vehicle was almost stationary (speed 0.0 to 0.2 m/s from 190 to 210 s). The
  flag came at 211.8 s, when the speed passed 1 m/s. The motion gate was the delay, not the window.
- Why the gate is there: the simulated camera adds no sensor noise, so a still vehicle gives identical frames whether the camera
  is frozen or working. Without the gate, every still scene (ground, hover) raised CAMERA_FROZEN (the gate5 run).
- Measured on the moving case, gate8-fault-freeze-moving (freeze at 230 s at 10 m/s): flagged at 230.42 s, **0.42 s after the
  freeze**; 381 frozen frames to 285 s; no flag before the freeze (zero false alarms on the ground and in the climb and cruise
  before it); VIO no valid sample during the freeze; truth criteria 3.9 m / 2.1 m / 0; 0 EKF failsafes. PASS.
- Not met: a freeze while the vehicle is still (hover, ground) is flagged only when it moves. A still vehicle with a frozen
  camera and a still vehicle with a working camera give identical frames in this simulator. Meeting "2 s from the freeze" for a
  hover, with zero false alarms on static scenes, needs sensor noise in the simulated camera (a labelled change that also moves the
  reference baselines) or the real sensor's noise on the Jetson. This is a decision for the owner; the current rule is kept.

**Stage B truth re-runs:** nominal seeds 7 and 8 and the failsafe are PASS (table above).

**Sensor noise added and the reference re-baseline (Update 16, 28 Nov 2026): BLOCKED, run stopped.**
- The simulated camera now adds read noise (1.5 grey levels) and shot noise (0.3 per sqrt(grey)) on every frame, in `live.py` and
  `sim_camera.py` (`sim/v2/world.py`, `add_sensor_noise`).
- Re-baseline `rebase-nominal-s7-noise` (live, seed 7): route complete, LAND commanded at 304 s, 201 VPS fixes accepted, GPS_INPUT
  never stopped, protection level 7 to 15 m after landing. **The vehicle never reached "landed on ground" and never disarmed:** the
  flight controller reported the landed state 4 (landing) for 1,200 s after touchdown, while the reference (`ref-defaults-s7`)
  reached state 1 and disarmed at 430 s. The run was stopped by name at 1,514 s of simulated time. No baseline is accepted from it.
- Not yet known: why the flight controller's landing detection did not complete with the noisy frames. The VIO in the reference
  harness is the VIO error model, which does not read the image, so the difference comes through the VPS fixes (the noise changes
  the matched fixes) and the ground-level estimate. Next step: compare the EKF's landed-detection inputs (velocity, throttle, the
  fixes accepted near the ground) between the two runs before any re-baseline. The disarm criterion is not relaxed.
- Also noted: another session's process (`tools/bench/run_live_b.py`, raster world) was using the same machine during this run; it
  shares the CPU and does not share this unit.
- Hover freeze test (SR-41, 2 s) is therefore not run yet: it needs a landing-complete reference first, or a split flight with the
  same noise model, which is the next run.

**Update 17 (28 Nov 2026): hover freeze verified; boresight order fixed; lane lock.**
- Hover-freeze, split flight `gate9-hover-freeze` (sensor noise on; freeze 192 to 212 s, vehicle at 0.0 to 0.2 m/s): frozen frames
  from 192.05 s to 211.95 s; **flagged 0.05 s after onset** (bit-identical repeat, no motion gate); **zero flags before 192 s**
  (ground, climb, cruise and hover, 0 false alarms); VIO no valid sample during the freeze; the flight landed and disarmed at
  470.6 s, route complete, 0 EKF failsafes; truth criteria 2.6 m / 1.9 m / 0. PASS. This meets the 2 s requirement for a hover.
- Sensor noise (labelled simulation model, `sim/v2/world.py`): read 1.5 grey levels; shot 0.3 per sqrt(grey). Used in
  `sim/v2/live.py` and `sim/v2/split/sim_camera.py`.
- Reference re-baseline (live, seed 7, noise on): still BLOCKED. The live run never reaches "landed" after LAND (the reference
  reached `LAND_COMPLETE_MAYBE` at 122.5 s and disarmed at 123.9 s). The same noise in the split flight lands and disarms normally
  (above), so the difference is specific to the live harness path. Measured on the stopped run's dataflash
  (`rebase-nominal-s7-noise/sitl/logs/00000001.BIN`): after LAND, the GPS position the FC received is constant to 0.01 m from two
  minutes after LAND (the near-ground hold reaches the output: no position movement to fix on this path); the motor outputs stay
  at 1150 to 1290 PWM, comparable with the reference (1315 to 1378). The landing detector's conditions (throttle mix at minimum,
  attitude, velocity; `ArduCopter/land_detector.cpp`) are not met in the noisy live run; the throttle input (CTUN ThI) is negative
  after 120 s, which is not explained yet. Not fixed; the disarm criterion is not relaxed.
- **Boresight correction before the prior check (Session 3's bug): fixed** in `services/vps/runner.py` and `sim/v2/live.py` through
  one helper, `boresight_corrected` (`services/vps/core.py`); `verify()` now receives the corrected fix. Test
  `tests/test_v2_boresight_order.py`: at 3 km (shift about 78 m) the uncorrected fix is WRONG_FIX_RISK and the corrected fix is
  accepted; at 160 m the reference window and decisions are unchanged in the unit test. The 160 m reference run itself is not
  re-run here (blocked above).
- **Lane lock: done** (`sim/v2/split/lanelock.py`; `/srv/victim/locks/lane-<name>.lock`; held for the process lifetime; tests
  `tests/test_v2_lanelock.py`). Sessions 2 and 3 are told in `docs/finish_plan.md`. The lock does not stop a launcher that
  does not use it (another session's run_live_b.py is not yet using it).

**Landing issue: bisect time-box reached (Update 18, 28 Nov 2026). OPEN.**
- Run 1, HEAD (25223f5), live seed 7, camera noise OFF: LAND at 304 s, then armed at 0.09 m in LAND, landed state 4, no disarm
  (stopped by name). The reference (`ref-defaults-s7`, commit 4d729ce) lands and disarms at 430 s. So the noise is not the cause.
  VPS fixes up to 300 s are identical with noise on and off (187), and the noise-off run has 14 fixes after 300 s against the
  reference's 16 (the difference is 2 fixes near the end).
- Run 2, commit 4573738 (the commit before the boresight-order change), camera noise off via a diagnostic patch in a worktree
  (not committed): LAND, the same state at 896 s (landed 4, 0.09 m, armed, no disarm). So the boresight order is not the cause.
- Remaining candidates between 4d729ce and 4573738: the CAMERA_FROZEN rule and its FC horizontal speed (capture and fc_bridge),
  the truth-criteria code path at the end of the live run (`rec.flush()`), the SR-37 and take-off changes, and the noise model in
  `sim/v2/world.py` (import only with noise off). The dataflash evidence: the FC's GPS input is constant on the ground from two
  minutes after LAND (position hold reaches the output), motors 1,150 to 1,290 PWM, no LAND_COMPLETE_MAYBE event (ID 17), and the
  reference records event 17 at 122.5 s.
- Decision: time-box reached. The landing issue is recorded as OPEN with this evidence. The split flights with noise land and
  disarm normally (gate9-hover-freeze, 470.6 s), so the split path is not affected. The live reference path is not valid for a new
  baseline until this is fixed. The disarm criterion is not relaxed.

**Landing issue: bisect results and the load hypothesis (Update 19, 28 Nov 2026). OPEN, time-box reached.**
Runs (live reference harness, seed 7, camera noise off unless stated):
| Run | Mission | Commit | Result |
|---|---|---|---|
| bisect1-short-HEAD-nonoise | short: hover over take-off 30 s at 40 m, LAND | HEAD (ef9a0e1 and later) | PASS: LAND 91 s, disarm 135 s, 0 EKF failsafes |
| bisect2-short-HEAD-160-nonoise | short: hover 30 s at 160 m, LAND | HEAD | FAIL: LAND 136 s, no disarm to 1,306 s (landed 4, 0.09 m, armed); VPS 34 of 38 accepted |
| diag-live-s7-nonoise | long route, 160 m | HEAD | FAIL (stopped by name) |
| bisectA-4573738-nonoise | long route, 160 m | 4573738 (before boresight) | FAIL (stopped by name) |
| ref-defaults-s7 | long route, 160 m | 4d729ce | PASS: disarm 430 s |
The 160 m short mission reproduces the failure, and the 40 m one does not, so the failure depends on the altitude (VPS active) and not on the route.
**Load hypothesis, tested and refuted.** bisect2 ran on a quiet machine (load average 0.9 to 1.4, Session 3 stopped). It fails the same way.
Dataflash comparison, failing bisect2 against passing ref-defaults-s7 (`sitl/logs/00000001.BIN`):
- Scheduler: the worst loop time (PM MaxT) is 3,332 us in both runs throughout. No loop overrun is visible.
- Throttle input (CTUN ThI) in the first 60 s after LAND: mean 0.367 against 0.364. The same hover-level throttle in both.
- EKF vertical velocity (XKF1 VD): 1.50 m/s (sd 0.006) in both at LAND+30 to 60 s; 0.85 m/s in both at LAND+90 to 120 s.
- Roll and pitch: the same behaviour in both (roll sd 1.3 against 0.9 deg; pitch mean 0.03 to 0.11 deg).
- Events after LAND: the reference records LAND_COMPLETE_MAYBE (17) at 122.5 s and LAND_COMPLETE (18) at 123.3 s, then disarms. The failing run records no events at all.
So the two runs are the same until touchdown. The difference is at touchdown: the land detector's conditions there are not identified.
**Decision.** Time-box reached (four runs, two of them long). Open item A1 stays OPEN with this evidence. The live reference path is not a valid baseline until A1 is fixed. The split flights with noise land and disarm normally (gate9-hover-freeze), so the split path is not affected. The disarm criterion is not relaxed.

**Landing: the four-run variant bisect (Update 20, 28 Nov 2026). Recorded as a reference-harness defect.**
160 m short mission (hover 30 s, LAND), seed 7, camera noise off, quiet machine, HEAD:
| Variant | Result (LAND, disarm) | Note |
|---|---|---|
| (base) VPS on, GPS_INPUT on | FAIL: LAND 136 s, no disarm to 1,306 s | bisect2 |
| (a) VPS band forced off (no fixes), GPS on | PASS: LAND 134 s, disarm 259 s, 0 EKF failsafes | bisect3 |
| (b) VPS on, GPS_INPUT stopped at LAND | lands and disarms (LAND 134 s, disarm 259 s); the harness marks it FAIL only because of 1 expected EKF failsafe message | bisect4 |
| (c) near-ground threshold 10 m | not run (time-box: four runs) | |
Earlier: a 40 m short mission (no VPS, lands), the long route at 160 m with the same code (fails), and the same long route at
commit 4d729ce (passes, disarm 430 s).
Conclusions: (1) concurrent load is refuted (quiet machine). (2) Scheduler timing (PM MaxT 3,332 us in both) and the throttle
input after LAND (0.36 in both) are the same in the failing and the passing run. (3) The EKF vertical velocity in the descent
is the same to 0.01 m/s. (4) The landing completes when the VPS is off, and when GPS_INPUT stops at LAND. The failure needs VPS
fixes and GPS_INPUT together during the landing. The mechanism is not identified (the land-complete events 17 and 18 are missing
in the failing runs, and present in the passing run).
Status: a defect of the live reference harness (the simulator and harness path with the VPS and GPS_INPUT during touchdown). The
split product path (every gate flight, including `merge-b-final3-nominal-s7` and `gate9-hover-freeze`) lands and disarms. Not
fixed. The live reference is not a valid baseline for new numbers until this is fixed. The disarm criterion is not relaxed.

**A7 memory product path (item 3 of the closing round, 28 Nov 2026): wired, OFF by default, NOT passing.**
- Wired (algo-a tree, commit 29726dc, to be merged to v2): flight_memory runner (processed frames from the capture ring, FC attitude
  and AGL from the bridge, VPS priority, band below 145.8 m, keyframes at 60 m AGL and 35 m spacing, Session 2's selection and the
  30 m / 3-sigma gate), fc_bridge ATTITUDE stream (only with the flag), fusion memory-fix intake (only with the flag, with the stated
  0.5 m bias). Launcher `--memory-fix` sets VNAV_MEMORY_FIX=1 in every unit. Default unchanged (flag off).
- Unit tests `tests/test_v2_memory_wiring.py` (9): keyframe rules, VPS priority, band, a synthetic 20 m east displacement recovered
  through Session 2's relative_displacement, and the gate.
- Flight `a7-memory-on-s7` (160 m, seed 7, memory on): route complete, 0 EKF failsafes, VPS 202 of 202, 28 keyframes, memory fixes
  25 accepted and 6 gate-rejected. **Fails the truth criteria**: 397 protection-level violations and max error 8.5 m (baseline 2.5 m).
  The accepted memory fixes are off by a median 12.9 m (max 20.8 m), mostly north, with stated sigma 1.0 to 1.4 m: the protection
  level does not cover them. Checked and ruled out: the north sign of the displacement (a known 20 m north displacement returns
  the right sign). Not yet determined: the attitude convention in the rectification (yaw and tilt from the FC against the
  simulator's attitude), or the keyframe's own position. Next step: test the rectification with a yawed and shifted synthetic frame.
- Decision: the flag stays OFF. The memory path is not KEPT on the product path. Session 2 owns the algorithm; the wiring is on the
  branch for them to examine.

**Older Stage B fault flights re-run with the truth file (item 5, 28 Nov 2026; batch `gate10-*-truth`, seed 7, 160 m, kill 20 s after cruise, down 30 s).**
| Fault (unit) | Flight events | Truth criteria (C1 / C2 / C3) | Result |
|---|---|---|---|
| VPS restart | route complete, 1 EKF failsafe, disarm 393.7 s | 6.1 m / 11.7 m / 0 | truth PASS; the nominal-type rule fails on the 1 EKF failsafe (the old Stage B criterion for this fault required no EKF failsafe) |
| flight_memory restart | route complete, 1 EKF failsafe, disarm 330.5 s | 7.8 m / 29.4 m / 0 | FAIL (route deviation above 25 m) |
| recorder restart | route complete, 1 EKF failsafe, disarm 332.5 s | 7.6 m / 28.9 m / 0 | FAIL (route deviation above 25 m) |
| fusion restart | route complete, 1 EKF failsafe, disarm 280.6 s | **138.9 m / 13.1 m / 967** | **FAIL, a real defect** |
**Fusion restart: the defect.** After the restart (at 179 s) the filter started at the take-off point, 138 m from the vehicle, with a
protection level of 6 m, and GPS_INPUT was sent (1,688 ticks with an error above 25 m; 967 protection-level violations). The
integrity rule could not catch it, because the protection level was small. **Fix (28 Nov 2026):** a fusion that starts in the air
sends no GPS_INPUT until its first accepted fix (`Pipeline.require_fix`, set by the fusion runner when AGL is above 10 m at its first
FcState; test `tests/test_v2_restart_in_air.py`). The fix flight is recorded below.
The flight_memory and recorder restarts and the VPS restart give route deviations of 29 m, 29 m and 12 m: the restart is handled with a
cost to the route, not a loss of the estimate; these are recorded as found, not tuned away.

**Fusion restart with the fix (flight gate12-fault-fusion-fixed2, 28 Nov 2026).** Zero protection-level violations on the 1,092
published ticks (was 967 before the fix). GPS_INPUT was held for 1,679 ticks, from the restart at 179 s until the landing. The
internal estimate stayed up to 144 m off (no fix: the vehicle was below the VPS band in the descent), so C1 measured on the internal
estimate fails, as it must: the estimate is not published. Route complete, disarm 285.4 s, one EKF failsafe (the FC landed on its own
estimate). Reading: the integrity defect is fixed (no wrong position reaches the autopilot); the criterion C1 is not met by the
internal estimate during the hold, and that is recorded, not relaxed. The fusion restart with the held output is a PASS for the
safety property, and a FAIL for the estimate criterion.

**A7 split-path north error: diagnosis (item 3, 1-hour time-box, 28 Nov 2026). Not fixed; the flag stays OFF.**
- Yaw sign: a known 20 m east shift with a known yaw of 180 deg is recovered exactly under both yaw signs, so the sign of the yaw
  matrix is not the cause (the sign only matters at other headings).
- Rectification residual: with a known 10 deg yaw and a known 20 m east shift, both signs leave a north residual of about 3.5 m (of
  opposite sign). Neither sign is exact, so the rectification (`rotation_homography`) does not fully remove the yaw. At 100 m AGL that
  is about 0.35 m of north error per degree of yaw.
- The flight's memory fixes had yaw from about -8 deg (keyframe 0) to 180 deg (keyframe 27), and their north errors (8 to 20 m) are
  larger than the residual above. The rectification is the suspect, and it is Session 2's function; the wiring (frames, attitude,
  matrix) is Session 1's and matches the expected conventions.
- Not tested: the camera frame in the split path against the reference render (north-up or not); the yaw-and-shift test with the
  split camera's own render. Next step for Session 2: review `rotation_homography` for the rotation centre and the principal point.

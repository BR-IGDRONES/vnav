# Finish plan

**Standing rule (28 Nov 2026, from the owner): never stop to ask whether to continue.** Work through every item and every time-box
until it is complete, or the time-box is truly used up. Stop ONLY for a STOP item: system package installs, anything touching the
Jetson or real hardware, licences, money. When a time-box runs out, record where it stands and move straight to the next item.

# VNAV v2 finish plan (Stages B to E) — written 27 Nov 2026

Read with: `docs/status.md` (RESUME HERE), `docs/phase2_gate.md`, `docs/decisions.md`. After any context compaction,
re-read those three first.

## Operating rules (apply to every step)
- Two tracks while SITL runs: Track 1 = the SITL run and its diagnosis; Track 2 = code for the next step. Never idle while SITL runs.
- Named systemd user units only (`systemd-run --user --unit=vnav-<name>`); stop a unit only by name. No kills by PID or pattern.
- Never relax a criterion. A failed gate is recorded with its numbers, fixed at the cause, and rerun.
- Never send a fabricated measurement. Unmeasured fields are sentinels and marked ignored (D-025).
- Honest labels on every number: SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (or image VIO), VPS machine, not a flight result.
- Nothing is sent to a real flight controller. No arming check and no failsafe is disabled. No secrets in git. No file over 50 MB.
- Never move or delete a tag. Plain commit messages, no co-author trailer. Commit after each step; push after each stage.
- Every result file records: code commit, mode (error-model or image VIO), boresight setting, speed-up, seed.
- Before every push: `gh auth status` must show BR-IGDRONES as the active account; if not, `gh auth switch --hostname github.com --user BR-IGDRONES`.
- Origin URL: https://BR-IGDRONES@github.com/BR-IGDRONES/vnav.git. The gh credential helper selects the ACTIVE account's token,
  not the URL's user, so the repo-local helper in .git/config (credential.https://github.com.helper) asks for
  `gh auth token --user BR-IGDRONES` explicitly. Check with a dry-run push before pushing.
- Repo-local git identity: "IG Defence VNAV" <239567890+BR-IGDRONES@users.noreply.github.com>. Existing commits are not rewritten.
- Parallel SITL lanes: up to 3, only when the speed headroom allows (sim time per wall time, measured and recorded).

## Time-box
A diagnosed SITL problem gets three diagnosed runs. If it is not solved, write the findings into `docs/phase2_gate.md` as an
open item with evidence, and move on. Return to it with the Stage D algorithm work that changes the cause.

## Stage B: services running as processes (finish)
B1. Runners for the ten remaining services on the shared runner and bus: capture, imu, vio, vps, map, flight_memory,
    recorder, supervisor, gcs_status, web_view. capture and imu take frames and samples from the simulator through the
    same interfaces the Jetson camera and IMU will use. Unit test each (startup, heartbeat, degradation, clean shutdown).
B2. Phase 2 nominal (seeds 7 and 8) and failsafe gates with all services as separate processes under systemd user units.
    The harness provides only the simulated camera, IMU and SITL link. Same strict criteria. Fast-path latency end to end
    (capture to GPS_INPUT, median and p99), recorded.
B3. Fault injection mid-flight:
    - kill vps, flight_memory, recorder: GPS_INPUT continues, no EKF failsafe, the ladder reports the degradation correctly;
    - kill fusion: GPS_INPUT stops, the FC falls to its own failsafe and lands;
    - restart each killed service and show recovery.
B4. Pre-flight BIT against SITL: passes when healthy; fails with the right reason for each injected fault: camera stalled,
    no IMU, map not covering the route, wrong ArduPilot parameter, no FC link, service unhealthy.
B5. Coverage: at least 85 % in libs/vnav_core and services/fusion. Installer re-run on the final tree.
B6. Update docs/phase2_gate.md with every Stage B criterion and its evidence. Push.

Gate B: B1 to B5 pass with evidence.

## Stage C: honest benchmark (v2 baseline)
C1. Bands: 250 m, 1 km, 3 km, 6 km (the synthetic world must cover them with the matching texture scale).
C2. Haze, look-alike map (N-2), short-loss recovery (N-3), outbound-with-GPS then return-without-GPS.
C3. Every failure-matrix row F1 to F22 by fault injection, with its pass/fail criterion from `docs/hazard_analysis.md`.
C4. Metrics: error median, p95, max; coverage and NEES; VPS acceptance; wrong-fix count (target 0); protection-level
    violations (target 0); latency median and p99; CPU and memory; EKF failsafe count; ladder transitions.
C5. Run in both VIO modes (error model and image VIO). This is the v2 BASELINE. Report honestly, even if poor.
C6. Push. Parallel lanes where headroom allows.

Gate C: the benchmark runs complete in both modes, with results recorded (a poor baseline is an acceptable result).

## Stage D: algorithms, in safety order
Each item is measured against the Stage C baseline. Keep a change only if it is a real improvement with no safety regression.
D1. A5 VIO with IMU: simulated IMU at 200 Hz or more from SITL truth, clean timestamps, stated noise and bias model;
    IMU-aided rotation and range-aided scale; OpenVINS behind the VIO interface for comparison.
    Gate: image-VIO nominal flight with zero EKF failsafes, including the descent below the VPS band.
D2. A7 flight memory: climb keyframes (known start, GPS-tagged); match on the descent and approach; teach-and-repeat return.
    Show that the descent below the VPS band uses it.
D3. A1 geometry: online boresight estimation (removes the assumed 0.2 deg calibration); ground normalisation; PnP with
    MAGSAC++ and DEM ray casting; grazing-angle and roughness rejection.
    Gate: honest 1.5 deg boresight flight with zero EKF failsafes and zero wrong fixes.
D4. A2 integrity: fault detection and exclusion; protection levels calibrated on the benchmark; alert limits per phase.
D5. A8 ladder, run-time assurance, ArduPilot configuration: EKF3 source sets, RC option 90, a Lua switching script,
    dead-reckoning failsafe. Every failure-matrix row passing.
D6. A6 GTSAM factor graph; the particle filter stays for initialisation and recovery.
D7. A3 learned matchers: ALIKED with LightGlue, XFeat with LighterGlue, LoFTR outdoor; ONNX on the VPS. TensorRT code written,
    marked UNTESTED until the Jetson.
D8. A4 retrieval, map pyramid, recovery search.
D9. A9 auto-calibration from wrong intrinsics.
D10. A10 profiling; C++ hot paths only where profiling proves the need.

Gate D: every adopted change has its before and after numbers in `docs/results_summary.md` and `docs/health_board.md`.

## Stage E: edge cases, check twice, hand off
E1. Edge-case table in `docs/open_items.md`: every item from the brief (night, haze, clouds, sun glint, shadows, water,
    featureless and repetitive terrain, stale map, motion blur, wind, aggressive manoeuvres, takeoff and landing, crossing
    altitude bands, map edge, DEM error, lens dirt or fog, partial occlusion, vibration, thermal throttling, service crash,
    Jetson reboot mid-flight, clock jumps, IMU saturation, rangefinder spikes, GPS spoofing, GPS returning, MAVLink loss,
    FC reboot, low battery in recovery, geofence) has a named test ID, or is marked Jetson-only or needs-hardware.
E2. Full test suite and full benchmark, run twice; results must agree.
E3. Self-review against `docs/system_design_v2.md` and `docs/hazard_analysis.md`: every decision implemented or listed open; every
    failure row has a passing test, an FMEA entry and a requirement; no TODO in flight services; licences complete;
    traceability check passes.
E4. Write `docs/jetson_handoff.md`, the operator manual, the maintainer guide and the Jetson install guide.
E5. Update `docs/results_summary.md`, `docs/health_board.md`, `docs/today_summary.md` (EOD report format).
E6. Tag v2.0-rc1 ONLY if every gate passed. Otherwise push and list exactly what failed.

## Definition of done (software, before the Jetson)
- Stages B to E gates passed with evidence.
- All 12 services running as separate processes in SITL.
- Zero wrong fixes and zero EKF failsafes in nominal honest-simulation flights, in both VIO modes.
- Every failure-matrix row passing.
- Edge-case table complete.
- Handoff written.
Anything that needs real hardware is listed, not claimed.

## Parallel sessions on this VPS (recorded 28 Nov 2026)
Three Claude Code sessions work in parallel on this machine, each in its own git worktree, never on another's branch:
- Session 1 (INTEGRATION): branch `v2` (this repo, `~/vnav2`). SITL ports 5760-5799. Systemd unit names `vnav-s1x-*`.
  Owns the merge of `algo-a` and `algo-b` into `v2` and Stage E.
- Session 2 (algorithms A): branch `algo-a`. SITL ports 5800-5839. Unit names `vnav-a-*`.
- Session 3 (algorithms B): branch `algo-b`. SITL ports 5840-5879. Unit names `vnav-b-*`.
Rules: never touch another session's branch, ports or units. At most ONE SITL flight at a time in this session. A session
merges into `v2` only through Session 1, after the nominal gate reruns green. Results from another session are used only
after they are merged and gated here.

## Flight-controller configuration rule (decided 28 Nov 2026, evidence: docs/phase2_gate.md Update 7)
- GPS1_TYPE and the other source parameters (SIM_GPS1_ENABLE, GPS1_DELAY_MS, EK3_SRC1_POSZ, EK3_SRC1_VELZ) take effect only
  after a reboot of the flight controller. Setting them at run time does not re-initialise the GPS driver.
- Operator procedure (aircraft and SITL): set the parameters, then reboot the flight controller, then wait for the link.
- Pre-flight BIT must confirm the ACTIVE GPS driver is the MAVLink one (GPS_RAW_INT fix type and satellite count match what
  fc_bridge is sending) before arming is allowed. A mismatch is a named no-go (GPS_DRIVER_WRONG).

## Rule for scripted edits (decided 28 Nov 2026)
Every scripted text replacement (python or sed used to change code) must assert that it matched EXACTLY the expected number
of times and fail loudly otherwise. A replacement that matches nothing is a silent no-op, and it was found this way once:
the flight-link reader never mapped COMMAND_ACK, PARAM_VALUE or TIMESYNC because an earlier replace matched no text.
After every scripted edit, grep for the new identifier and check the count.

## Message rule (decided 28 Nov 2026)
A message consisting only of "continue" (or "continue per plan") is accepted without the [S1] tag. Any message that contains
instructions still needs the [S1] tag.

## Operator procedure additions (28 Nov 2026)
1. Connect the companion to TELEM2 (a non-zero channel). Do not connect USB in flight.
2. Provision the signing key once, on the ground, disarmed (sim/v2/split/provision.py equivalent on the aircraft).
3. Set the source parameters (GPS1_TYPE 14 and the others in docs/system_design_v2.md), reboot the flight controller.
4. Start the companion; the BIT must read GO (channel, key, single client, GPS driver) before arming is allowed.

## For Session 3 (algo-b): on v2 now (28 Nov 2026)
- The climb wait is an option in sim/v2/live.py: `--climb-timeout-s SECONDS` (explicit) or `--climb-timeout-scaled` (90 s plus
  0.5 s per metre of cruise above 100 m). The default is still 90 s, so the reference runs are unchanged. Use the option
  instead of changing the climb speed.
- Your matcher backends (ALIKED/XFeat ONNX, TensorRT code marked untested), retrieval, lane-guard and bench tools are merged into
  v2 as OPTIONAL components. SIFT is still the default (tests/test_v2_default_matcher.py). A PyTorch test skips with a stated
  reason in this environment.
- Session 2's pipeline change (algo-a) is NOT merged yet: it is reviewed when algo-a reports KEPT (see below).

## For Session 3 (algo-b): harness options on v2 (28 Nov 2026)
- sim/v2/live.py now takes: `--world raster --world-camera-npy --world-camera-grid [--world-map-npy --world-map-grid]
  [--world-takeoff-utm x,y]` (real imagery; the take-off point defaults to the AOI centre), `--camera-profile` (ov9281-2p8 is the
  default; ar0234-6/12/25 need `--vps-band-min` and `--vps-band-max`), `--map-pixel-m` (synthetic world; default 0.5), and
  `--climb-timeout-s` / `--climb-timeout-scaled` (climb limit). Defaults reproduce the reference; the result file records the
  world, profile, focal length, map pixel size and VPS band.
- The take-off georeference check (SR-11) is in the reference harness as well: after a failed first fix every later fix is
  refused, and the estimate coasts into the integrity rule.
- Your Sentinel-2 scenes: sim/v2/world_raster.py (RasterWorld). Its take-off point is inside the AOI by default.

## Truth-based pass criteria are on v2 (28 Nov 2026)
Note for Session 2 (algo-a) and Session 3 (algo-b). Every flight pass now also needs three truth-based criteria
(`sim/v2/truth_criteria.py`; simulation only): max horizontal estimate error vs truth at most 25 m; max true route deviation at
most 25 m; zero protection-level violations (error above the reported protection level on published GPS_INPUT ticks). Failsafe
runs are judged up to the injected stream stop. A run that passes its flight events but fails these is a FAIL.
- Session 2: your A+B flight (`optAB_s7`) fails them (1,119 m error, 724 m off route, 2,039 protection-level violations). Also:
  your branch has no protection-level alert limit (`gps_input_fields` in `services/fc_bridge/core.py` on algo-a, commit ae6af06);
  the 50 m rule is on v2. Recorded as an A2 integrity failure (F25, SR-43). Your next KEEP needs C1 to C3 on the same harness.
  The truth criteria come from `sim/v2/live.py` (`inputs_outputs.jsonl`) and are on v2 from this commit.
- Session 3: your split and reference flights will be judged the same way. For the Sentinel-2 world (`--world raster`) the
  simulator truth is the simulated flight; C1 to C3 apply unchanged.

## Lane lock for every SITL launcher (28 Nov 2026)
Tell Sessions 2 and 3: every launcher that starts SITL must take its lane's lock first. Use
`sim.v2.split.lanelock.hold_lane(port, tag=...)` (`sim/v2/split/lanelock.py`). It takes an exclusive file lock at
`/srv/victim/locks/lane-<integration|algo-a|algo-b>.lock` and holds it until the process exits. A second launch on the same lane
raises `LaneBusy` and starts nothing. The kernel releases the lock on a crash, so no stale lock can block a lane.
- Session 1 (integration, 5760-5799): `sim/v2/split/launch.py` and `sim/v2/live.py` already take it.
- Session 2 (algo-a, 5800-5839) and Session 3 (algo-b, 5840-5879): please add `hold_lane(<your first port>, tag=...)` to your
  launchers (including `tools/bench/run_live_b.py`) before they start SITL. Until you do, the lock does not protect your lane.

## Lane lock: how a bench script that runs the reference harness must use it (28 Nov 2026)
- The reference harness (`sim/v2/live.py`) takes the integration lane (5760) only when it runs as a standalone program.
- A bench script that runs the harness in its own process (for example `tools/bench/run_live_b.py`, algo-b's lane 5840) must take
  its own lane lock first with `hold_lane(<its port>)`, then set `VNAV_LANE_HELD=1` in its environment before the harness runs.
  Without `VNAV_LANE_HELD=1` the harness takes the integration lane, and a Session 1 flight is refused while that bench run lives.
- Session 3: please add these two lines to your launcher once you next change it (the fix is on v2 from this commit; the process
  that started before the fix still holds the integration lane until it exits).

## VPS map window: shared function (28 Nov 2026), for Session 3
- The map window around the prior is now sized by one function, `map_window_half_m` in `services/vps/matcher.py`, used by the VPS
  body and by `sim/v2/live.py` (the 400 m cap in live.py is gone). Footprint half-width plus 6 sigma, capped at 2000 m, only where
  it is larger than the old 3 sigma + 109 m window. At 160 m with the reference prior sigma (under 18 m) the window is unchanged.
- Your 3 km runs: pass `agl_m` and the image width to `map_window_half_m` (or use `SiftTileMatcher.window_half_m(sigma, agl, width)`).
- Take-off check (SR-37): median of the first five accepted fixes; the limit is three sigma of the expected fix accuracy (at least
  10 m); fixes are used while pending; MAP_OFFSET refuses all later fixes. A 30 m shift is caught at 160 m; at 3 km it is a stated
  limit (see open item A0).

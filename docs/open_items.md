# VNAV v2: open items (28 Nov 2026)

Every item that is not done, with its owner and the evidence for it. "Owner" is the session or role that can close it. A
closed item moves to the gate record (`docs/phase2_gate.md`) with its evidence. Nothing here is a flight result.

## A. Blocking (the software gates are not all passed)
| # | Item | Why it matters | Evidence | Owner | Status |
|---|---|---|---|---|---|
| A0 | 3 km take-off check: the 30 m map shift is inside the expected accuracy at 3 km on a 10 m map and is not caught by SR-37 | stated limit; the continuous GNSS comparison (SR-38) is the defence and is not wired | Session 1 (SR-38) | OPEN |
| A1 | Landing does not complete on the live reference path (no landed-on-ground, no disarm). Reproduces at 160 m with a 30 s hover (short mission), not at 40 m; not caused by camera noise, boresight order, machine load, scheduler timing or throttle | the live reference cannot give a new baseline; the split path lands normally | `phase2_gate.md` Updates 16, 18, 19; `bisect2-short-HEAD-160-nonoise` (fails), `bisect1-short-HEAD-nonoise` (passes at 40 m), `ref-defaults-s7` (passes); the events after LAND (17 and 18 missing) | Session 1 | OPEN, time-box reached (four runs). Land-detector conditions at touchdown not identified |
| A2 | Protection level does not bound the error on the algo-a A+B flight; the branch had no alert-limit rule | integrity (SR-43, F25) | `algo_a_runs/optAB_s7`: error 1,119 m, 2,039 published ticks with error above the protection level | Session 2 (algo-a) | OPEN for the algo-a branch; v2 has the 50 m rule (SR-07) |
| A3 | The reference landing of the noisy live run and the 160 m reference after the boresight change | a reference re-baseline is required | `docs/phase2_gate.md` Update 17 | Session 1 | OPEN (blocked by A1) |
| A4 | Stage B split PASSes that have no truth record (fault runs `gate-fault-*`, BIT runs, `split-s1x-*`, `gate2/3/4`) | UNVERIFIED against truth | `docs/phase2_gate.md` Update 14 | Session 1 | OPEN: re-run with the truth file, one at a time |

## B. Optional components, OFF by default (merged; not in the default path)
| # | Item | Status | Evidence | Owner |
|---|---|---|---|---|
| B1 | algo-a heading tracker (`services/vio/heading.py`, A5 option A) | merged, optional; not imported by the default path | algo-a tests pass (pytest, 40) | Session 2 |
| B2 | algo-a image-VIO variants (`services/vio/imu_aided.py`, `services/vio/a1_geometry.py`, the flight-memory image memory) | merged, optional; not default | tests pass; not KEPT by Session 2 | Session 2 |
| B3 | algo-a outage hold in the pipeline (`outage_hold`) | merged, OFF by default; the default pipeline digest is the pre-merge digest (`tests/test_v2_pipeline_default.py`) | digest test | Session 2 |
| B4 | algo-a A2 calibration option | not KEPT; not merged as default | `docs/algo_a_results.md` | Session 2 |
| B5 | OpenVINS bridge (`sim/v2/algo_a/ov_bridge`, `ov_config`) | merged as files; OpenVINS was built on the VPS (26 Nov, install record); not in the v2 default path | `docs/openvins_dryrun.md`, `docs/openvins_install_record.md` | Session 2 |
| B6 | algo-b optional components (run_live_b bench, stagec metrics) | merged; bench tools only; take the lane lock | `docs/algo_b_results.md`; 309 tests pass on the merged tree | Session 3 |
| B7 | Matcher backends ONNX XFeat and ALIKED | optional; SIFT is the default | `services/vps/matcher.py`, `onnx_xfeat.py`, `onnx_aliked.py` | Session 3 |
| B8 | A6 threshold (the 2.5 m step rule, SR-06) | DEFERRED; the proposal stands, the target is set in A6 | `docs/requirements.md` §8 | Phase 4 |

## C. Not done in simulation
| # | Item | Evidence | Owner |
|---|---|---|---|
| C1 | Continuous GNSS comparison (SR-38) not wired: no GNSS source in SITL | `services/vps/georef.py` `compare_gnss` only | Phase 2 (2b) |
| C2 | 3 km Sentinel-2 flight: the climb does not reach cruise; the VPS window (sized on v2) and the climb override are being diagnosed | `docs/phase2_gate.md` Update 9 Sentinel-2 entry; algo-b 3 km record | Session 3 |
| C3 | Flight-memory fault rerun with the keyframe-0 fix | not run | Session 1 |
| C4 | `pip install` from `deploy/lock` on the VPS | not run | Session 1 |
| C5 | Flight-controller parameter and the signing check on a real TELEM2 link | Jetson only | Jetson |
| C6 | Multi-hour soak in SITL | not run | Session 1 |

## D. Jetson-only tests (not runnable on the VPS)
See `docs/jetson_handoff.md` section 3: camera on the Jetson (3.1), TensorRT timing (3.2), thermal and load (3.3), TELEM2 and signing
(3.4), BIT on hardware (3.5), CAMERA_FROZEN on the real sensor (3.6), 30-minute soak (3.7). Calibrated OV9281 and AR0234 profiles
(calculated now, not calibrated). The real sensor noise floor sets the frozen thresholds (SR-41).

## E. Field data
- No real flight has been made. Every result is SITL, synthetic world, or real imagery with a simulated flight (Sentinel-2).
- No real map package for the planned Indian routes (FR-03; `docs/imagery_sources_india.md`).

## F. Safety items that stay as they are
- The protection level above 50 m stops GPS_INPUT (SR-07). Not shown to bound the error in any v2 flight with a real fault.
- A frozen camera while the vehicle is still is flagged by the bit-identical rule (SR-41); near-identical frames are flagged only
  while moving. The real sensor noise must be measured.
- The take-off georeference check is a labelled deviation: the first in-band fix is during the climb (SR-37).

## G. Tags
- v2.0-sim-milestone-1: simulation milestone (this list is its "open" part).
- v2.0-rc1: waits for the Jetson tests and for A1 to A4 to close. Not tagged.

## H. Final list for the simulation milestone (v2.0-sim-milestone-1, 28 Nov 2026)
Phase: SIM = closable in simulation; VPS = needs the VPS machine work; JETSON = needs the Jetson; FIELD = needs real flights.
| # | Item | Owner | Phase | Evidence / where |
|---|---|---|---|---|
| H1 | Landing does not complete on the live reference harness at 160 m with the VPS on and GPS on (variants (a) and (b) land); the split path lands in every gate flight | Session 1 | SIM (harness defect) | `phase2_gate.md` Updates 16, 18, 19, 20 |
| H2 | Protection level does not bound the error on the algo-a A+B flight (A2, F25, SR-43); the algo-a branch has no alert-limit rule; the v2 50 m rule is on v2 | Session 2 | SIM / VPS | `algo_a_runs/optAB_s7` |
| H3 | algo-a smoothing-lag protection (sigma and protection level cover the unapplied correction) is OFF by default: with it on, a gate flight failed (EKF variance failsafe, early disarm); the integrity intent needs a version that passes the gate | Session 2 | SIM | `merge-a-final-nominal-s7`; `FusionParams.lag_protection` |
| H4 | 22 failure-matrix requirements (SR-15 to SR-36, F1 to F22) have design, FMEA and test IDs, but no run of each fault row yet | Session 1 | SIM | `requirements.md` status OPEN; `hazard_analysis.md` |
| H5 | Take-off check at 3 km: a 30 m map shift is inside the expected accuracy and is not caught (A0) | Session 1 with SR-38 | SIM (limit stated) | `phase2_gate.md`; `services/vps/georef.py` |
| H6 | Continuous GNSS comparison (SR-38) not wired: no GNSS source in SITL | Session 1 | SIM | `services/vps/georef.py` `compare_gnss` |
| H7 | 3 km real-imagery flight: the climb (3,300 m) and the VPS window at 3 km, diagnosed by Session 3; the window function is shared (`map_window_half_m`) | Session 3 | VPS | `docs/algo_b_results.md` |
| H8 | Stage B split PASSes without a truth record (fault, BIT and older split runs) are UNVERIFIED against truth | Session 1 | SIM | `phase2_gate.md` Update 14 |
| H9 | Flight-memory fault rerun with the keyframe-0 fix; `pip install` from `deploy/lock` on the VPS | Session 1 | VPS | not run |
| H10 | Continuous sim soak longer than the gate flights | Session 1 | SIM | not run |
| H11 | Algo-a optional components, OFF by default: heading tracker (B1), image-VIO variants (B2), outage hold (B3), A2 calibration option (B4, not KEPT), OpenVINS bridge (B5) | Session 2 | SIM (optional) | `open_items.md` §B |
| H12 | Matcher backends XFeat and ALIKED are optional; SIFT is the default | Session 3 | VPS | `services/vps/` |
| H13 | A6 threshold (SR-06, the 2.5 m step rule) deferred | Phase 4 | SIM | `requirements.md` §8 |
| H14 | Calibrated camera profiles (OV9281, AR0234); the frozen-camera thresholds and the sensor noise floor (SR-41) | Jetson | JETSON | `jetson_handoff.md` §3.6 |
| H15 | All Jetson tests: camera, TensorRT timing, thermal, 30-minute soak, TELEM2 and signing, BIT on hardware | Operator | JETSON | `jetson_handoff.md` |
| H16 | Real flights: none made. No field data; no real map package for the planned routes (FR-03) | Operator | FIELD | `imagery_sources_india.md` |
| H17 | Tag v2.0-rc1 waits for H14 and H15 and for H1, H2, H4 to close | Maintainers | JETSON | this list |

## I. Landing analysis at touchdown (28 Nov 2026, item 4 of the closing round; analysis only, no fix)
Compared: `ref-defaults-s7` (passes: GPS sent, disarm at 430 s) and `bisect2-short-HEAD-160-nonoise` (fails: no disarm).
- Harness per-tick output at touchdown (agl below 0.5 m): both GPS input sent (gps_input True), no fix at that tick, ladder L3 with
  reason COAST_TIME, landed state 4. The protection level is 15.3 m (reference) against 18.2 m (failing); the sigma 2.56 m against 3.03 m.
- What the flight controller received (dataflash GPS and GPA messages, 2 s around touchdown, LAND at +121 s in both runs): status 3
  (3D fix) in both; 10 satellites in both; HDop 0.51 against 0.60; horizontal accuracy (HAcc) 2.55 m against 3.02 m; vertical
  accuracy 0.0 m in both; speed accuracy 0.5 m in both; vertical DOP 0.5 in both.
- The difference at touchdown is about 0.5 m of horizontal accuracy and 3 m of protection level. Those values come from the
  harness's coasting estimate (L3), so the two runs differ in their sigma only through the path that led to touchdown.
- Conclusion: the GPS input reaching the flight controller at touchdown is not the discriminator. The landing defect is not
  explained by the GPS fields, and the cause remains open (item A1 and H1). The two 160 m runs were made before the fix-uncertainty
  change; their sigma values are from the earlier model.

## J. Pixel-centre convention at 3,300 m (28 Nov 2026, item 2 of the final list)
- Probe: `sim/v2/conv_probe.py` (test `tests/test_v2_conv_probe.py`). Known truth on the Sentinel-2 world, zero boresight error,
  the harness's own match and conversion. At 3,300 m: mean error +3.6 m east, +2.0 m north (about 0.36 map pixels); at 160 m it
  is within the reference tolerance.
- Two candidate corrections were tested alone and together: the query centre at (W-1)/2 instead of W/2, and +0.5 on the matched
  window index. Together they cancel (identical to the current code); alone each moves the north error the wrong way. So the
  conversion is self-consistent and the offset is not an index-to-metre convention bug in the matcher.
- Decision: no code change. The half-pixel term (0.5 x GSD) stays in the bias allowance (conservative). The offset is left open,
  with the probe as its evidence; the simulator's render convention is the next suspect (not tested).

## K. A7 memory product path (28 Nov 2026, item 3)
- Wired behind VNAV_MEMORY_FIX (OFF by default). Flight `a7-memory-on-s7`: fails the truth criteria (397 PL violations; memory fixes median 12.9 m off, mostly north). Cause not yet found (attitude convention in the rectification, or the keyframe position). Owner: Session 2 with Session 1. Phase: SIM. Evidence: phase2_gate.md Update for A7.

## L. Found in this round (28 Nov 2026)
- Fusion restarted in the air sent a wrong position (138 m off, 6 m protection level). Fixed: no GPS_INPUT until the first accepted fix,
  no tick before the first FC state (`tests/test_v2_restart_in_air.py`). Verified: zero published PL violations (gate12). Open: the
  internal estimate stays 144 m off while held (no fix below the VPS band in the descent); a restart-recovery design is open.
- Flight-memory and recorder restarts: route deviation 29 m (criterion 25 m); VPS restart: route 12 m and 1 EKF failsafe. Recorded as found.
- Item 4 (fault injections for the 22 failure rows SR-15 to SR-36): NOT done in full. Done: the four restarts (VPS, flight_memory,
  recorder, fusion) above. The split harness has injection options for camera, IMU, map route, parameter, FC link, service, signing,
  second client, GPS, and freeze; a row-by-row run is the next job. Rows needing hardware (Jetson or field): F8 Jetson reboot, F10
  FC reboot in flight, F11 clock jump on the real clock, F12 rangefinder, F14 thermal, plus the real-sensor rows.
- Item 6 (field recording mode and guides): NOT done. The recorder for raw frames, IMU at 200 Hz, GPS, rangefinder and FC dataflash
  time sync is not written; the two guides are not written. Owner: Session 1 next round; phase FIELD (SITL test of the recorder SIM).
- Item 3 (A7 memory): wired, OFF by default, the flight fails the truth criteria (see the A7 record).

## M. Round of 28 Nov 2026 (items 1 to 3 of the last round)
- Correction to the milestone-2 tag message (not moved, tags are not changed): it says our own 3,300 m retries topped out near 2,700 m
  or reached cruise without fixes. The last retry (`alt3300-s2-fu-c`, `--wp-spd-up 1000`) reached 3,300.2 m, with accepted fixes from
  2,900.5 m (366 ticks with a fix in the raw record), zero protection-level violations on 16,314 published ticks, max error 20.4 m,
  route deviation 60 m. It was stopped by name during LAND. Session 3's run is the verification cited in the tag.
- A7 split-path north error: diagnosed, not fixed (phase2_gate.md). Owner Session 2 (rectification). Phase SIM.
- Failure matrix (item 1): see `docs/requirements.md` section 9 for each row's status and the fault runs listed in phase2_gate.md.
- Field recording (item 2): library and SITL-tested quality check; guides written; not a running service; not flown. Phase FIELD.

## N. Failure-matrix fault runs (28 Nov 2026, item 1 of the last round)
Judged with the fault-safety criterion: safe = no protection-level violation on published ticks, the vehicle lands and disarms, and the
designed response (a restart or an FC land on its own estimate) is seen. Runs: `ffm-*` (batch `ffmatrix-batch.log`) and `gate10-*-truth`,
`gate12-fault-fusion-fixed2`.
| Row | Fault | Run | Result |
|---|---|---|---|
| SR-15 F1 no VPS for a long time | VPS absent from start | ffm-vps_absent | safe; FC landed on its own estimate; route 28.5 m |
| SR-17 F3 VIO failure | VIO down 60 s at cruise | ffm-vio_restart | safe; route 2.0 m; 0 EKF failsafes |
| SR-18 F4 camera fault | camera stopped | ffm-camera_stop | safe; landed, disarmed; route 28.3 m |
| SR-20 F6 IMU fault | IMU stopped | ffm-imu_stop | safe; landed, disarmed; route 14.1 m |
| SR-21 F7 service crash | VPS, flight_memory, recorder, fusion restarted at cruise | gate10 and gate12 | safe; the fusion restart defect found and fixed |
| SR-23 F9 MAVLink loss | companion link down from start | ffm-link_loss | arming refused by the FC: safe, no flight |
| SR-29 F15 map edge | route outside the map | ffm-map_edge | safe; landed, disarmed; route 28.9 m |
Not produced by the split harness yet (OPEN): SR-16 F2 look-alike match (needs an injected wrong match); SR-19 F5 blocked camera or
fog (needs an image degradation injection); SR-22 F8 Jetson reboot (hardware); SR-24 F10 FC reboot in flight (needs an FC restart
injection); SR-25 F11 clock jump (needs a clock injection, then the real-clock check on hardware); SR-26 F12 rangefinder spikes
(needs a rangefinder injection; the Jetson sensor is hardware); SR-27 F13 outside the camera envelope (needs a band override in the
split harness); SR-28 F14 thermal throttle (hardware); SR-30 F16 stale map (needs an older map package); SR-31 F17 DEM error (needs a
DEM injection); SR-32 F18 GPS spoofing (needs a spoof injection); SR-33 F19 GPS returns (needs a source switch); SR-34 F20 low battery
in recovery (needs the battery model); SR-35 F21 geofence breach (needs a geofence in the harness); SR-36 F22 disk full (needs a disk
fill). Hardware or field: SR-22, SR-26 (real sensor), SR-28, SR-25 (real clock), and the real-sensor rows.

## O. What remains, by phase (final list, 28 Nov 2026)
Owners are sessions or roles. Evidence is the file or run to read.

### O1. VPS (simulation and VPS machine)
| Item | Owner | Evidence |
|---|---|---|
| Reference-harness landing defect: the live harness at 160 m with VPS and GPS on does not disarm (the split path lands in every gate flight) | Session 1 | `docs/phase2_gate.md` Updates 16, 18, 19, 20; runs `bisect2-short-HEAD-160-nonoise` (fails), `bisect3-short160-vpsoff` and `bisect4-short160-gpsstop` (land); touchdown analysis in section I |
| A7 split-path north error: accepted memory fixes 8 to 20 m off, mostly north; the reference-harness A7 flight was within 2 to 4 m. Diagnosed as a rectification residual of about 0.35 m per degree of yaw (a 10 deg yaw leaves about 3.5 m); not fixed; A7 stays OFF | Session 2 (rectification), Session 1 (wiring) | `phase2_gate.md` A7 diagnosis; flight `a7-memory-on-s7` |
| Residual of about 3.6 m east and 2.0 m north at 3,300 m with zero boresight error (about 0.36 map pixels); the pixel-convention pair cancels and no convention bug was found; the half-pixel term is kept in the bias allowance | Session 1 (probe), Session 3 (6 km) | `sim/v2/conv_probe.py`, `tests/test_v2_conv_probe.py`; section J |
| 15 failure-matrix rows open (SR-16, 19, 22, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34, 35, 36): the split harness cannot produce these faults yet; 7 rows tested | Session 1 | section N; `requirements.md` section 9 |
| 3 km Sentinel-2: the climb and the VPS window at 3 km (window function shared); Session 3's budget-model run reached cruise with 354 of 383 fixes entering the estimate and zero protection-level violations | Session 3 | `docs/algo_b_results.md` item 1; `b_item1_3300_budget_prefix_s7` |
| 30 m map shift at 3 km is inside the expected accuracy of a 10 m map and is not caught by SR-37 (A0); the GNSS comparison (SR-38) is not wired | Session 1 | `docs/open_items.md` A0 |
| Algo-a protection-level bound on the A+B flight (SR-43): the branch has no alert-limit rule (v2 has the 50 m rule) | Session 2 | `algo_a_runs/optAB_s7` |
| Algo-a smoothing-lag protection term: OFF by default; it failed a gate flight on the default path | Session 2 | `merge-a-final-nominal-s7`; `FusionParams.lag_protection` |
| Matcher backends (ALIKED, XFeat, DINOv2 retrieval) optional; SIFT default; the decision is taken on the Jetson | Session 3 | `docs/algo_b_results.md` matcher decision table |
| A6 threshold (SR-06, 2.5 m step rule) deferred | Phase 4 | `requirements.md` section 8 |
| Stage B split PASSes with no truth record (the older runs not re-run) are UNVERIFIED | Session 1 | `phase2_gate.md` Update 14 |
| Flight-memory rerun with the keyframe-0 fix; `pip install` from `deploy/lock` on the VPS (not run) | Session 1 | `docs/task_queue.md` |

### O2. Jetson bench (hardware; nothing here has run on the Jetson)
| Item | Owner | Evidence |
|---|---|---|
| Day order, approvals (NVMe, system packages, holds, licences, TELEM2, flight) | owner | `docs/jetson_day_plan.md` |
| Camera check (IMX477 at 60 fps, zero drops) and frame recording quality | operator | `tools/jetson_bench/camera_check.py` |
| TensorRT engine builds and graph timing; end-to-end latency (100 ms typical, 150 ms p99) | operator | `tools/jetson_bench/` |
| 30-minute soak with thermal log | operator | `tools/jetson_bench/soak_thermal.py` |
| TELEM2 signing (accepted, rejected, KEY_MISMATCH, CHANNEL_ZERO, UNEXPECTED_CLIENT) | operator, owner approval | `docs/jetson_handoff.md` 3.4 |
| BIT on hardware, each named no-go by injection | operator | `docs/jetson_handoff.md` 3.5 |
| CAMERA_FROZEN on the real sensor: noise floor, false alarms, 2 s and 1 s detection | operator | `docs/jetson_handoff.md` 3.6 |
| Calibrated camera profiles (OV9281, AR0234); the real noise floor sets the frozen thresholds (SR-41) | operator | `docs/calibration_ov9281.md` |
| LoFTR engine not exported | Session 3 | `tools/jetson_bench/README.md` |
| Release candidate v2.0-rc1 waits for all of the above | owner | this list |

### O3. Mapping flight (survey for map packages)
| Item | Owner | Evidence |
|---|---|---|
| Survey procedure (overlap, GCPs, OpenDroneMap run, signed package with its georeference uncertainty) written, not run | operator | `docs/mapping_flight_guide.md` |
| Map-making tool (services/map/build_package.py) and its tests on a real survey | Session 3 | `docs/map_making_guide.md` (branch algo-b) |
| No real map package for the planned Indian routes (FR-03) | operator | `docs/imagery_sources_india.md` |

### O4. Recording flight (field recording)
| Item | Owner | Evidence |
|---|---|---|
| Field recording mode: the library and its quality check pass SITL tests; not a running service; not flown | Session 1 | `services/field_recorder/core.py`; `tests/test_v2_field_recorder.py` |
| Field recording guide: pre-flight checklist, camera intrinsic and camera-IMU calibration, flight profile, storage, 120 m green-zone note; with Session 2's excitation notes | Session 1, Session 2 | `docs/field_recording_guide.md` |
| Recording layout for the VIO replay (docs/vio_replay_guide.md, branch algo-a) | Session 2 | algo-a docs |
| The recording must include speed changes and turns for scale observability | operator | `docs/field_recording_guide.md` (Session 2 notes) |

### O5. Real-data algorithms (not in the default path)
| Item | Owner | Evidence |
|---|---|---|
| Image VIO and the OpenVINS bridge: the monocular scale is weakly observable on straight legs; the figure-eight recordings did not initialise (static disparity over threshold; dynamic without yaw gyro-only); scale question open | Session 2 | `docs/algo_a_results.md` (excitation follow-up); `docs/openvins_*` |
| VIO replay tool on real recordings | Session 2 | `docs/vio_replay_guide.md` |
| Jetson ALIKED, XFeat and DINOv2 retrieval weights: licences pending | operator | `docs/licences.md` sections 5 and 9 |

### O6. Not yet a product
- Field data: none. Every result is SITL, a synthetic world, or real imagery with a simulated flight.
- No flight of any kind on real hardware.

## P. Decisions for the owner (hardware and targets; 28 Nov 2026)
Each option is a decision, not a plan. The owner chooses; the data for the choice is in `docs/performance_targets.md` and
`docs/all_conditions_test_plan.md`.
| # | Decision | Options | What it buys | What it costs or risks | Evidence |
|---|---|---|---|---|---|
| D1 | Rangefinder for AGL (0 to 150 m) | fit a rangefinder: yes or no | a measured AGL in the band where the scale matters; less reliance on the barometer | hardware, mounting, weight; a second sensor to validate (F12) | PR-20; the band 0 to 150 m |
| D2 | Narrow AR0234 camera for 1 to 6 km (12 mm or 25 mm) | fit it: yes, or stay on OV9281 2.8 mm (no VPS above about 467 m) | the only route to the 1 to 6 km accuracy bands | hardware; calibration; a second camera path; the lens must be chosen (6, 12, 25 mm) | PR-22, PR-23; `docs/calibration_ov9281.md` |
| D3 | SWIR camera for haze and season | fit it: yes or no | better matching in haze and some seasons | cost, weight, a second matcher path | condition matrix: haze, season |
| D4 | Thermal camera for dusk and night | fit it: yes or no | some matching at night; ground-temperature contrast | cost, weight, a new matcher; not tested | condition matrix: dusk and night |
| D5 | Radar altimeter for AGL in fog and over water | fit it: yes or no | AGL where the camera is blind | cost, weight, power | condition matrix: fog, water |
| D6 | Availability targets (section 3 of performance_targets.md) | confirm, or change | the band-by-band availability the product promises | a lower target is a degraded product | PR-25 |
| D7 | Field test budget and the flights in section 2 of all_conditions_test_plan.md | which cells to fly, and where | the evidence for PR-20 to PR-26 | flights, a GNSS reference, approval per flight | field test matrix |
| D8 | The 3 to 6 km band without a GNSS cross-check | accept the band with the stated risk, or add a GNSS receiver for the cross-check (SR-38) | an independent check of the map offset at altitude | a GNSS receiver and a wiring decision | PR-23; open item A0 |

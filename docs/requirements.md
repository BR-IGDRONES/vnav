# VNAV v2 requirements (P1)

Numbered requirements. Each row has a **design section** (in `docs/architecture_v2.md`, `docs/system_design_v2.md`, `docs/production_readiness.md` or this file) and a **test ID** (`T-…`, implemented in `tests/` or `sim/`, or `PLANNED`). The CI check (`scripts/traceability.py --check`) fails when a requirement has no design section or no test ID, unless its status is `OPEN` and the item is listed in §8.

Status values: `DESIGNED` (design written, no test yet), `TESTED` (a test exists and passes), `OPEN` (not yet designed or testable; listed in §8).

Labels: targets (`(target)`) are proposals measured in Phase 4. Nothing here is a flight result. No requirement is sent to a flight controller in development.

## 1. Functional

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| FR-01 | The system shall output an absolute position (WGS84) with a covariance whenever its health state is L0 to L3. | system_design §1 | T-FR-01 | DESIGNED |
| FR-02 | The system shall estimate position from a visual-inertial odometry (VIO) source between map fixes. | architecture §8 | T-FR-02 | DESIGNED |
| FR-03 | The system shall fix absolute position against a map package (VPS) when the camera envelope is valid. | architecture §5, §6 | T-FR-03 | DESIGNED |
| FR-04 | The system shall fuse VIO, VPS, barometer, rangefinder and flight-memory constraints in one estimator. | architecture §9 | T-FR-04 | DESIGNED |
| FR-05 | The system shall send position, velocity and accuracy to the flight controller as MAVLink GPS_INPUT at a steady rate of 5 to 10 Hz (target). | system_design §5 | T-FR-05 | DESIGNED |
| FR-06 | The system shall select the altitude band (T, A, B or C) from the rangefinder and the DEM, and log each band change. | architecture §2 | T-FR-06 | DESIGNED |
| FR-07 | The system shall record every flight to a bounded recorder. | production_readiness P8 | T-FR-07 | DESIGNED |
| FR-08 | The system shall replay any recorded flight through the same pipeline. | production_readiness P8 | T-FR-08 | DESIGNED |
| FR-09 | The system shall store flight memory keyframes every 20 to 50 m (target) plus the take-off point. | architecture §11 | T-FR-09 | DESIGNED |
| FR-10 | The system shall support teach-and-repeat return from flight memory. | architecture §11 | T-FR-10 | DESIGNED |
| FR-11 | The system shall estimate camera intrinsics and boresight online from residuals, and mark the output DEGRADED until they converge. | architecture §6, system_design §8 | T-FR-11 | DESIGNED |
| FR-12 | The system shall run one active camera profile at a time, and read all camera values from that profile. | architecture §3 | T-FR-12 | DESIGNED |

## 2. Performance

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| PR-01 | Fast path (capture to GPS_INPUT) shall be under 100 ms typical and under 150 ms p99 on the Jetson. | system_design §5, architecture §15 | T-PR-01 (Jetson) | DESIGNED |
| PR-02 | The VIO shall run at 20 Hz or more with p99 processing under 50 ms on the Jetson (target). | architecture §8 | T-PR-02 (Jetson) | DESIGNED |
| PR-03 | The VPS fix shall take at most 300 ms per fix on the Jetson (target). | architecture §5 | T-PR-03 (Jetson) | DESIGNED |
| PR-04 | The EKF input delay parameter (GPS1_DELAY_MS) shall be set to the measured fast-path latency. | system_design §4 | T-PR-04 | DESIGNED |
| PR-05 | The system shall keep the fast path free of blocking work. Slow work (VPS, logging) runs in other services. | architecture §13, §14 | T-PR-05 | DESIGNED |
| PR-06 | The system shall sustain a 30-minute soak on the Jetson under full load without thermal shutdown. | production_readiness P10 | T-PR-06 (Jetson) | DESIGNED |

## 3. Safety

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| SR-01 | No output shall be sent to a real flight controller in development. Tests use SITL or receive-only links. | system_design §7 | T-SR-01 | DESIGNED |
| SR-02 | The ArduPilot EKF failsafe and the other ArduPilot failsafes shall stay enabled. | system_design §4 | T-SR-02 | DESIGNED |
| SR-03 | The system shall never report a fixed "perfect" accuracy. Accuracy comes from the estimator's covariance. | system_design §5, master guide Module F | T-SR-03 | DESIGNED |
| SR-04 | The system shall never produce a wrong VPS fix accepted into the output (wrong fixes = 0 in the honest benchmark). | benchmark_suite §3 | T-SR-04 (bench) | DESIGNED |
| SR-05 | The system shall step down the health ladder immediately on an entry condition, and step up only after confirmed recovery. | system_design §1 | T-SR-05 | DESIGNED |
| SR-06 | Output position shall not jump by more than the smoothness limit in one tick (target: to be measured in A6; the S-2 case of 18.2 m must fail). | system_design §6 | T-SR-06 | DESIGNED |
| SR-07 | Every output shall carry a horizontal protection level; a protection level above the alert limit shall drop health at once. | system_design §2 | T-SR-07 | DESIGNED |
| SR-08 | Coverage of the reported 95 % ellipse shall be at least 90 % over the route; NEES shall not be far below 2 without cause. | benchmark_suite §3 | T-SR-08 (bench) | DESIGNED |
| SR-09 | The system shall detect a camera fault, IMU fault, VIO failure, service crash, link loss, FC reboot and clock jump, and act as in the failure matrix. | system_design §3 | T-SR-15 to T-SR-36 (one per failure row) | DESIGNED |
| SR-10 | The system shall not start a flight unless the pre-flight built-in test passes (no-go on any failed check). | production_readiness P2 | T-SR-10 | DESIGNED |
| SR-11 | The system shall keep navigating through a non-critical service crash and report it. | production_readiness P4 | T-SR-11 | DESIGNED |
| SR-41 | The Run-Time Assurance monitor shall be independent of the complex pipeline (a simple monitor and ArduPilot's own failsafes). | architecture §12 | T-SR-41 | DESIGNED |
| SR-13 | The system shall shed load in the order VPS rate, then recording, never the fast path. | system_design §3 (F14) | T-SR-13 | DESIGNED |
| SR-14 | Outside the camera envelope of the active profile, the VPS shall be disabled and the health shall show DEGRADED with the reason. | architecture §3, master guide Module H | T-SR-14 | DESIGNED |

## 4. Integrity

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| IR-01 | The system shall detect and exclude faulty measurements (fault detection and exclusion) on VPS and VIO inputs. | architecture §10 | T-IR-01 | DESIGNED |
| IR-02 | The system shall compute a horizontal protection level and an alert limit per flight phase. | architecture §10 | T-IR-02 | DESIGNED |
| IR-03 | The system shall report time-to-alert. | architecture §10 | T-IR-03 | DESIGNED |
| IR-04 | Each map package shall be checked for coverage of the planned route plus a margin before flight. | production_readiness P2 | T-IR-04 | DESIGNED |
| IR-05 | Each camera profile shall carry a calibration validity status, and the system shall use only profiles at the required approval level for the flight. | master guide Module H | T-IR-05 | DESIGNED |
| IR-06 | Uncertainty shall be re-calibrated (coverage and NEES checked) before any release. | system_design §8 | T-IR-06 (bench) | DESIGNED |

## 5. Security

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| SE-01 | MAVLink traffic to the FC shall be signed (MAVLink 2) with a key that is never stored in git. | system_design §4.1 | T-SE-01 (SITL) | DESIGNED |
| SE-02 | No network port shall be open by default. | production_readiness P7 | T-SE-02 | DESIGNED |
| SE-03 | The browser view shall bind to localhost unless enabled, and then require a token. | production_readiness P7 | T-SE-03 | DESIGNED |
| SE-04 | Map packages shall carry checksums and a signature; the loader shall refuse an unsigned or altered package. | production_readiness P7 | T-SE-04 | DESIGNED |
| SE-05 | The repository shall hold no secrets. CI shall run a secret scan on every push. | production_readiness P7, P10 | T-SE-05 (CI) | DESIGNED |

## 6. Operational

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| OR-01 | The installer shall have a dry-run mode that verifies the platform before any change. | production_readiness P5 | T-OR-01 | DESIGNED |
| OR-02 | The installer shall be idempotent, install versioned releases side by side, and roll back in one command. | production_readiness P5 | T-OR-02 | DESIGNED |
| OR-03 | The installer shall never change NVIDIA packages, the kernel or `/boot`. | production_readiness P5 | T-OR-03 | DESIGNED |
| OR-04 | The configuration shall be one validated schema; the active configuration shall be logged at start and stamped into every log. | production_readiness P6 | T-OR-04 | DESIGNED |
| OR-05 | Every log line shall carry run ID, software version, schema version, map version and configuration hash. | production_readiness P8, P11 | T-OR-05 | DESIGNED |
| OR-06 | Services shall run under systemd with a watchdog, restart policy and ordered start. | production_readiness P4 | T-OR-06 | DESIGNED |
| OR-07 | The post-flight report shall show accuracy against GPS where GPS is available, the health timeline, ladder transitions, integrity alerts and latency. | production_readiness P8 | T-OR-07 | DESIGNED |
| OR-08 | Operator and maintainer documentation shall exist for every operator-facing state and every extension point. | production_readiness P12 | T-OR-08 | DESIGNED |
| OR-09 | Message schemas and map packages shall be versioned, with a compatibility check. | production_readiness P11 | T-OR-09 | DESIGNED |
| OR-10 | Quality gates (lint, types, unit, contract, determinism, SITL smoke) shall run in CI on every push. | production_readiness P10 | T-OR-10 (CI) | DESIGNED |

## 7. Traceability to open items

Requirements with status `OPEN` are listed here and in §8. None is claimed as passing.

## 8. Open items (explicit)

| ID | Why open | Owner |
|---|---|---|
| FR-03 (real imagery) | No licensed-imagery map package for the planned Indian routes yet; synthetic only | Phase 3 (Track B data) |
| PR-01, PR-02, PR-03, PR-06 | Jetson measurements not yet taken | Jetson handoff |
| SR-06 threshold | The 2.5 m step rule of S-4 is a proposal; the target is set in A6 | Phase 4 |
| SR-08 | The honest benchmark has not been ported to v2 yet | Phase 3 |
| SR-38 | Continuous GNSS comparison has no GNSS source in SITL yet (idea: second simulated GPS with GPS2_RAW); not wired | Phase 2 (2b) |
| SR-41 | Frozen detection: a bit-identical repeat is CAMERA_FROZEN at once; near-identical frames are CAMERA_FROZEN only while moving above 1 m/s. Measured with simulated sensor noise: hover freeze flagged 0.05 s after onset, zero false alarms (gate9-hover-freeze, PASS); moving freeze 0.42 s (gate8, PASS). Thresholds are targets; the simulated noise is a model; calibrate on the Jetson camera | Phase 2 (Jetson calibration) |
| PR-20, PR-21, PR-22, PR-23, PR-24, PR-25, PR-26 | Performance, integrity and condition targets are targets until the field matrix measures them (performance_targets, all_conditions_test_plan) | Owner (hardware decisions, availability confirmation) and the field test campaign |
| SR-43 | Algo-a branch (Session 2) has no protection-level alert limit; its A+B flight showed protection level not bounding the error. Fix belongs to the algo-a branch before any KEEP (A2 integrity failure, Gate Update 14) | Algo-a session (A2) |
| SR-42 | Split flights recorded before 28 Nov have no truth record; re-run required for each Stage B PASS to be re-checked | Phase 2 (re-run) |
| SE-01 (SITL test) | Signing parameter names not yet read on the built SITL | Phase 2 |
| SE-04 | Map signing scheme not chosen | Phase 2 |
| SE-05 | CI secret scan not yet built | Phase 2 (CI) |
| SR-15 to SR-36 (failure-matrix tests F1-F22; listed by ID: SR-15, SR-16, SR-17, SR-18, SR-19, SR-20, SR-21, SR-22, SR-23, SR-24, SR-25, SR-26, SR-27, SR-28, SR-29, SR-30, SR-31, SR-32, SR-33, SR-34, SR-35, SR-36) | Test harness for fault injection is not built yet (planned Phase 2, `sim/faults/`) | Phase 2 |
| OR-01, OR-02, OR-03 | Installer not yet written | Phase 2 |
| OR-10 | CI not yet built | Phase 2 |

## 9. Failure-matrix requirements (one per row, F1 to F25)

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| SR-15 | Failure F1 shall be detected and handled as in system design §3 row F1: Long VPS outage: coast to L1 then L2, then GPS_INPUT growing accuracy and dead reckoning. | system_design §3 (F1), hazard_analysis §2 | T-SR-15 | TESTED |
| SR-16 | Failure F2 shall be detected and handled as in system design §3 row F2: Wrong VPS match (look-alike): exclude the fix through integrity. | system_design §3 (F2), hazard_analysis §2 | T-SR-16 | OPEN |
| SR-17 | Failure F3 shall be detected and handled as in system design §3 row F3: VIO failure: L1 with VIO flag off, no GPS_INPUT if no estimate. | system_design §3 (F3), hazard_analysis §2 | T-SR-17 | TESTED |
| SR-18 | Failure F4 shall be detected and handled as in system design §3 row F4: Camera fault: VIO and VPS off, L4 dead reckoning after FS_DR_TIMEOUT. | system_design §3 (F4), hazard_analysis §2 | T-SR-18 | TESTED |
| SR-19 | Failure F5 shall be detected and handled as in system design §3 row F5: Blocked camera, cloud, fog or dirt: sharpness and brightness gate, VPS off, L1. | system_design §3 (F5), hazard_analysis §2 | T-SR-19 | OPEN |
| SR-20 | Failure F6 shall be detected and handled as in system design §3 row F6: IMU fault: VIO off, L4 dead reckoning from the FC IMU. | system_design §3 (F6), hazard_analysis §2 | T-SR-20 | TESTED |
| SR-21 | Failure F7 shall be detected and handled as in system design §3 row F7: Service crash: supervisor restarts it, other services continue. | system_design §3 (F7), hazard_analysis §2 | T-SR-21 | TESTED |
| SR-22 | Failure F8 shall be detected and handled as in system design §3 row F8: Jetson reboot mid-flight: resume from the state file, L3 until confirmed. | system_design §3 (F8), hazard_analysis §2 | T-SR-22 | OPEN |
| SR-23 | Failure F9 shall be detected and handled as in system design §3 row F9: MAVLink link loss: keep navigating, log, FC GCS failsafe per configuration. | system_design §3 (F9), hazard_analysis §2 | T-SR-23 | TESTED |
| SR-24 | Failure F10 shall be detected and handled as in system design §3 row F10: FC reboot: re-sync time, resend GPS_INPUT. | system_design §3 (F10), hazard_analysis §2 | T-SR-24 | OPEN |
| SR-25 | Failure F11 shall be detected and handled as in system design §3 row F11: Clock jump: use monotonic time only, log it. | system_design §3 (F11), hazard_analysis §2 | T-SR-25 | OPEN |
| SR-26 | Failure F12 shall be detected and handled as in system design §3 row F12: Rangefinder out of range or spiking: AGL from barometer and DEM. | system_design §3 (F12), hazard_analysis §2 | T-SR-26 | OPEN |
| SR-27 | Failure F13 shall be detected and handled as in system design §3 row F13: Outside the camera envelope: VPS off, DEGRADED with reason. | system_design §3 (F13), hazard_analysis §2 | T-SR-27 | OPEN |
| SR-28 | Failure F14 shall be detected and handled as in system design §3 row F14: Thermal throttle or overload: shed VPS rate, then recording, never the fast path. | system_design §3 (F14), hazard_analysis §2 | T-SR-28 | OPEN |
| SR-29 | Failure F15 shall be detected and handled as in system design §3 row F15: Map edge: VPS off at the edge of the package. | system_design §3 (F15), hazard_analysis §2 | T-SR-29 | TESTED |
| SR-30 | Failure F16 shall be detected and handled as in system design §3 row F16: Stale map: warn at pre-flight, VPS on with a warning. | system_design §3 (F16), hazard_analysis §2 | T-SR-30 | OPEN |
| SR-31 | Failure F17 shall be detected and handled as in system design §3 row F17: DEM error: DEM not used, barometer and rangefinder used. | system_design §3 (F17), hazard_analysis §2 | T-SR-31 | OPEN |
| SR-32 | Failure F18 shall be detected and handled as in system design §3 row F18: GPS spoofing: exclude GPS from our reference, warn, EKF GPS check. | system_design §3 (F18), hazard_analysis §2 | T-SR-32 | OPEN |
| SR-33 | Failure F19 shall be detected and handled as in system design §3 row F19: GPS return: consistency check before use, switch without a jump. | system_design §3 (F19), hazard_analysis §2 | T-SR-33 | OPEN |
| SR-34 | Failure F20 shall be detected and handled as in system design §3 row F20: Low battery during recovery: prefer return or land, ArduPilot battery failsafe. | system_design §3 (F20), hazard_analysis §2 | T-SR-34 | OPEN |
| SR-35 | Failure F21 shall be detected and handled as in system design §3 row F21: Geofence breach: ArduPilot geofence. | system_design §3 (F21), hazard_analysis §2 | T-SR-35 | OPEN |
| SR-36 | Failure F22 shall be detected and handled as in system design §3 row F22: Disk full: stop recording, keep navigating. | system_design §3 (F22), hazard_analysis §2 | T-SR-36 | OPEN |
| SR-37 | Failure F24 shall be checked at take-off: the median of the first five accepted in-band VPS fixes, before the route, shall agree with the take-off point within a limit of 3 sigma of the fix's expected accuracy (at least 10 m); a persistent disagreement sets MAP_OFFSET and refuses every later fix (labelled deviation: no VPS fix exists on the ground). A 30 m shift is caught at 160 m; at 3 km it is a stated limit. | system_design §10, hazard_analysis §2 (F24) | T-SR-37 (test_v2_georef, test_v2_georef_scaled, test_v2_integrity; split flight with 30 m shift) | TESTED |
| SR-38 | Failure F24 shall be detected continuously by comparing the VPS track with an independent GNSS source; a disagreement beyond 10 m over a 20-fix window (scatter at most 3 m) raises MAP_OFFSET. | system_design §4.3, hazard_analysis §2 (F24) | T-SR-38 (test_v2_georef: compare_gnss; not wired: no GNSS source in SITL) | OPEN |
| SR-39 | Near the ground (AGL at most 3 m) the estimate shall hold position with zero velocity, including when the stream is paused. | system_design §4.4, requirements §9 | T-SR-39 (test_v2_near_ground) | TESTED |
| SR-40 | GPS_INPUT shall support position-only configuration (horizontal velocity ignored): the BIT reads back EK3_SRC1_VELXY and the configuration plan requires it. | system_design §4.5, production_readiness P2 | T-SR-40 (test_v2_position_only) | TESTED |
| SR-42 | Every flight pass criterion shall include truth-based checks (simulation only): max horizontal estimate error vs truth over airborne ticks at most 25 m; max true route deviation at most 25 m; zero protection-level violations (error larger than the reported protection level on published ticks). A run that passes its flight events but fails these criteria is a FAIL. | system_design §10, hazard_analysis §2 (F25) | T-SR-42 (test_v2_truth_criteria; reference harness and split director) | TESTED |
| SR-43 | Failure F25 shall be detected and handled: the protection level shall bound the horizontal error; a published GPS_INPUT whose error exceeds its protection level is an integrity failure, and the protection level above the alert limit shall stop GPS_INPUT. | system_design §10, hazard_analysis §2 (F25), requirements SR-07 | T-SR-43 (test_v2_truth_criteria: Session 2 A+B flight fails with its own numbers; reference runs: 0 violations) | OPEN |
| SR-41 | Failure F23 shall be detected and handled as in system design §3 row F23: while the FC reports horizontal motion above 1 m/s, a frozen camera (repeated content) shall be unusable with reason CAMERA_FROZEN, never zero motion; the BIT names it. | system_design §3 (F23), hazard_analysis §2 | T-SR-41 (test_v2_camera_frozen; split freeze flight gate6-fault-freeze) | TESTED |

## 10. Performance, integrity and conditions (targets, 28 Nov 2026)
Targets, not results: see `docs/performance_targets.md` and `docs/all_conditions_test_plan.md`. Every row is OPEN until the field
test matrix (or the bench) measures it.

| ID | Requirement | Design | Test | Status |
|---|---|---|---|---|
| PR-20 | Horizontal accuracy 0 to 150 m AGL: 95 % radial error 1 to 3 m. | performance_targets §1 | T-PR-20 (all_conditions_test_plan §2, cells F-01, F-05, F-09, F-13) | OPEN |
| PR-21 | Horizontal accuracy 150 m to 1 km AGL: 95 % radial error 2 to 5 m. | performance_targets §1 | T-PR-21 (all_conditions_test_plan §2, cells F-02, F-06, F-10, F-15) | OPEN |
| PR-22 | Horizontal accuracy 1 to 3 km AGL: 95 % radial error 5 to 10 m. | performance_targets §1, system_design §10 (fix uncertainty) | T-PR-22 (all_conditions_test_plan §2, cells F-03, F-07, F-11, F-25) | OPEN |
| PR-23 | Horizontal accuracy 3 to 6 km AGL: 95 % radial error 10 to 15 m. | performance_targets §1 | T-PR-23 (all_conditions_test_plan §2, cells F-04, F-08) | OPEN |
| PR-24 | Zero protection-level violations on every published GPS_INPUT tick in every band and condition. | performance_targets §2, SR-42 C3, SR-43 | T-PR-24 (truth criteria on every field flight, all_conditions_test_plan §2) | OPEN |
| PR-25 | Availability targets per band: 0.90 (0 to 150 m), 0.80 (150 m to 1 km), 0.60 (1 to 3 km), 0.40 (3 to 6 km); TARGETS pending the owner's confirmation. | performance_targets §3 | T-PR-25 (field matrix availability criterion) | OPEN |
| PR-26 | In every condition of the matrix the system shall use its stated safe fallback (coast, then stop the output) and never publish a wrong fix. | all_conditions_test_plan §1 | T-PR-26 (safe-stop cells F-12, F-16, F-17, F-18) | OPEN |


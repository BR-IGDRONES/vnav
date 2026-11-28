# VNAV v2 hazard analysis: FMEA (P1)

Scope: every service in `docs/architecture_v2.md` §13 and every row of the failure matrix in `docs/system_design_v2.md` §3 (F1 to F22).

Severity (effect on the aircraft):
- **S1** catastrophic: loss of aircraft or people, uncontrolled flight.
- **S2** hazardous: forced or unplanned landing, injury risk, geofence breach.
- **S3** major: mission failure, degraded navigation with the operator warned.
- **S4** minor: nuisance, log loss, no effect on flight.

Likelihood (per flight hour, **target**, to be measured in Phase 4 and the Jetson soak): **L1** rare (<1e-4), **L2** unlikely (1e-4 to 1e-3), **L3** occasional (1e-3 to 1e-2), **L4** frequent (>1e-2). Likelihood values are design targets, not measured rates.

Residual risk = severity × likelihood after mitigation, judged as **acceptable** (A), **review** (R, needs a named decision) or **unacceptable** (U, blocks release).

Labels: no number here is a flight result. All test references are SITL, synthetic or honest-sim unless marked Jetson.

## 1. Services

| Service | Cause (failure) | Effect | Detection | Mitigation | Sev | Like (target) | Residual | Requirement |
|---|---|---|---|---|---|---|---|---|
| capture | sensor stall, frame loss, wrong timestamps | VIO and VPS starve or use wrong time | frame sequence gap, timestamp check, watchdog | VIO and VPS off, L4 if long; supervisor restart | S2 | L3 | A after restart test | FR-02, SR-09, SR-11 |
| imu | IMU fault, rate loss, timestamp repeat | VIO wrong; fusion drift | rate and timestamp check, consistency with VIO | VIO off, L4 (FC dead reckoning) | S2 | L2 | A | SR-09 (F6) |
| vio | tracking loss, bad scale or heading | position drift between fixes | feature count, residuals, IMU/vision check | L1, VIO flag off; coast limits | S3 | L3 | A | FR-02, SR-05 |
| vps | wrong match (look-alike), no match, matcher crash | wrong position or no fix | protection level, PnP residual, flight-memory check; watchdog | fault exclusion; L1 to L2; restart | S1 (wrong fix) / S3 (no fix) | L2 (wrong, before integrity) | R until integrity (A2) and benchmark show wrong fixes = 0 | SR-04, IR-01 |
| map | stale or corrupt package, DEM error | wrong matches or no coverage | checksum and signature, coverage check, DEM check | refuse package; VPS off; pre-flight no-go | S2 | L2 | A after pre-flight test | IR-04, SE-04, SR-10 |
| fusion | estimator divergence, over-confidence, jump | wrong output accepted by FC | NEES and coverage checks, smoothness limit, protection level | smoothness limit, integrity gate, ladder step-down | S1 | L2 (before A6) | R until A6 and benchmark pass | SR-06, SR-07, SR-08 |
| fc_bridge | GPS_INPUT stops or is wrong, time sync error | FC loses or misuses position | GPS_INPUT stream check, time sync check | FC dead reckoning (L4); signed link | S2 | L2 | A after SITL test | FR-05, PR-04, SE-01 |
| flight_memory | wrong keyframe, bad loop closure | position jump | loop-closure verification (same as VPS) | reject closure; only verified fixes | S2 | L2 | R until tested | FR-09, FR-10 |
| recorder | disk full, write error | log loss; no flight effect | disk check, write error | stop recording; navigation continues | S4 | L3 | A | FR-07, SR-13 |
| supervisor | watchdog failure, RTA monitor fault | failsafe not triggered | watchdog on the supervisor itself; ArduPilot failsafes independent | ArduPilot EKF and dead-reckoning failsafes stay on | S1 | L1 | A (ArduPilot independent) | SR-02, SR-41 |
| gcs_status | link or message failure | operator not informed | heartbeat to GCS | none to the aircraft; operator relies on FC failsafes | S3 | L3 | A | OR-08 |
| web_view | exposed port, unauthorised access | information disclosure | bind and token check | localhost only unless enabled; token | S4 | L2 | A | SE-02, SE-03 |

## 2. Failure matrix rows (F1 to F22)

Each row: cause, effect, detection, our action, FC action (as in the failure matrix), and the test ID that proves it. Test IDs are planned in Phase 2 (`sim/faults/`) unless marked SITL-now.

| # | Failure | Effect | Detection | Our action | FC action | Sev | Like (target) | Residual | Test (planned) |
|---|---|---|---|---|---|---|---|---|---|
| F1 | No VPS match for a long time | position drifts | no accepted fix for the coast limit | L1, then L2 | EKF GPS_INPUT growing accuracy, then dead reckoning | S3 | L3 | A | T-SR-15 |
| F2 | Wrong VPS match (look-alike) | wrong position, if accepted | protection level, PnP residual, memory check | exclude the fix | none | S1 | L2 | R until benchmark wrong fixes = 0 | T-SR-16 |
| F3 | VIO failure | drift, no VIO flag | feature count, residuals | L1, VIO flag off | GPS_INPUT stops if no estimate | S2 | L3 | A | T-SR-17 |
| F4 | Camera fault (no frames) | VIO and VPS starve | frame sequence check | VIO and VPS off; L4 if long | dead reckoning after FS_DR_TIMEOUT | S2 | L2 | A | T-SR-18 |
| F5 | Blocked camera, cloud, fog, dirt | VPS fails, may give wrong fix | sharpness and brightness gate, feature count | VPS off, L1 | none | S3 | L3 | A (wrong fix covered by F2 gate) | T-SR-19 |
| F6 | IMU fault | VIO wrong | rate and timestamp check | VIO off, L4 | dead reckoning from FC IMU | S2 | L2 | A | T-SR-20 |
| F7 | Service crash | depends on service (see §1) | watchdog, heartbeat | supervisor restarts; others continue | per §1 | S2 | L3 | A after restart test | T-SR-21 |
| F8 | Jetson reboot mid-flight | position lost during boot | boot without clean shutdown marker | resume from state file, L3 until confirmed | GPS_INPUT stops; dead reckoning | S2 | L2 | R (state file must be tested) | T-SR-22 |
| F9 | MAVLink link loss | no GPS_INPUT; no GCS | heartbeat timeout | keep navigating; log | GCS failsafe per config | S2 | L3 | A | T-SR-23 |
| F10 | FC reboot | EKF restarts | FC heartbeat gap, time sync reset | re-sync; resend GPS_INPUT | EKF restart | S2 | L2 | A | T-SR-24 |
| F11 | Clock jump | timestamps wrong | monotonic vs wall-clock check | use monotonic only; log | none | S3 | L2 | A | T-SR-25 |
| F12 | Rangefinder out of range or spikes | AGL wrong, scale wrong | range limit, median filter, jump check | AGL from baro and DEM | none | S3 | L3 | A | T-SR-26 |
| F13 | Outside the camera envelope | VPS geometry wrong | altitude and speed vs profile band | VPS off | none | S3 | L3 | A | T-SR-27 |
| F14 | Thermal throttle or overload | latency rises | temperature, frame rate, latency | shed VPS rate, then recording; never fast path | none | S2 | L3 | R until Jetson soak | T-SR-28 |
| F15 | Map edge | no VPS coverage | route check | VPS off at the edge | none | S3 | L2 | A (route check) | T-SR-29 |
| F16 | Stale map | older imagery, wrong features | map date vs limit | warn at pre-flight; VPS on with warning | none | S3 | L2 | A | T-SR-30 |
| F17 | DEM error | AGL and ray casting wrong | DEM check, AGL vs baro disagreement | DEM not used; baro and rangefinder | none | S2 | L2 | R until DEM check tested | T-SR-31 |
| F18 | GPS spoofing | wrong GPS used by FC | vision vs GPS beyond protection level | exclude GPS from our reference; warn | EKF GPS check (EK3_GPS_CHECK) | S1 | L2 | R (depends on the EKF check and the switch rule) | T-SR-32 |
| F19 | GPS returns | source switch may jump | GPS quality back | consistency check before use | switch with no jump (smoothness) | S3 | L2 | A after jump test | T-SR-33 |
| F20 | Low battery during recovery | no time to recover | battery telemetry | prefer return or land | ArduPilot battery failsafe | S2 | L2 | A | T-SR-34 |
| F21 | Geofence breach | aircraft leaves area | geofence | none | ArduPilot geofence | S2 | L2 | A (ArduPilot) | T-SR-35 |
| F22 | Disk full | log loss | disk check | stop recording; navigate | none | S4 | L3 | A | T-SR-36 |
| F23 | Camera frozen (repeated content, sequence and time still advance) | VIO reads repeated frames as zero motion; estimate stops while the vehicle moves | repeated-content check (5 consecutive frames with mean grey difference at most 1.0) while the FC reports horizontal motion above 1 m/s | frame unusable with reason CAMERA_FROZEN; VIO not OK; BIT camera_frozen no-go; VPS off during freeze | GPS_INPUT coasts, then dead reckoning after FS_DR_TIMEOUT | S3 | L3 | A | T-SR-41 |
| F25 | Protection level does not bound the error (self-consistent wrong position; Session 2 A+B flight, 28 Nov) | estimate 1,119 m from truth; EKF sees no innovation failure because GPS_INPUT agrees with the estimate | truth criteria in the harness and split director (SR-42, simulation only); in flight: no truth, so only the protection level and consistency checks | PL above the 50 m alert limit stops GPS_INPUT (SR-07, v2 only; not on the algo-a branch); VPS consistency gate (F2) | EKF follows GPS_INPUT; no failsafe | S4 | L3 | A2 OPEN (see Gate Update 14) | T-SR-42, T-SR-43 |
| F24 | Map georeference offset (map shifted against the true ground) | every VPS fix is wrong by the offset; a fix can look consistent | take-off check on the first in-band fix (SR-37); continuous GNSS comparison (SR-38, open) | refuse fixes after MAP_OFFSET; protection level over alert limit stops GPS_INPUT (SR-07) | EKF coasts; GPS_INPUT stops; FC LAND after the EKF timeout | S4 | L2 | A (measured in split flights) | T-SR-37, T-SR-38 |

## 3. Summary of residual risk

| Residual | Rows | Needed to close |
|---|---|---|
| R (review) | VPS wrong fix (F2 / vps), fusion divergence (fusion), flight memory (flight_memory), jetson reboot (F8), spoofing (F18), DEM (F17), thermal (F14) | Integrity (A2), smoothness and NEES gates (A6), state file tests, DEM check, EKF spoof test, Jetson soak |
| U (unacceptable) | none in this version, but the wrong VPS fix rate in the current honest baseline is **above zero** (6-15 per nominal run, `docs/v2_audit.md` §3.1). This blocks release until the v2 benchmark shows zero. | Phase 4 A2 and benchmark |

## 4. Notes

- The FMEA is reviewed against the failure-matrix tests before rc1 (brief). A row without a passing test stays R or U in §3.
- ArduPilot's own failsafes are the last line of defence for every row. They are never disabled to pass a test.
- This FMEA is a design-stage analysis. Likelihood values are targets. They are updated from the Jetson soak and from flight data, and never from simulation alone.

## H-SIGN: signing key changed by an unauthorised link (added 28 Nov 2026)
- Cause: SETUP_SIGNING accepted on any link while disarmed (libraries/GCS_MAVLink/GCS_Signing.cpp; see system_design_v2.md).
- Effect: companion and ground station lose the signed link; GPS_INPUT rejected; the pre-flight BIT must refuse arming.
- Mitigations: controlled ground-only key procedure; BIT key-fingerprint check; alarm on key-change STATUSTEXT; separate
  identities (D-027). Status: procedure to be written in the operator manual (Stage E); lane guard and identity separation done.

## H-SIGN addendum (28 Nov 2026): channel 0 and USB
- Hazard: a link on channel 0 (USB on the Cube) is accepted unsigned and with bad signatures (4.7.3). A USB cable connected
  in flight would give an unauthenticated writer to the autopilot.
- Mitigations: the companion uses a non-zero channel (TELEM2); the BIT refuses arming on channel 0 (CHANNEL_ZERO); USB must not
  be connected in flight (operator procedure); the signing check runs on a non-zero channel (KEY_MISMATCH).
- Measured evidence: SITL 28 Nov 2026 (channel 0 acknowledged a command signed with a wrong key; channel 2 did not).

# VNAV v2 system design (Phase 1)

Companion to `docs/architecture_v2.md`. This document holds the decisions that need to be testable: the degradation ladder, the failure matrix, the ArduPilot configuration, smoothness, and the operating rules.

Labels: **target** = a proposal to be measured in Phase 4; **verified in source** = a name checked against ArduPilot 4.7.3 source (`Copter-4.7.3`, commit d9c5097); **SITL / synthetic / honest sim** on every simulation number.

## 1. Health states and the ladder

| Level | Name | Meaning | Output to FC |
|---|---|---|---|
| L0 | Full | VPS and VIO healthy, protection level within alert limit | GPS_INPUT with calibrated accuracy |
| L1 | Coast | No accepted VPS fix; VIO healthy; coast limits not reached | GPS_INPUT with growing accuracy (VIO-propagated) |
| L2 | Flight memory | Coast limit reached; estimate anchored by keyframe loop closures | GPS_INPUT with flight-memory accuracy |
| L3 | Recovery search | Lost; global retrieval running; confirmed over several frames | Accuracy inflated; FC informed |
| L4 | ArduPilot dead-reckoning | Our output is withdrawn; FC EKF uses its own dead reckoning (`FS_DR_ENABLE`) | No GPS_INPUT |
| L5 | Land | End of the ladder for a multicopter | ArduPilot land |

Rules:
- Step down (worse) immediately on an entry condition.
- Step up (better) only after a confirmed recovery, with hysteresis and a minimum time at the lower level (**target**, measured in A8).
- Default end of the ladder: Land. Fixed-wing variant (loiter instead of hold) is documented, not default.
- Entry and exit conditions, timers and distances per level are defined in the config schema (P6), and each transition is logged with its reason.

Coast limits already exist and are kept: `src/vnav_coast.py` (time and speed-bound distance).

## 2. Integrity thresholds (targets, set in A2)

| Quantity | Rule |
|---|---|
| Horizontal protection level (HPL) | computed on every output |
| Alert limit | per flight phase (take-off, cruise, landing) |
| HPL above alert limit | health drops at once (to L3 or worse, depending on the phase) |
| Time to alert | measured |

## 3. Failure matrix

Each row needs: detection, our action, FC action, operator message, a test (SITL or unit), and a pass/fail result. A row with no passing test is listed as open in the traceability file (P1).

| # | Failure | Detection | Our action | FC action | Operator message | Test |
|---|---|---|---|---|---|---|
| F1 | No VPS match for a long time | no accepted fix for coast limit | L1, then L2 | EKF uses GPS_INPUT with growing accuracy, then dead reckoning | "VPS lost: coasting" | T-SR-15: SITL fault injection (drop fixes) |
| F2 | Wrong VPS match (look-alike) | protection level, PnP residuals, consistency with VIO and flight memory | exclude fix (fault exclusion) | none directly; output not affected | "Rejected fix (look-alike)" | T-SR-16: honest sim: look-alike map |
| F3 | VIO failure (tracking lost, few features) | feature count, residuals, IMU/vision consistency | L1 with VIO flag off | GPS_INPUT stops if no valid estimate | "VIO lost" | T-SR-17: injected VIO fault |
| F4 | Camera fault (no frames, stall) | frame sequence, timestamps | VIO and VPS off; L4 if long | dead reckoning after `FS_DR_TIMEOUT` | "Camera fault" | T-SR-18: capture fault injection |
| F5 | Camera blocked, clouds, fog, dirt | sharpness gate, brightness, feature count | VPS off; L1 | none directly | "Image quality low" | T-SR-19: synthetic degradations |
| F6 | IMU fault | rate and timestamp check, consistency | VIO off; L4 | dead reckoning from FC IMU | "IMU fault" | T-SR-20: injected IMU fault |
| F7 | Service crash (any) | systemd watchdog, heartbeat | supervisor restarts it; others continue | depends on the service: VPS → L1; fusion → L4 | "Service restarted" | T-SR-21: kill test per service |
| F8 | Jetson reboot mid-flight | boot without a clean shutdown marker | resume from the state file; L3 until confirmed | GPS_INPUT stops during reboot; EKF dead reckoning | "Companion rebooted" | T-SR-22: reboot injection in SITL |
| F9 | MAVLink link loss | no heartbeat from FC or GCS | keep navigating; log; notify | FC GCS failsafe per config | "Link lost" | T-SR-23: link drop injection |
| F10 | FC reboot | FC heartbeat gap, time sync reset | re-sync time; resend GPS_INPUT | EKF restarts | "FC rebooted" | T-SR-24: FC restart in SITL |
| F11 | Clock jump | monotonic vs wall-clock check | use monotonic only; log | none | "Clock jump" | T-SR-25: clock injection |
| F12 | Rangefinder out of range or spikes | range limits, median filter, jump check | AGL from barometer and DEM | none | "AGL source changed" | T-SR-26: rangefinder fault injection |
| F13 | Outside the camera envelope | altitude and speed vs profile band | VPS off | none | "Outside envelope" | T-SR-27: mission check test |
| F14 | Thermal throttling or overload | temperature, frame rate, latency | shed load: VPS rate first, then recording; never the fast path | none | "Load shed" | T-SR-28: soak with load |
| F15 | Map edge | route outside the package | VPS off at the edge | none | "Map edge" | T-SR-29: route check test |
| F16 | Stale map | map date vs mission | warn at pre-flight; VPS on with warning | none | "Map older than limit" | T-SR-30: pre-flight test |
| F17 | DEM error | DEM check at pre-flight; AGL vs barometer disagreement | DEM not used; barometer and rangefinder | none | "DEM check failed" | T-SR-31: DEM fault injection |
| F18 | GPS spoofing (vision vs GPS beyond the protection level) | consistency check | GPS excluded from our reference; warn | EKF GPS check (`EK3_GPS_CHECK`) | "GPS inconsistent" | T-SR-32: spoofing injection (SITL) |
| F19 | GPS returning | GPS quality back | re-check consistency before use | source switch with no jump (§6) | "GPS back" | T-SR-33: GPS return test |
| F20 | Low battery during recovery | battery telemetry | prefer return or land | ArduPilot battery failsafe | "Battery low" | T-SR-34: battery injection |
| F21 | Geofence | geofence breach | none | ArduPilot geofence | "Geofence" | T-SR-35: geofence test |
| F22 | Disk full | free space check | stop recording; keep navigating | none | "Disk low" | T-SR-36: disk fill test |
| F23 | Camera frozen (repeated content; sequence and time still advance) | 5 consecutive frames with mean grey difference at most 1.0 (`FrozenDetector`, `services/capture/core.py`) | frame unusable, reason CAMERA_FROZEN; VIO not OK (never zero motion); VPS off while frozen; BIT `camera_frozen` no-go | GPS_INPUT coasts, then dead reckoning after FS_DR_TIMEOUT | none | T-SR-41: split freeze flight (fault `freeze`) and `tests/test_v2_camera_frozen.py` |
| F24 | Map georeference offset (map shifted against the true ground) | take-off check on the first in-band fix (SR-37, first fix must agree with take-off within 10 m); continuous GNSS comparison (SR-38, open) | refuse fixes after MAP_OFFSET; protection level above alert limit stops GPS_INPUT (SR-07) | EKF coasts; FC LAND after the EKF timeout | none | T-SR-37: split flight with 30 m map shift (fault-mapshift30); T-SR-38: `tests/test_v2_georef.py` (compare_gnss), not wired |

## 4. ArduPilot configuration plan

Every parameter name below was checked against the ArduPilot 4.7.3 source tree (`Copter-4.7.3`). Names not checked are marked **to confirm on the built SITL**.

| Setting | Name (verified in source) | Use |
|---|---|---|
| EKF3 source set 1 position | `EK3_SRC1_POSXY`, `EK3_SRC1_POSZ` | GPS primary |
| EKF3 source set 1 velocity | `EK3_SRC1_VELXY` | GPS primary |
| EKF3 source set 1 yaw | `EK3_SRC1_YAW` | compass or GPS per config |
| EKF3 source options | `EK3_SRC_OPTIONS` | to set per the source-switch design |
| Source switch | RC option **90** `EKF_SOURCE_SET` (`libraries/RC_Channel/RC_Channel.h`: "change EKF data source set between primary, secondary and tertiary") | manual switch; automatic switch by Lua script using innovations and our health |
| GPS delay | `GPS1_DELAY_MS` (group GPS, index 1, name `DELAY_MS`) | measured fast-path latency. **`GPS_DELAY_MS` no longer exists** (source comment: "18 was GPS_DELAY_MS"). The master guide must be corrected |
| EKF failsafe | `FS_EKF_ACTION`, `FS_EKF_THRESH`, `EKF_FAILSAFE` | kept on |
| Dead-reckoning failsafe | `FS_DR_ENABLE`, `FS_DR_TIMEOUT` | L4 mechanism |
| GPS type for MAVLink input | GPS1_TYPE (MAVLink input type) | **to confirm on the built SITL** (`GPS_TYPE` appears in the EKF code only as a reference) |
| MAVLink signing | see §4.1 (verified in source) | link-level MAVLink 2 signing with the FC |

### 4.1 MAVLink 2 signing (verified in ArduPilot 4.7.3 source)

Source: `libraries/GCS_MAVLink/GCS_Signing.cpp`, `GCS.h`, `GCS_Common.cpp`, `libraries/StorageManager/StorageManager.h`.

| Step | What the source does |
|---|---|
| Key set | A `SETUP_SIGNING` MAVLink message carries a 32-byte `secret_key` and `initial_timestamp`. `GCS_MAVLINK::handle_setup_signing()` (dispatched from `GCS_Common.cpp`, `MAVLINK_MSG_ID_SETUP_SIGNING`) refuses while armed ("Won't setup signing when armed") |
| Storage | The key is saved by `signing_key_save()` as a `SigningKey` struct: `magic` (0x3852fcd1), `timestamp` (uint64), `secret_key[32]`. Storage is `StorageAccess` with `StorageManager::StorageKeys` (key 4). Version check on load: a wrong magic means "no key" |
| Activation | The key is activated at once on every link (`load_signing_key()` on each channel). `signing.flags = MAVLINK_SIGNING_FLAG_SIGN_OUTGOING`: the FC signs everything it sends |
| Replay protection | The loaded timestamp is `key.timestamp + 60 s`, and the stored timestamp is saved about every 30 s, so a replay window is closed |
| Unsigned traffic | `accept_unsigned_callback` rejects unsigned packets on every channel except channel 0 (USB on ChibiOS boards, "assumed to be secure") and `RADIO_STATUS` / `RADIO` |
| Disable | An all-zero key and timestamp disables signing. The option bit `MAVLINK2_SIGNING_DISABLED` (bit 0 of the GCS options parameter, `AP_GROUPINFO("_OPTIONS", 3, GCS, mav_options)`) disables loading the key |

Design consequences (P7):
- The key is generated on the ground station, never in this repo. It is written to the FC once with `SETUP_SIGNING` (the FC must be disarmed) and kept in the operator's secure store. Git holds no key, and CI runs a secret scan.
- The Jetson signs its outgoing MAVLink 2 messages with the same key and a link id, and must keep its own timestamp monotonic.
- A signing test in SITL: set the key, check that unsigned GPS_INPUT is rejected on a non-zero channel, check that signed GPS_INPUT is accepted, and check that the key survives a restart.

**Confirmed on the built SITL (27 Nov 2026, `sim/results/sitl_checks_vps.json`):**
- `SETUP_SIGNING` on link 0 while disarmed is accepted (no signing ERROR STATUSTEXT).
- With the key set, an unsigned `COMMAND_LONG` on link 1 (TCP 5762) gets no `COMMAND_ACK`; a signed one with the same key gets an ACK. Signing is enforced.
- The parameter names used in §4 exist in the 4.7.3 binary; `GPS_DELAY_MS` does not.

**Checked on the built SITL (D-001, docs/decisions.md):** no `SR*_OPTIONS` parameter exists in this build, so the signing-disable bit cannot be set by parameter. v2 keeps signing on and does not rely on that bit.

**Previously not confirmed:** the parameter that holds the GCS options bit `MAVLINK2_SIGNING_DISABLED`. The parameter list shows no `SRn_OPTIONS` (the only match is `SRTL_OPTIONS`), so the name is unknown. Do not rely on this bit until it is read from the source with the parameter prefix or from the parameter list. The Jetson side (pymavlink `setup_signing`, bytearray key) is confirmed by the same test.

RC, GCS and battery failsafes, and the geofence, stay on. ArduPilot failsafes are never disabled to make a test pass.

## 5. Latency and time base

- One monotonic clock (CLOCK_MONOTONIC) on the Jetson. A simulated clock in the VPS simulator (lockstep).
- Camera timestamps are end-of-frame; correct to mid-exposure before VIO (master guide §3.4).
- Time sync with the FC: MAVLink TIMESYNC, offset and jitter measured and logged.
- Fast path target: under 100 ms typical, 150 ms p99 on the Jetson (architecture §15).

## 6. Smoothness

- Output is rate-limited. Corrections are blended over a configured time, not applied as a jump.
- Any EKF reset is announced (health message) and limited.
- No jump on a source switch: the blend runs across the switch.
- **Target thresholds** (set and measured in A6): maximum position step per tick, and maximum EKF step. The S-2 finding (18.2 m in one tick) fails any reasonable limit and is the first regression test.

## 7. Operating rules

- Nothing is sent to a real flight controller in any phase of v2 development. All FC tests are SITL or receive-only on the bench, with props off.
- Every number is labelled (SITL, synthetic, honest sim, VPS machine, Jetson, flight).
- A safety regression (wrong fixes above zero, coverage below 90 %, a protection-level violation, an EKF failsafe in nominal flight, a jump above the limit) blocks a change, however good the average looks.

## 8. Test strategy (summary)

| Level | What | Where |
|---|---|---|
| Unit | geo, time, schemas, coast, health ladder, integrity maths | VPS (CI) |
| Contract | message schemas, versions, compatibility | VPS (CI) |
| Integration | services in SITL on the simulated clock | VPS |
| Fault injection | every failure-matrix row | VPS |
| Determinism | same seed, same result, twice | VPS |
| Soak | 30 minutes, load and temperature | Jetson |
| Benchmark | honest suite, bands 250 m, 1, 3, 6 km | VPS nightly; Jetson for latency |

## 9. Open items (system)

- Every target in §1, §2, §6 is unmeasured until its Phase 4 test.
- The failure matrix has no passing tests yet.
- Entry and exit thresholds for the ladder are not yet chosen.
- The MAVLink signing parameter names are not yet confirmed (§4).

## ArduPilot configuration plan (v2, updated 28 Nov 2026)
- Source parameters: EK3_SRC1_POSXY/POSZ/VELXY/VELZ, GPS1_TYPE (MAVLink = 14 for GPS_INPUT), GPS1_DELAY_MS (85 ms, D-025
  era), SIM_GPS1_ENABLE (SITL only, 0). Values in deploy/sitl/vnav_s1.parm for SITL; the same values on the aircraft.
- Apply at BOOT only: these parameters take effect after a flight-controller reboot. The operator procedure sets them, then
  reboots, then waits for the link.
- Pre-flight BIT check gps_driver_active: the active GPS driver must be MAVLink, shown by GPS_RAW_INT fix type and satellite
  count matching the GPS_INPUT fc_bridge is sending. Otherwise: no-go, GPS_DRIVER_WRONG.
- MAVLink identities (D-027): companion computer sysid 1 comp 191 signing link 1; ground station 255/190 link 2; simulator
  253/200 link 3 (SITL only). Each client signs with its own link ID.


## Security: who may change the signing key (SETUP_SIGNING), 4.7.3 source, 28 Nov 2026
- Source: libraries/GCS_MAVLink/GCS_Signing.cpp (handle_setup_signing). A SETUP_SIGNING message is accepted from ANY link,
  including an unsigned one, when the vehicle is DISARMED. It replaces the single global signing key, saves it to storage,
  and activates it on all links at once. It is refused only when armed. Channel 0 also accepts unsigned packets by design
  (accept_unsigned_callback: "assumed to be secure channel"; on ChibiOS boards that is USB).
- Consequence: a telemetry link that can reach the autopilot while disarmed can change the key and lock out the companion
  computer and the ground station. Measured in SITL on 28 Nov 2026 (another session's run did exactly that).
- Operational mitigations for the aircraft (required; recorded in the FMEA as hazard H-SIGN):
  1. Keys are set only on the ground, through a controlled procedure, with the vehicle on the bench, over USB (channel 0)
     or a wired console, by a named operator, and logged.
  2. Telemetry and the companion link never send SETUP_SIGNING; the BIT (gps_driver_active, signed-link check) fails if the
     key fingerprint does not match the expected one.
  3. Key material lives outside git with owner-only permissions (the loader enforces mode 600 and refuses in-repo keys).
  4. A STATUSTEXT from the autopilot on a key change is treated as an alarm by the ground station and by the recorder.
  5. Each client keeps its own identity and link ID (D-027), so a stray client cannot silently take another's stream.

## Flight link channel and key provisioning (design correction, 28 Nov 2026)
- The companion (Jetson) connects to the Cube Orange+ through a TELEM port that is NOT channel 0. On the Cube, channel 0 is
  USB, and 4.7.3 accepts unsigned and bad-signature packets on channel 0 (accept_unsigned_callback), so a link on channel 0
  cannot prove its key. The companion must use TELEM2 (a non-zero channel) for the flight link.
- USB must NOT be connected in flight. A USB connection is an unsigned channel 0 and is a hazard (H-SIGN).
- Keys are provisioned once, on the ground, by the provisioning step (sim/v2/split/provision.py on SITL; the operator
  procedure on the aircraft), before any signed traffic. Normal companion starts never send SETUP_SIGNING.
- The pre-flight BIT checks: the companion link channel (no-go CHANNEL_ZERO), the signing key by a signed probe on a
  non-zero channel (no-go KEY_MISMATCH), and exactly one client on the flight link (UNEXPECTED_CLIENT).
- SITL wiring that mirrors this: serial 0 (5760) simulator clock and simulator bridge (simulator only); serial 1 (5762)
  companion, VNAV_FC_CHANNEL=1; serial 2 (5763) ground station (director) and the signing probe. The SITL build exposes three
  TCP serial ports; a serial 3 is not available in this build.

## 10. Requirements added 28 Nov 2026 (SR-37 to SR-41)

**SR-37 take-off georeference check (F24, labelled deviation), revised 28 Nov 2026.** A VPS fix cannot exist on the ground, so the
check runs on the accepted in-band fixes during the climb, before the route begins. The decision uses the MEDIAN of the first
`TAKEOFF_N_FIXES` (5) accepted fixes against the take-off point. The limit is 3 sigma of the expected fix accuracy
(`takeoff_limit_m`: map pixel size, boresight residual times AGL, the fix's sigma), never below `TAKEOFF_LIMIT_M` (10 m). At 160 m
with a 0.5 m map the limit is the 10 m floor (the reference is unchanged); at 3.3 km on a 10 m map it is about 45 m (a fixed 10 m
limit refused every fix there). Until the decision the fixes are USED (PENDING, the verification gate already passed): withholding them made the
estimate drift on VIO alone and the later fixes followed the drift, so the check then refused a correct map (flight
merge-b-final2-nominal-s7). The cost: up to five fixes can reach the estimate before the decision; a MAP_OFFSET then refuses all
later fixes. A persistent disagreement sets `MAP_OFFSET`; one bad fix cannot decide it. A 30 m map shift is caught at 160 m; at 3 km it is inside the expected accuracy and is NOT caught
by this check (stated limit: the continuous GNSS comparison, SR-38, is the defence there and is not wired). Code: `services/vps/georef.py` (`GeorefCheck.takeoff`),
`services/vps/runner.py`, `sim/v2/live.py` (reference harness, same check). Test: `tests/test_v2_georef.py`; split flight with a
30 m map shift (`sim/v2/split/make_map_package.py --shift-e 30`): fixes refused, GPS_INPUT stops, FC LAND ~8 s after the stop.

**SR-38 continuous GNSS comparison (F24, OPEN).** `compare_gnss` compares the VPS track with an independent GNSS track over a
20-fix window: a disagreement beyond 10 m, or scatter above 3 m, raises `MAP_OFFSET`. Not wired: SITL has no GNSS source
(idea: second simulated GPS, GPS2_RAW). Open item in requirements §8.

**SR-07 detail (integrity).** A protection level above `INTEGRITY_ALERT_LIMIT_M` (50 m) sends no GPS_INPUT at all (`gps_input_fields`
returns None), so the FC sees no fix rather than a fix with a low claimed accuracy. Verified in split flights with the 30 m shift.

**SR-39 near-ground hold.** At AGL at most `NEAR_GROUND_AGL_M` (3 m) the estimate holds position with zero velocity and
stationary=True. With no fix and a paused stream the position stays fixed. Code: `sim/v2/pipeline.py` (shared with the reference
harness). Test: `tests/test_v2_near_ground.py`.

**SR-40 position-only GPS_INPUT.** `VNAV_GPS_VELOCITY=0` sends zero horizontal velocity with the ignore bit 8 set. The BIT and the
configuration plan then require `EK3_SRC1_VELXY` to be read back (the companion's read-back list was missing it; fixed on 28 Nov).
Test: `tests/test_v2_position_only.py`, `tests/test_v2_supervisor.py`.

**SR-41 frozen camera (F23).** A frozen frame is never forwarded as usable. Capture publishes it unusable with reason
CAMERA_FROZEN; VIO turns that into a failed sample with the same reason, so VIO reports not OK and never zero motion. The BIT
`camera_frozen` check is a no-go on a frozen window and NO_INPUT when the measurement is missing. Thresholds are targets to be
calibrated on the Jetson camera (OV9281 and AR0234). Known limit: the check tells a frozen camera from a static scene only because sensor noise makes
consecutive frames differ. A camera with no noise (a synthetic or processed feed) would look frozen while the vehicle hovers.
Real sensors have noise; the simulator adds it. Calibrate the threshold on the Jetson camera.
**Motion gate (added 28 Nov, as specified).** The frozen flag counts only while the FC reports horizontal motion above 1 m/s
(`horiz_speed_mps` from the FC's GLOBAL_POSITION_INT, carried in FcState). An unknown speed counts as moving. The first version
had no motion gate and raised CAMERA_FROZEN on the still simulated scene (the simulator adds no sensor noise), which is a
false alarm; the motion gate removes it. Measured: split freeze flight gate6-fault-freeze, frozen frames 211.8 to 259.9 s (fault
window 200 to 260 s), zero VIO valid samples during them, truth criteria pass (3.0 m, 3.1 m, 0 violations).

## 11. Truth-based criteria and the protection-level bound (28 Nov 2026)
**Truth criteria (SR-42).** Pass criteria include: C1 max estimate error vs truth 25 m; C2 max route deviation 25 m; C3 zero
protection-level violations. Labelled SIMULATION ONLY. Code: `sim/v2/truth_criteria.py`. Used by `sim/v2/live.py` and the split
director (truth from the simulator bridge, `truth.jsonl`).

**Protection level bounds the error (SR-43, F25).** Session 2's A+B flight showed a self-consistent wrong position: the estimate
was 1,119 m from truth, the protection level was above 50 m on most breach ticks, and on 2,039 published ticks the error was
above the protection level. v2 stops GPS_INPUT above the 50 m alert limit (SR-07); the algo-a branch had no such rule.
Open: the protection level is not yet shown to bound the error in any v2 flight with a real fault; the v2 reference runs show zero
violations on nominal flights only.


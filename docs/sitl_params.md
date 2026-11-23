# ArduCopter SITL parameters (firmware 4.7.3, git tag Copter-4.7.3, commit d9c5097)

Labels: **live** = read from the running SITL by PARAM_REQUEST_READ on 23 Nov 2026.
**source** = found in the ArduPilot 4.7.3 source tree in ~/ardupilot. **unresolved** = not confirmed.

| Parameter | Value | Basis | Use in this project |
|---|---|---|---|
| FRAME_CLASS | 1 (Quad) | live (copter defaults file) | Needed for pre-arm frame check |
| FRAME_TYPE | 0 (Plus) | live | SITL airframe |
| GPS1_TYPE | 14 (MAVLink, GPS_TYPE_MAV) | live; value 14 in source AP_GPS.h | GPS_INPUT is the only position source |
| GPS1_DELAY_MS | 150 | live; key 18 in AP_GPS.cpp | Set to match the VPS/GPS latency model; not yet tuned |
| SIM_GPS1_ENABLE | 0 | live; SIM_GPS.cpp (SIM_GPS1_ prefix) | Simulated GPS off, so no physics GPS leaks in |
| EK3_SRC1_POSXY | 3 (GPS) | live | EKF3 horizontal position from GPS_INPUT |
| FS_EKF_ACTION | 1 | live; ArduCopter ekf_check.cpp | EKF failsafe action (do not disable) |
| FS_EKF_THRESH | 0.8 | live; ekf_check.cpp | EKF failsafe threshold (do not disable) |
| FS_THR_ENABLE | 1 | live | Throttle failsafe on (do not disable) |
| FS_GCS_ENABLE | 0 | live | GCS failsafe off (no GCS in the test) |
| FENCE_ENABLE | 0 | live | Fence off in SITL; to be enabled for flight tests |
| BATT_MONITOR | 4 | live | Battery monitor in SITL |
| RC7_OPTION | 7 | live (default) | Not used for the test |
| RC switch option 90 | EKF_SOURCE_SET | source RC_Channel.h:258 | Not assigned in this SITL (RC1..RC12 checked live: none is 90) |
| ARMING_SKIPCHK | 0 (no checks skipped) | live; renamed from ARMING_CHECK (AP_Arming.cpp:160 comment "index 8 was CHECK ... became SKIPCHK") | Arming checks fully enabled. Do not set non-zero |
| SR0_* stream rates | unresolved | not readable by name | Telemetry observed: SIM_STATE, ATTITUDE, GLOBAL_POSITION_INT, EXTENDED_SYS_STATE at about 38-40 Hz after MAV_CMD_SET_MESSAGE_INTERVAL |

## Observed behaviour (SITL, live)

- GPS_INPUT is accepted only with a valid GPS week and time of week (time_week > 0). Without them the status stays at fix 1.
- EKF3 follows a 30 m east GPS_INPUT offset in about 3.6 s (offset_gps_test.py).
- Arm (ack 0), guided takeoff to 160 m (ack 0), climb to 149.7 m (arm_takeoff_probe.py). Arming checks were left on.
- Probe limitation (recorded, not a pass): the probe sent a fixed altitude (920 m) and zero velocity while the vehicle climbed. The EKF logged "GPS Glitch or Compass error" at 19.9 s and 80.6 s. The closed loop must send altitude (home + AGL) and velocity from the chain.
- SIM_STATE (msg 108, named SIM_STATE in pymavlink) gives true lat/lon (1e-7 deg), alt (MSL), attitude and velocity at about 40 Hz. It is ground truth for the loop only, never fed to the estimator.

## Firmware version check

AUTOPILOT_VERSION: major 4, minor 7, patch 3 (read by vnav_sitl.firmware_version()).


## Update 23 Nov 2026: GPS_INPUT content and closed-loop status (WORK IN PROGRESS)

- EK3_SRC1_POSZ = 1 (baro), EK3_SRC1_VELZ = 3 (GPS), read live.
- **GPS_INPUT decision.** Horizontal position and horizontal velocity from the chain, with honest accuracy. Altitude is sent as home altitude plus the measured AGL (baro-consistent, not a fixed value). Vertical velocity is marked ignored (ignore bit 16), because the chain has no trustworthy vertical velocity. AHRS home needs altitude: with altitude ignored, the arm check reported "AHRS: waiting for home" (observed).
- **speed_accuracy** is the velocity accuracy. A bug set it to the horizontal position accuracy; fixed in vnav_mavlink.build_gps_input (speed_acc_mps argument).
- **GPS1_DELAY_MS** set to 70 in sitl/vnav_sitl.parm. Measured frame-to-send in the nominal run: median 51 ms, p95 63 ms, max 265 ms (SITL, synthetic renders). Read-back after restart not yet verified.
- WPNAV_SPEED 1000 added to sitl/vnav_sitl.parm for 10 m/s route speed. Read-back returned None (not verified).

## Closed-loop status (nominal run, SITL, synthetic world, OV9281 2.8 mm calculated profile)

- Arm and takeoff accepted; climb to about 160 m; chain runs for about 310 s at 10 Hz.
- GPS_INPUT rate measured 3.9 Hz (target 5 Hz) on this run.
- VPS accepted 0 of 311 attempts. PF and EKF error about 225 m median. PF 2-sigma coverage 0 %.
- **Blocker:** during the climb with a fixed home point, the vehicle drifts about 125 m south-west by 125 m altitude (truth, climb diagnostic). The vehicle is therefore ~160 m from the chain's start point at route start. Cause not yet established (candidates: EKF yaw alignment completes only after takeoff, GPS velocity held at zero during climb). Not diagnosed.
- Not yet run: failsafes (fix removal, forced LOST, stream stop), honest-simulation error model (implemented as flags, not yet validated), 2-sigma coverage test.


## Update 23 Nov 2026 (Part 3): verified facts and open fault

Verified live or in source:
- SIM_WIND_SPD = 0.0, SIM_WIND_DIR = 180, SIM_WIND_TURB = 0.0 (no wind in this SITL). The climb drift is NOT wind.
- WPNAV_SPEED is renamed WP_SPD in 4.7 (AC_WPNav.cpp:141). Set WP_SPD 1000 in sitl/vnav_sitl.parm. Read-back of WP_SPD by name: see the run log (not verified in this record).
- GPS1_DELAY_MS read back as 70 after restart (live).
- ARMING_SKIPCHK = 0 (live).
- ESTIMATOR_STATUS (230) is not available in this build ("No ap_message for mavlink id (230)"). Use EKF_STATUS_REPORT (193): flags and variances only, no innovation ratios.
- SIM_STATE (108): lat/lon FLOAT fields carry ~7 digits (about 0.09 m steps). Use lat_int/lon_int (int32, degE7). Velocity vn/ve/vd are m/s, NED.
- AHRS home needs a GPS fix with altitude and a horizontal accuracy and velocity accuracy small enough: with 0.5 m / 0.1 m/s the origin is set; with 5 m or 1 m/s it is not (observed).
- VIO-off below 60 m must be reported to the health monitor as "OFF", not "LOST".

Open fault (NOT resolved): the VIO north motion does not match the logged SITL truth on the climb.
- Offline replay (exact truth positions and attitudes): north sum +1.1 m against truth -10.2 m; east sum +4.1 m against +1.9 m.
- Unit tests pass: constant steps, attitude swings of 8-10 deg, yaw 20 deg (tests/test_vio_axes.py). So the fault needs the real climb sequence to show.
- Ruled out: wind; the attitude alone (replay with yaw or roll/pitch zero still fails); stale truth (fixed); the float lat/lon quantisation (fixed); a plain median over tracks (consensus mean does not change it).
- Not yet resolved: whether the renderer and the logged truth disagree on the north motion in that window. Phase-correlation check was inconclusive (sub-pixel, noisy).

Closed-loop status: arm, takeoff and the chain from the first tick work. The GPS_INPUT sender runs at 10 Hz. Frame-to-send latency median about 55-63 ms (p99 about 100 ms, SITL, synthetic). The route has not been flown.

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
| ARMING_CHECK | unresolved | PARAM_REQUEST_READ returned no value; grep for the name in AP_Arming found nothing | Arming checks are NOT disabled. Name and value to be confirmed |
| SR0_* stream rates | unresolved | not readable by name | Telemetry observed: SIM_STATE, ATTITUDE, GLOBAL_POSITION_INT, EXTENDED_SYS_STATE at about 38-40 Hz after MAV_CMD_SET_MESSAGE_INTERVAL |

## Observed behaviour (SITL, live)

- GPS_INPUT is accepted only with a valid GPS week and time of week (time_week > 0). Without them the status stays at fix 1.
- EKF3 follows a 30 m east GPS_INPUT offset in about 3.6 s (offset_gps_test.py).
- Arm (ack 0), guided takeoff to 160 m (ack 0), climb to 149.7 m (arm_takeoff_probe.py). Arming checks were left on.
- Probe limitation (recorded, not a pass): the probe sent a fixed altitude (920 m) and zero velocity while the vehicle climbed. The EKF logged "GPS Glitch or Compass error" at 19.9 s and 80.6 s. The closed loop must send altitude (home + AGL) and velocity from the chain.
- SIM_STATE (msg 108, named SIM_STATE in pymavlink) gives true lat/lon (1e-7 deg), alt (MSL), attitude and velocity at about 40 Hz. It is ground truth for the loop only, never fed to the estimator.

## Firmware version check

AUTOPILOT_VERSION: major 4, minor 7, patch 3 (read by vnav_sitl.firmware_version()).

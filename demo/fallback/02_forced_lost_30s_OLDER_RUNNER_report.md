# Run report: fail_lost30

**Labels:** **SITL** · **SYNTHETIC world** · **calculated OV9281 2.8 mm profile** · **VIO ERROR MODEL, not image-based VIO** · **VIO attitude: imu (IMU stand-in: truth + random walk 1e-4 rad/tick)**

**Git commit (report generated from):** `eb8ecb7`  
**Run folder:** `/home/jetson/vnav/logs/closed_loop/fail_lost30`

## Outcome

- Stop reason: **timeout**; route ticks 3707; total ticks 4782
- Drop share of VPS fixes 0.0; forced LOST window [60.0, 30.0]; stream stop None
- VPS attempts 174, accepted 84, reasons {'outside_envelope': 90, 'accepted': 84}
- Filter vs truth (route): median 5.729 m, p95 10.809 m, max 11.58 m
- EKF3 vs truth (route): median 7.675 m, p95 40.921 m, max 42.227 m
- Reported 2-sigma coverage: 0.35
- Frame-to-send latency (ms): median 79.016, p95 140.576, p99 177.044, max 758.565
- GPS_INPUT rate: 10.0 Hz; largest EKF jump per tick: 40.825 m
- EKF flags seen: [37, 167, 831]; max position variance 0.32
- Mode/ack results: {'511': 0, '176': 0, '400': 0, '22': 0}

## MoP pass checks

| Check | Result |
|---|---|
| GPS1_DELAY_MS within ArduPilot limit (<= 250 ms) | **PASS** |
| Frame-to-send max < 250 ms | **FAIL** |
| GPS_INPUT rate 5-10 Hz | **PASS** |
| Filter median error <= 15 m (MoP phase 9) | **PASS** |
| Filter p95 error <= 50 m (MoP phase 9) | **PASS** |
| Reported 2-sigma covers truth >= 90 % (MoP 9.2) | **FAIL** |
| Arming checks on (ARMING_SKIPCHK 0) | **PASS** |

## Parameters (read back from the running SITL at the start of this run)

| Parameter | Value |
|---|---|
| GPS1_TYPE | 14.0 |
| GPS1_DELAY_MS | 85.0 |
| SIM_GPS1_ENABLE | 0.0 |
| ARMING_SKIPCHK | 0.0 |
| EK3_SRC1_POSXY | 3.0 |
| EK3_SRC1_POSZ | 1.0 |
| EK3_SRC1_VELZ | 3.0 |
| FS_EKF_ACTION | 1.0 |
| FS_EKF_THRESH | 0.800000011920929 |
| FS_THR_ENABLE | 1.0 |
| WP_SPD | 1000.0 |
| FENCE_ENABLE | 0.0 |

Run settings: VIO `model`, VIO attitude `imu`, drop 0.0, LOST window 60.0 s + 30.0 s, stream stop None s

## Failsafe and mode events (time in s from script start)

| t (s) | type | text |
|---|---|---|
| 0.2 | statustext | ArduPilot Ready |
| 0.2 | statustext | AHRS: DCM active |
| 0.3 | statustext | GPS 1: specified as MAV |
| 0.4 | statustext | GPS 1: detected MAV |
| 0.5 | statustext | RC7: SaveWaypoint LOW |
| 0.8 | mode | 0 |
| 2.2 | statustext | EKF3 IMU0 initialised |
| 2.2 | statustext | EKF3 IMU1 initialised |
| 2.2 | statustext | AHRS: EKF3 active |
| 3.9 | statustext | EKF3 IMU0 tilt alignment complete |
| 3.9 | statustext | EKF3 IMU1 tilt alignment complete |
| 4.0 | statustext | EKF3 IMU1 MAG0 initial yaw alignment complete |
| 4.0 | statustext | EKF3 IMU0 MAG0 initial yaw alignment complete |
| 12.32 | statustext | EKF3 IMU1 origin set |
| 12.32 | statustext | EKF3 IMU0 origin set |
| 12.32 | statustext | Field Elevation Set: 920m |
| 25.13 | mode | 4 |
| 26.23 | statustext | PreArm: Need Position Estimate |
| 27.13 | statustext | Arm: Need Position Estimate |
| 31.13 | statustext | Arm: Need Position Estimate |
| 35.14 | statustext | Arm: Need Position Estimate |
| 39.14 | statustext | Arm: Need Position Estimate |
| 39.34 | statustext | EKF3 IMU1 is using GPS |
| 39.54 | statustext | EKF3 IMU0 is using GPS |
| 43.15 | statustext | Arming motors |
| 48.75 | statustext | EKF3 IMU0 MAG0 in-flight yaw alignment complete |
| 48.75 | statustext | EKF3 IMU1 MAG0 in-flight yaw alignment complete |
| 71.97 | statustext | EKF3 lane switch 1 |
| 71.97 | statustext | EKF primary changed:1 |
| 72.07 | statustext | EKF3 lane switch 0 |
| 72.07 | statustext | EKF primary changed:0 |
| 107.61 | route_start |  |
| 167.62 | forced_lost_on |  |
| 175.47 | statustext | EKF3 lane switch 1 |
| 175.47 | statustext | EKF primary changed:1 |
| 175.57 | mode | 9 |
| 175.57 | statustext | EKF variance |
| 175.57 | statustext | EKF Failsafe: changed to Land Mode |
| 182.71 | statustext | EKF3 IMU0 stopped aiding |
| 182.71 | statustext | EKF3 IMU1 stopped aiding |
| 189.77 | statustext | SmartRTL deactivated: bad position |
| 197.68 | forced_lost_off |  |
| 197.88 | statustext | EKF3 IMU1 is using GPS |
| 197.88 | statustext | EKF3 IMU0 is using GPS |
| 198.79 | statustext | EKF Failsafe Cleared |
| 296.15 | statustext | SIM Hit ground at 0.496941 m/s |
| 298.25 | statustext | Disarming motors |
| 298.25 | statustext | EKF primary changed:0 |

## Plots

![01_topdown.png](plots/01_topdown.png)
![02_error_2sigma.png](plots/02_error_2sigma.png)
![03_altitude.png](plots/03_altitude.png)
![04_health.png](plots/04_health.png)
![05_latency_hist.png](plots/05_latency_hist.png)

## Video

`sitl_replay.mp4` (H.264, side by side: camera north-up view and top-down map; labels on every frame). The camera panel shows the most recent saved frame (one every 0.5 s when frames were saved).

## Files in this folder

- `dataflash.BIN`
- `events.json`
- `gps_input_sends.json`
- `params.json`
- `sitl_replay.mp4`
- `summary.json`
- `ticks.jsonl`
- plots/ (5 PNG), frames/ (349 JPEG camera frames)

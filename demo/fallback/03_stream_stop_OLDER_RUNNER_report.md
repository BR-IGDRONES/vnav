# Run report: fail_streamstop

**Labels:** **SITL** · **SYNTHETIC world** · **calculated OV9281 2.8 mm profile** · **VIO ERROR MODEL, not image-based VIO** · **VIO attitude: imu (IMU stand-in: truth + random walk 1e-4 rad/tick)**

**Git commit (report generated from):** `eb8ecb7`  
**Run folder:** `/home/jetson/vnav/logs/closed_loop/fail_streamstop`

## Outcome

- Stop reason: **timeout**; route ticks 3718; total ticks 4793
- Drop share of VPS fixes 0.0; forced LOST window [None, 0.0]; stream stop 60.0
- VPS attempts 175, accepted 84, reasons {'outside_envelope': 91, 'accepted': 84}
- Filter vs truth (route): median 10.447 m, p95 13.526 m, max 13.655 m
- EKF3 vs truth (route): median 26.394 m, p95 60.984 m, max 63.476 m
- Reported 2-sigma coverage: 0.213
- Frame-to-send latency (ms): median 94.577, p95 154.073, p99 173.349, max 213.963
- GPS_INPUT rate: 10.0 Hz; largest EKF jump per tick: 2.203 m
- EKF flags seen: [37, 167, 831]; max position variance 0.202
- Mode/ack results: {'511': 0, '176': 0, '400': 0, '22': 0}

## MoP pass checks

| Check | Result |
|---|---|
| GPS1_DELAY_MS within ArduPilot limit (<= 250 ms) | **PASS** |
| Frame-to-send max < 250 ms | **PASS** |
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

Run settings: VIO `model`, VIO attitude `imu`, drop 0.0, LOST window None s + 0.0 s, stream stop 60.0 s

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
| 12.31 | statustext | EKF3 IMU1 origin set |
| 12.31 | statustext | EKF3 IMU0 origin set |
| 12.31 | statustext | Field Elevation Set: 920m |
| 25.12 | mode | 4 |
| 26.22 | statustext | PreArm: Need Position Estimate |
| 27.12 | statustext | Arm: Need Position Estimate |
| 31.13 | statustext | Arm: Need Position Estimate |
| 35.13 | statustext | Arm: Need Position Estimate |
| 39.13 | statustext | Arm: Need Position Estimate |
| 39.33 | statustext | EKF3 IMU1 is using GPS |
| 39.53 | statustext | EKF3 IMU0 is using GPS |
| 43.14 | statustext | Arming motors |
| 48.74 | statustext | EKF3 IMU0 MAG0 in-flight yaw alignment complete |
| 48.74 | statustext | EKF3 IMU1 MAG0 in-flight yaw alignment complete |
| 107.6 | route_start |  |
| 167.67 | stream_stopped |  |
| 175.72 | statustext | EKF3 lane switch 1 |
| 175.72 | statustext | EKF primary changed:1 |
| 175.82 | mode | 9 |
| 175.82 | statustext | EKF variance |
| 175.82 | statustext | EKF Failsafe: changed to Land Mode |
| 182.79 | statustext | EKF3 IMU0 stopped aiding |
| 182.79 | statustext | EKF3 IMU1 stopped aiding |
| 189.81 | statustext | SmartRTL deactivated: bad position |
| 301.09 | statustext | SIM Hit ground at 0.497937 m/s |
| 303.2 | statustext | Disarming motors |
| 303.3 | statustext | EKF primary changed:0 |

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
- plots/ (5 PNG), frames/ (351 JPEG camera frames)

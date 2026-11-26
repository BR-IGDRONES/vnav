# Run report: v7_drop50

**Labels:** **SITL** · **SYNTHETIC world** · **calculated OV9281 2.8 mm profile** · **VIO ERROR MODEL, not image-based VIO** · **VIO attitude: imu (IMU stand-in: truth + random walk 1e-4 rad/tick)**

**Git commit (report generated from):** `8a8ee97`  
**Run folder:** `/home/jetson/vnav/logs/closed_loop/v7_drop50`

## Outcome

- Stop reason: **completed**; route ticks 1824; total ticks 4142
- Drop share of VPS fixes 0.5; forced LOST window [None, 0.0]; stream stop None
- VPS attempts 414, accepted 96, reasons {'removed_by_test': 215, 'outside_envelope': 103, 'accepted': 96}
- Filter vs truth (route): median 0.573 m, p95 1.156 m, max 1.294 m
- EKF3 vs truth (route): median 1.186 m, p95 2.151 m, max 2.517 m
- Reported 2-sigma coverage: 1.0
- Frame-to-send latency (ms): median 112.806, p95 152.219, p99 166.788, max 231.384
- GPS_INPUT rate: 10.0 Hz; largest EKF jump per tick: 2.221 m
- EKF flags seen: [831]; max position variance 0.391
- Mode/ack results: {'511': 0, '176': 0, '400': 0, '22': 0}

- **Frame-to-send ages above 250 ms: 0 of 4149 sends**
  (SENDS are GPS_INPUT sends; their ages are staleness of the state at send time. See stall_log.jsonl if present.)
- Watchdog: 1 main-loop stalls over 300 ms; 2 garbage-collection pauses over 50 ms

## MoP pass checks

| Check | Result |
|---|---|
| GPS1_DELAY_MS within ArduPilot limit (<= 250 ms) | **PASS** |
| Frame-to-send max < 250 ms | **PASS** |
| GPS_INPUT rate 5-10 Hz | **PASS** |
| Filter median error <= 15 m (MoP phase 9) | **PASS** |
| Filter p95 error <= 50 m (MoP phase 9) | **PASS** |
| Reported 2-sigma covers truth >= 90 % (MoP 9.2) | **PASS** |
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

Run settings: VIO `model`, VIO attitude `imu`, drop 0.5, LOST window None s + 0.0 s, stream stop None s

## Failsafe and mode events (time in s from script start)

| t (s) | type | text |
|---|---|---|
| 0.2 | statustext | ArduPilot Ready |
| 0.2 | statustext | AHRS: DCM active |
| 0.2 | statustext | GPS 1: specified as MAV |
| 0.3 | statustext | GPS 1: detected MAV |
| 0.5 | statustext | RC7: SaveWaypoint LOW |
| 0.8 | mode | 0 |
| 2.2 | statustext | EKF3 IMU0 initialised |
| 2.2 | statustext | EKF3 IMU1 initialised |
| 2.2 | statustext | AHRS: EKF3 active |
| 3.91 | statustext | EKF3 IMU0 tilt alignment complete |
| 3.91 | statustext | EKF3 IMU1 tilt alignment complete |
| 4.0 | statustext | EKF3 IMU1 MAG0 initial yaw alignment complete |
| 4.01 | statustext | EKF3 IMU0 MAG0 initial yaw alignment complete |
| 12.21 | statustext | EKF3 IMU1 origin set |
| 12.31 | statustext | EKF3 IMU0 origin set |
| 12.31 | statustext | Field Elevation Set: 920m |
| 25.12 | mode | 4 |
| 26.22 | statustext | PreArm: Need Position Estimate |
| 27.12 | statustext | Arm: Need Position Estimate |
| 31.12 | statustext | Arm: Need Position Estimate |
| 35.13 | statustext | Arm: Need Position Estimate |
| 39.13 | statustext | Arm: Need Position Estimate |
| 39.33 | statustext | EKF3 IMU1 is using GPS |
| 39.53 | statustext | EKF3 IMU0 is using GPS |
| 43.13 | statustext | Arming motors |
| 48.74 | statustext | EKF3 IMU0 MAG0 in-flight yaw alignment complete |
| 48.74 | statustext | EKF3 IMU1 MAG0 in-flight yaw alignment complete |
| 107.68 | route_start |  |
| 290.5 | route_done_land |  |
| 290.6 | mode | 9 |
| 412.18 | statustext | SIM Hit ground at 0.500669 m/s |
| 414.29 | statustext | Disarming motors |

## Plots

![01_topdown.png](plots/01_topdown.png)
![02_error_2sigma.png](plots/02_error_2sigma.png)
![03_altitude.png](plots/03_altitude.png)
![04_health.png](plots/04_health.png)
![05_latency_hist.png](plots/05_latency_hist.png)
![cpu ram temp](plots/06_cpu_ram_temp.png)

## Video

`sitl_replay.mp4` (H.264, side by side: camera north-up view and top-down map; labels on every frame). The camera panel shows the most recent saved frame (one every 0.5 s when frames were saved).

## Files in this folder

- `dataflash.BIN`
- `events.json`
- `gps_input_sends.json`
- `params.json`
- `sitl_replay.mp4`
- `stall_log.jsonl`
- `summary.json`
- `tegrastats.txt`
- `ticks.jsonl`
- `vps.jsonl`
- plots/ (5 PNG), frames/ (828 JPEG camera frames)

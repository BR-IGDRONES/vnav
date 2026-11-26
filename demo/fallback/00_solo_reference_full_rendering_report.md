# Run report: ref_solo_full

**Labels:** **SITL** · **SYNTHETIC world** · **calculated OV9281 2.8 mm profile** · **VIO ERROR MODEL, not image-based VIO** · **VIO attitude: imu (IMU stand-in: truth + random walk 1e-4 rad/tick)**

**Git commit (report generated from):** `e140c89`  
**Run folder:** `/home/jetson/vnav/logs/closed_loop/ref_solo_full`

## Outcome

- Stop reason: **completed**; route ticks 1809; total ticks 4044
- Drop share of VPS fixes 0.0; forced LOST window [None, 0.0]; stream stop None
- VPS attempts 404, accepted 193, reasons {'outside_envelope': 211, 'accepted': 193}
- Filter vs truth (route): median 0.526 m, p95 0.93 m, max 1.09 m
- EKF3 vs truth (route): median 0.972 m, p95 2.005 m, max 2.966 m
- Reported 2-sigma coverage: 1.0
- Frame-to-send latency (ms): median 124.381, p95 171.03, p99 200.707, max 251.308
- GPS_INPUT rate: 10.0 Hz; largest EKF jump per tick: 2.887 m
- EKF flags seen: [831]; max position variance 0.504
- Mode/ack results: {'511': 0, '410': 4, '176': 0, '400': 0, '22': 0}

- **Frame-to-send ages above 250 ms: 1 of 4079 sends**; first at t = -1.0 s (age 251 ms)
  (SENDS are GPS_INPUT sends; their ages are staleness of the state at send time. See stall_log.jsonl if present.)
- Watchdog: 1 main-loop stalls over 300 ms; 2 garbage-collection pauses over 50 ms

## MoP pass checks

| Check | Result |
|---|---|
| GPS1_DELAY_MS within ArduPilot limit (<= 250 ms) | **PASS** |
| Frame-to-send max < 250 ms | **FAIL** |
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

Run settings: VIO `model`, VIO attitude `imu`, drop 0.0, LOST window None s + 0.0 s, stream stop None s

## Failsafe and mode events (time in s from script start)

| t (s) | type | text |
|---|---|---|
| 0.2 | statustext | GPS 1: detected MAV |
| 0.8 | mode | 0 |
| 10.21 | statustext | EKF3 IMU0 origin set |
| 10.21 | statustext | EKF3 IMU1 origin set |
| 10.22 | statustext | Field Elevation Set: 920m |
| 25.17 | mode | 4 |
| 26.27 | statustext | PreArm: Need Position Estimate |
| 27.17 | statustext | Arm: Need Position Estimate |
| 31.17 | statustext | EKF3 IMU0 is using GPS |
| 31.18 | statustext | Arm: Need Position Estimate |
| 31.27 | statustext | EKF3 IMU1 is using GPS |
| 35.18 | statustext | Arming motors |
| 40.88 | statustext | EKF3 IMU0 MAG0 in-flight yaw alignment complete |
| 40.88 | statustext | EKF3 IMU1 MAG0 in-flight yaw alignment complete |
| 99.74 | route_start |  |
| 283.56 | route_done_land |  |
| 283.66 | mode | 9 |
| 407.41 | statustext | Disarming motors |

## Plots

![01_topdown.png](plots/01_topdown.png)
![02_error_2sigma.png](plots/02_error_2sigma.png)
![03_altitude.png](plots/03_altitude.png)
![04_health.png](plots/04_health.png)
![05_latency_hist.png](plots/05_latency_hist.png)

## Video

`sitl_replay.mp4` (H.264, side by side: camera north-up view and top-down map; labels on every frame). The camera panel shows the most recent saved frame (one every 0.5 s when frames were saved).

## Files in this folder

- `events.json`
- `gps_input_sends.json`
- `params.json`
- `sitl_replay.mp4`
- `stall_log.jsonl`
- `summary.json`
- `ticks.jsonl`
- `vps.jsonl`
- plots/ (5 PNG), frames/ (808 JPEG camera frames)

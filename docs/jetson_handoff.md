# Jetson hand-off: test plan for the hardware run (VNAV v2)

Status: **plan, not run.** Nothing in this document has been measured on a Jetson. Every number below is a target
(the "TARGET" label) or a value to measure. The SITL and VPS results in `docs/phase2_gate.md` do not stand in for any of them.

Labels used here: **SITL** (ArduCopter 4.7.3 simulator), **SIMULATION** (the synthetic or Sentinel-2 world and the simulated
camera and sensor noise), **DECLARED** (a platform value written in the configuration, not read from the hardware),
**HARDWARE** (measured on the Jetson with the real sensors).

## 1. What SITL cannot show (why this plan exists)
- Real camera timing, exposure, rolling shutter, lens and dirt (the OV9281 and AR0234 profiles are calculated, not calibrated;
  `docs/calibration_ov9281.md`).
- TensorRT and CUDA matcher timing and memory on the Jetson (the VPS on the VPS machine runs SIFT; the ONNX XFeat and ALIKED
  backends are not timed on a Jetson).
- Thermal behaviour, throttling and the power mode (`temperature` and `power_mode` are DECLARED in SITL).
- The real flight controller link: TELEM2 wiring, the MAVLink 2 signing key on the real serial port, the GPS driver on the real
  FC, and the EKF on a real IMU.
- The real sensor's noise, which the CAMERA_FROZEN rule depends on (SR-41).

## 2. Pre-flight order on the bench (no props, no battery on the FC unless stated)
1. Install with the installer (`docs/jetson_install_guide.md`). Record `deploy/install.sh dry-run` output and the platform checks.
2. Camera alone (section 3.1), then the BIT with the camera only (section 3.5).
3. TELEM2 link and signing (section 3.4). **Never connect the FC motors or propellers for these steps.**
4. Full BIT on the bench, then a tethered hover only after the FC's own pre-arm checks pass without the companion.

## 3. Tests

### 3.1 Camera on the Jetson (HARDWARE)
| Measurement | Target (TARGET) | How |
|---|---|---|
| Delivered frame rate, OV9281 | at least 80 % of 79.9 fps (the value delivered in the datasheet test, `docs/ov9281_bringup.md`) | capture log, 10 minutes, `capture` rate metric |
| Missing or repeated sequence numbers over 30 minutes | 0 gaps above 2 frames | `SEQ_GAP` count in the recording |
| Frame timing jitter | p99 interval within 1.5 x nominal | recording `t_ns` |
| Dark and saturated frames | `SATURATED`/`BLUR` reasons reported, never used | point the lens at a light and a dark target |
| Calibration | reprojection error recorded; profile values replaced by calibrated ones before any flight | `docs/calibration_ov9281.md` |

### 3.2 TensorRT matcher timing (HARDWARE)
- Time the matcher on a 640 x 400 query against a 400 x 400 map window (the VPS window sizing, `services/vps/matcher.py`, gives
  the window size for each altitude). Report median and p99 per call, and the GPU memory peak. TARGET: p99 under the VPS period
  of one second, with the fast path (IMU and VIO) unaffected.
- Repeat at the highest and lowest altitude of the band. Record the matcher backend (SIFT, XFeat, or ALIKED) and its version.

### 3.3 Thermal and load (HARDWARE)
- Run the full pipeline for 30 minutes in the enclosure at the expected ambient temperature. Log the SoC temperature, CPU and GPU
  load, and `fast_p99_ms`. TARGET: no thermal throttling event; the shed order in `shed_plan` is only exercised if a limit is
  crossed (the limits are DECLARED targets: 80 C, 90 % CPU, 150 ms p99).
- Record the power mode (the configuration says which mode is required; the BIT reports whatever the board reports).

### 3.4 TELEM2 link and signing (HARDWARE)
- Connect the companion to the FC on TELEM2 only. The FC must have a MAVLink 2 signing key provisioned and the companion must use
  the same key (`VNAV_KEY_FILE`). The key is never in the repository.
- Checks, each as a recorded test with the result:
  1. An unsigned command on the companion link is rejected (no COMMAND_ACK).
  2. A signed command on the companion link is accepted.
  3. A wrong key on the companion link is a no-go with `KEY_MISMATCH` in the BIT (the BIT probes on its own channel).
  4. SETUP_SIGNING is accepted only from the provisioning step, when the vehicle is disarmed.
  5. Channel 0 (USB) is not the flight link: the BIT reports `CHANNEL_ZERO` if it is used.
- The FC must also reject a second client on the flight link: the BIT reports `UNEXPECTED_CLIENT`.

### 3.5 BIT on hardware (HARDWARE)
- Run the full pre-flight BIT. Expected: GO with the declared platform values labelled DECLARED. Then inject each named fault on
  the bench and confirm the named no-go: camera stalled (`STALE_INPUT`), camera frozen (`CAMERA_FROZEN`), no IMU (`NO_INPUT`),
  map not covering the route (`COVERAGE`), wrong parameter (`PARAM_WRONG`), no FC link (`LINK_LOST`), unhealthy service
  (`SERVICE_DOWN`), wrong GPS driver (`GPS_DRIVER_WRONG`), wrong signing key (`KEY_MISMATCH`), channel 0 (`CHANNEL_ZERO`),
  second client (`UNEXPECTED_CLIENT`), map offset at take-off (`MAP_OFFSET`).
- A missing measurement must read NO_INPUT, never a pass (this is already tested in SITL).

### 3.6 CAMERA_FROZEN on the real sensor (HARDWARE, SR-41)
- The rule: a bit-identical repeat of the previous frame is CAMERA_FROZEN at once. Near-identical frames (mean grey difference
  at or below 1.0) are CAMERA_FROZEN after 5 frames only while the FC reports horizontal motion above 1 m/s.
- Test 1, false alarms: a still camera on a static, textured target for 30 minutes, vehicle on the bench. TARGET: zero
  CAMERA_FROZEN flags. If the real sensor is noise-free in some mode, the frozen rule would fire: record that and stop.
- Test 2, detection: cover the lens or stop the sensor output (a repeated frame source) while the camera is still. TARGET: flagged
  within 2 s of the onset. Repeat with the vehicle moving (hand-carry at 5 m/s over a textured target). TARGET: within 1 s.
- The simulator's sensor noise (read 1.5 grey levels, shot 0.3 per sqrt(grey)) is a SIMULATION model. The real noise floor must
  be measured and the thresholds set from it. Record the measured values here.

### 3.7 Thirty-minute soak (HARDWARE)
- Full pipeline, camera, VIO, VPS, fusion, GPS output to a bench FC (no motors), 30 minutes. TARGET: no service restart, no
  unexplained no-go, recording complete (`COMPLETE` marker), disk use within budget.
- Record every CAMERA_FROZEN, SEQ_GAP, RATE_LOW and FEATURES_LOW reason with its count.

### 3.8 Tethered and flight tests (later, operator decision)
- Only after 3.1 to 3.7 pass. Start with a tethered hover at the lowest band altitude, then one nominal route. Use the truth-free
  flight checks only (the Jetson has no truth); the truth criteria of SR-42 are simulation-only.

## 4. Results to record here
| Test | Date | Operator | Result | Evidence file |
|---|---|---|---|---|
| 3.1 camera | | | | |
| 3.2 TensorRT timing | | | | |
| 3.3 thermal and load | | | | |
| 3.4 TELEM2 and signing | | | | |
| 3.5 BIT on hardware | | | | |
| 3.6 CAMERA_FROZEN on the real sensor | | | | |
| 3.7 soak | | | | |

## 5. What is still open before the Jetson run
- Calibrated camera profiles (OV9281 and AR0234). The current profiles are calculated.
- The real noise floor and the frozen thresholds (SR-41).
- The VPS on the Jetson: the matcher backend choice and its timing (3.2).
- The continuous GNSS comparison (SR-38) has no GNSS source in SITL; on hardware it needs a GNSS receiver.

## 6. Simulator status handed to the Jetson run (Session 1, 29 Nov 2026)

Proven in the Gazebo simulator (simulation only, not a flight result): the SITL lockstep handshake; the downward camera into the frame ring and the flight bus; IMU at 300 Hz over MAVLink on the companion link (400 Hz is refused by the autopilot's scheduler cap, so 300 Hz is the measured ceiling on this link); nominal split flights on the repository world and on the high-resolution world with the truth criteria (about 1.9 m max error, 0.07 m route deviation, zero protection-level violations); landing and disarm; lanes S1, S2 and S3 with their own ports.

Not proven, and the Jetson run must test it: the VPS on any simulator world. The rendered camera frame is clipped (the ground fills about 48% of the width and 43% of the height), so every VPS fix is NO_MATCH in the simulator. This is a simulator render problem (docs/gazebo_feasibility.md section 16), so real-camera matching is untested here. The map package on the high-resolution world is at 0.3 m per pixel; the texture is 0.6 m per pixel and the package should be rebuilt. A7 at 80 m has not been run on the high-resolution world.

What the Jetson run should measure first: the real camera's frame fill and features against the map at 80 m and 160 m; the real IMU rate over the Cube's TELEM link (is 300 Hz achievable on hardware); the Jetson's real-time factor for the VPS and VIO (the simulator's 0.66 is a simulator number); and the VPS band against the real camera's pixel size.

## OV9281 camera-only soak profiles (30 Nov 2026)
Use `scripts/ov9281_soak.py --profile QUICK|DEVELOPMENT|QUALIFICATION` with `OV9281_hw_lens_pending`. Durations are fixed at 120, 300 and 1800 seconds respectively. The default is DEVELOPMENT for routine software checks; it is never a substitute for QUALIFICATION. Evidence goes to a new timestamped directory under `logs/ov9281_soaks/` (`meta.json`, `frames.jsonl`, `summary.json`). The script records V4L2 sequence, sensor PTS and monotonic receive time, computes measured rate and gaps, refuses overwrites, and summarizes camera release. No image-quality or thermal claim is made by this timestamp-only tool. Acceptance uses the measured fps floor (80% of 79.9 fps), zero sequence gaps, zero PTS intervals >25 ms, >=99% target duration, and successful shutdown; qualification PASS is emitted only by the 1800 s profile.

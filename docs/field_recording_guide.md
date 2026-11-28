# Field recording guide (VNAV v2)

Status: the recording mode is implemented as a library (`services/field_recorder/core.py`) and tested in SITL with synthetic streams
(`tests/test_v2_field_recorder.py`). It is NOT yet a running service on the Jetson, and nothing here has been flown. The values
marked TARGET are to be measured on the Jetson camera and IMU before use.

## 1. What is recorded, on one clock
| Stream | Content | Rate / format | Clock |
|---|---|---|---|
| Camera frames | raw, lossless, one `.npy` per frame in `frames/` | the sensor's rate; no compression | companion monotonic ns; the sensor timestamp and frame number in `frames.jsonl` |
| Frame index | frame number (the sensor's counter), sensor timestamp, exposure, shape, dtype | one line per frame | as above |
| IMU | accelerometer and gyro samples | at least 200 Hz (TARGET) | companion monotonic ns |
| GPS | the GPS fix as the companion receives it | the receiver's rate | companion monotonic ns |
| Rangefinder | range, as the sensor reports it | the sensor's rate | companion monotonic ns |
| Time sync | the flight controller's time against the companion clock | every few seconds | `timesync.jsonl`, `fc_minus_companion_ms` |

The flight controller's dataflash keeps its own time base. The time-sync stream is what lets a dataflash event be placed on the
companion clock; the spread of the offset over a flight is the check (TARGET: 5 ms).

## 2. Pre-flight checklist (operator)
1. Camera: lens clean, focus set, no auto-exposure change during the mission (record the exposure in the index; a changed exposure is a
   calibration event).
2. IMU: mounted rigidly; the companion and the FC clocks synchronised; the time-sync stream running before the motors are armed.
3. GPS and rangefinder connected and reporting; the rangefinder in its range.
4. Storage: free space for the planned flight (see section 4). Stop the flight if the recorder reports a gap.
5. Start the recorder before the first motor spin and stop it after the disarm.

## 3. Calibration before the flight (procedure, to be written with the camera data)
- Camera intrinsics: a planar target at several distances and angles; the focal length, principal point and distortion. The renderer
  has no distortion model, so the distortion term is estimated on real frames only (open item).
- Camera-IMU extrinsics: a rotation-and-translation calibration of the camera against the IMU, using the same target and the IMU
  rotation during the moves. The result goes into the camera profile (`deploy/config/camera_profile/`).
- Record each calibration as a recording of its own, with the quality report.

## 4. Flight profile and storage
- Flight profile for data: a level climb through the VPS band (146 m to 400 m AGL and back) for the boresight calibration, then the
  route at the planned height. Hold each height for at least 30 s.
- Storage: a raw 400 x 640 frame is 256 kB; at 10 frames per second a 10-minute flight is about 1.5 GB of frames, plus the streams.
  Plan at least 4 GB per flight, and keep the recording until the quality report passes.
- The 120 m green-zone note: keep the vehicle inside the green zone (the area the operator has cleared) at all times; a recording does
  not change the flight rules. Below 120 m above the ground the operator keeps the vehicle in sight.

## 5. After the landing (the quality report)
Run `services.field_recorder.core.quality_check(<recording dir>)`. It reports the frame count, the largest frame-number gap, the
number of gaps over the limit, whether the sensor time is monotonic, the IMU rate, the GPS and rangefinder counts, and the time-sync
spread. `pass` is true only when every check passes. A recording that does not pass is not used for calibration or for a
performance claim; the report is kept with it.

## 6. What this guide does not cover
- The Jetson camera and IMU rates, exposure behaviour and clock offsets: measured on the Jetson, not in SITL.
- Image VIO on real data (open).

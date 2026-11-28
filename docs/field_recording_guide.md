# Field recording guide (notes for the VIO replay)

Session 2 (algo-a) notes for the field recording. The replay layout is in `docs/vio_replay_guide.md` section 1. Session 1's
recorder should write that layout.

## Flight content
- Speed changes and turns are needed for the VIO (the visual-inertial estimate and its initialisation). The synthetic
  straight-leg recording gave a path ratio of 0.40 (`docs/vio_replay_guide.md`, section 4); the excitation test is not yet
  conclusive (section 6 of that guide).
- Altitude change is NOT required for the range-aided scale: with a downward rangefinder the scale is observed from the
  distance to the ground plane on every frame, including level flight over approximately flat ground. Altitude change is
  extra excitation and is welcome, not a requirement.
- Start with a stationary period (several seconds) before take-off; the static initialiser needs it.
- Fly over approximately flat ground where possible. Slopes, cliffs, vegetation and water make the ground-plane fit fail;
  the filter then stops (it does not guess). Note the terrain in the flight log.

## Downward rangefinder (strongly recommended)
- A downward rangefinder gives the metric scale directly, through the VIO's distance to the ground plane (from its tracked
  ground features). This is the range-aided VIO the architecture is built for. Without it the scale comes only from the
  IMU, which needs excitation and is weak in straight, steady flight.
- The rangefinder measures the ground under the vehicle, so the DEM is not needed to convert it to height above ground.
  A DEM is useful to check the ground is close to a plane where it exists.
- Record the rangefinder with the same ns clock as the IMU and camera, and add it to the recording layout (a separate
  `range0/data.csv` with the timestamp and distance, to be agreed with the replay before use).

## Recorder checklist
- Same layout as the replay guide, one clock (ns).
- IMU at >= 200 Hz; camera frames 8-bit gray; calibration YAMLs matching the camera resolution.
- GPS truth in ENU metres in `gt.csv` (not the estimate).
- Rangefinder if fitted (see above).

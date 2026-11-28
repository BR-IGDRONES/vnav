# Field recording guide (notes for the VIO replay)

Session 2 (algo-a) notes for the field recording. The replay layout is in `docs/vio_replay_guide.md` section 1. Session 1's
recorder should write that layout.

## Flight content (needed for scale and for initialisation)
- The flight must include speed changes and turns (not only straight, constant-speed legs). Without acceleration and
  rotation the monocular visual-inertial scale is weakly observable: the synthetic straight-leg recording gave a path ratio
  of 0.40 (`docs/vio_replay_guide.md`, section 4). That result is consistent with this, but the excitation test is not
  yet conclusive (section 6 of the guide).
- Start with a stationary period (several seconds) before take-off; the static initialiser needs it.

## Downward rangefinder (strongly recommended)
- A downward rangefinder gives the metric scale directly: it measures the height above ground at each frame. This is the
  range-aided VIO the architecture is built for. Without it, the scale comes only from the IMU, which needs excitation
  and is not observable in straight, steady flight.
- Record the rangefinder with the same ns clock as the IMU and camera, and add it to the recording layout (a separate
  `range0/data.csv` with the timestamp and distance, to be agreed with the replay before use).

## Recorder checklist
- Same layout as the replay guide, one clock (ns).
- IMU at >= 200 Hz; camera frames 8-bit gray; calibration YAMLs matching the camera resolution.
- GPS truth in ENU metres in `gt.csv` (not the estimate).
- Rangefinder if fitted (see above).

# Range-aided VIO: design for the product (Session 2, algo-a)

Status: design plus unit tests on synthetic data. NOT flown, NOT run on a simulator recording (the simulator gate in
`docs/task_queue.md` is not met as of origin/v2 a8cf668: the queue has no statement that the high-fidelity simulator is ready).

## 1. Why
A monocular VIO estimates position and height only up to an unknown scale. The metric scale must come from somewhere:
the IMU (needs excitation: our straight-leg synthetic gave a path ratio of 0.40, `docs/vio_replay_guide.md` section 4)
or a range sensor. A downward rangefinder gives the scale directly.

## 2. Structure (loosely coupled)
The VIO (OpenVINS or the in-house image VIO) runs unchanged and outputs a pose in its own units. The range-aided filter
(`services/vio/range_aided.py`) reads the VIO's vertical coordinate and the rangefinder, and outputs the metric scale,
the scaled horizontal displacement and their uncertainty. It does not change the VIO's internal estimate.

## 3. State and measurement
- State x = [s, h0]: s is the metric scale (metres per VIO unit), h0 the ground offset (flat ground assumed).
- Measurement: r_vert = r * cos(roll) cos(pitch) (the rangefinder points along the body z axis); model r_vert = s * zv + h0,
  zv the VIO vertical coordinate. Linear in x, so the filter is an exact Kalman update (Joseph form for the covariance).
- Noise: sigma_r = 0.05 m (placeholder; set from the rangefinder datasheet and a static test on the bench).
- Validity before the update: range limits (0.3 m to 40 m for the assumed sensor), tilt limit (10 deg). Then an innovation
  gate (4 sigma, normalised). Each rejection is counted by reason.

## 4. Integrity outputs
- scale_state(): s, sigma_s, h0, sigma_h0.
- converged(): sigma_s / s below 5 %. Until then the displacement is UNSCALED and must not be used as a metric displacement.
- scale_displacement(d): metric displacement and its 1-sigma error (|d| x sigma_s / s). The horizontal position error from
  the scale alone is therefore known; it adds to the protection level (the integrity budget, not yet wired).

## 5. Observability (the important limit)
The scale is observable only when the VIO's vertical coordinate changes, i.e. the vehicle changes altitude. A level flight
leaves the scale unconverged whatever the rangefinder quality (tested: `test_a_level_flight_does_not_observe_the_scale`).
So the flight must include altitude changes as well as speed changes and turns (see `docs/field_recording_guide.md`).

## 6. Unit tests (synthetic, `tests/test_algo_a_range_aided.py`, 6 tests)
- converges to the true scale (2 %) and ground offset with vertical motion;
- a level flight stays UNSCALED;
- a wrong initial scale (1.0 for a true 2.0) converges;
- gross range outliers (15 m) are gated and do not move the scale;
- tilt and range limits reject before the filter;
- the scaled displacement carries its error.
Test note: the test altitudes are chosen so that ranges stay inside the rangefinder limits (a first version of the test put
the ranges above 40 m and every update was rejected, which the test caught).

## 7. What is not done
- No flight, no simulator recording, no comparison with OpenVINS on excited motion (waits for the simulator gate).
- Ground height varying across the field is not modelled (flat ground assumed). A terrain-slope term or a ground-return check
  is needed before a field flight over varying ground.
- The rangefinder interface (timestamp, distance, quality) is not yet in the recording layout; see `docs/field_recording_guide.md`.
- The integrity budget (adding the scale error to the protection level) is not wired into the fusion.

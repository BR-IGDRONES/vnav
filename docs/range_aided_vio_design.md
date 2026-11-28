# Range-aided VIO: design for the product (Session 2, algo-a)

Status: design plus unit tests on synthetic data (9 tests). NOT flown, NOT run on a simulator recording. The simulator
gate is not met: `docs/task_queue.md` on origin/v2 (06b764f) has no "SIMULATOR READY" marker yet.

## 1. Why
A monocular VIO estimates position and height only up to an unknown scale. The metric scale must come from somewhere:
the IMU (needs excitation: our straight-leg synthetic gave a path ratio of 0.40, `docs/vio_replay_guide.md` section 4)
or a range sensor. A downward rangefinder gives the scale directly.

## 2. Structure (loosely coupled)
The VIO (OpenVINS or the in-house image VIO) runs unchanged and outputs a pose in its own units. The range-aided filter
(`services/vio/range_aided.py`) reads the VIO's vertical coordinate and the rangefinder, and outputs the metric scale,
the scaled horizontal displacement and their uncertainty. It does not change the VIO's internal estimate.

## 3. State and measurement (revised: distance to the ground plane, not the vertical coordinate)
- The VIO is unscaled: its feature depths and distances are in VIO units. Its distance to the ground plane is
  hg (VIO units), obtained from the depths of its tracked ground features: a plane fit in the camera frame
  (`fit_ground_plane`, with outlier removal). The camera-centre-to-plane distance does not depend on the camera tilt
  (tested). A fit is accepted only if it has enough inliers and is close to a plane (`ground_plane_quality`).
- State: the metric scale s (metres per VIO unit). One scalar Kalman filter.
- Measurement: r_vert = r cos(roll) cos(pitch) (tilt-compensated rangefinder along the body z axis), model
  r_vert = s * hg + noise. Noise sigma_r = 0.05 m (placeholder; set from the rangefinder datasheet and a static bench test).
- Validity before the update: ground fit accepted, range limits (0.3 m to 40 m for the assumed sensor), tilt limit
  (10 deg). Then an innovation gate (4 sigma). Each rejection is counted by reason.
- Why this is observable in level flight: hg is the distance to the ground, which is non-zero and is observed through the
  features on every frame. The earlier two-state design compared the rangefinder with the VIO's vertical coordinate,
  which is constant in level flight, and so it could not see the scale. That design is replaced.
- DEM: not needed to turn the rangefinder into height above ground (the rangefinder measures the ground under the vehicle).
  A DEM is used to check that the ground is close to a plane (slope and roughness over the footprint) and to decide
  whether the plane model is acceptable, where the DEM exists. Without a DEM the planarity test is the only check.

## 4. Integrity outputs
- scale_state(): s and sigma_s.
- converged(): sigma_s / s below 5 %. Until then the displacement is UNSCALED and must not be used as a metric displacement.
- scale_displacement(d): metric displacement and its 1-sigma error (|d| x sigma_s / s). The scale error is therefore
  known; it adds to the protection level (the integrity budget, not yet wired).

## 5. Observability and excitation
- Level flight over approximately flat ground: the scale is observable (tested: `test_level_flight_converges_without_altitude_change`).
- Altitude change is extra excitation, not a requirement (tested: it also converges).
- Limits: the observability depends on the ground-plane fit. Over a slope, a cliff, vegetation or water the fit fails the
  planarity test and the filter stops (REJECT_GROUND), which is the intended behaviour.

## 6. Unit tests (synthetic, `tests/test_algo_a_range_aided.py`, 6 tests)
- plane distance recovered, tilt invariant, outlier-robust; non-planar ground rejected;
- a LEVEL FLIGHT converges to the true scale (2 %), from a wrong start too;
- altitude change as extra excitation still converges;
- gross range outliers (15 m) are gated;
- tilt, range and ground-validity limits reject before the filter;
- the scaled displacement is UNSCALED until converged, then carries its error.
Test note: the test altitudes are chosen so that ranges stay inside the rangefinder limits (a first version of the test put
the ranges above 40 m and every update was rejected, which the test caught).

## 7. What is not done
- No flight, no simulator recording, no comparison with OpenVINS on excited motion (waits for the simulator gate).
- Slopes and the DEM check are not implemented; the planarity test is the only ground check.
- The rangefinder interface (timestamp, distance, quality) is not yet in the recording layout; see `docs/field_recording_guide.md`.
- The integrity budget (adding the scale error to the protection level) is not wired into the fusion.

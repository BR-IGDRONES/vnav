# Offline VIO replay: how to run it on a field recording, and what a good result looks like

Session 2 (algo-a). Tool: `sim/v2/algo_a/vio_replay.py`. Metrics: `sim/v2/algo_a/vio_replay_metrics.py` (tested in
`tests/test_algo_a_vio_replay_metrics.py`). OpenVINS is GPLv3: internal development only, not a flight component.

## 1. Recording layout (what the replay reads)

The field recorder (Session 1) should write exactly this layout. The replay will not read anything else.

```
<recording>/
  cam0/data.csv            header '#timestamp [ns],filename'; one row per frame; timestamps in ns
  cam0/data/<ns>.png       8-bit grayscale frames, same size for all frames
  imu0/data.csv            header '#timestamp [ns],w_RS_S_x [rad s^-1],...,a_RS_S_z [m s^-2]'; >= 200 Hz
  gt.csv                   header '#timestamp [ns],e_m,n_m,u_m'; GPS truth in a local ENU frame (metres), any rate
  calib/estimator_config.yaml, calib/kalibr_imucam_chain.yaml, calib/kalibr_imu_chain.yaml
  synthetic_meta.json      only for synthetic recordings (the report then says SYNTHETIC)
```

Rules the recorder must follow:
- IMU timestamps and camera timestamps share one clock (ns). A camera frame must come after the IMU samples that precede it.
- The IMU columns are the raw gyro (rad/s) and accelerometer (m/s^2, specific force including gravity), in the IMU body frame.
- The `kalibr_imucam_chain.yaml` must match the camera: resolution, intrinsics (fx, fy, cx, cy), distortion model and
  `T_imu_cam`. A mismatch gives a garbage trajectory, not an error.
- `gt.csv` is the reference for the metrics. Use the GPS position in ENU (or a surveyed local frame), not the estimate.

## 2. How to run it

```
# one-time: the diagnostic bridge (reports the feature count; the production build reports -1)
cd sim/v2/algo_a/ov_bridge
g++ -std=c++17 -O2 -DOV_FEATCOUNT -o ov_bridge_diag bridge.cpp <OpenVINS and OpenCV flags as in deploy/vps/setup.md>

# the replay (output to <recording>/replay/ by default)
/srv/victim/venvs/vnav2/bin/python sim/v2/algo_a/vio_replay.py <recording> \
    --calib <recording>/calib/estimator_config.yaml
```

Outputs: `replay/trajectory.csv` (time, OpenVINS position, initialised flag, feature count), `replay/report.json`,
`replay/bridge_stderr.log` (OpenVINS messages; check here first if the report says NOT INITIALISED).

Use the calibration that matches the field camera. For the 1280 x 800 field camera, copy the chain YAMLs from the
recorder's calibration and keep `init_max_features: 150` (the tracker budget). A 640 x 400 synthetic recording uses the
same config.

## 3. What the report says, and what a good result looks like

| Field | Meaning | Proposed pass criterion (to be confirmed on real data) |
|---|---|---|
| `initialised`, `init_time_s` | OpenVINS state initialised, seconds after the first frame | initialised within 10 s of a stationary start |
| `features` median / min | tracked features per frame (budget 150) | median >= 50; min > 0 on most frames |
| `drift.path_ratio_est_over_truth` | estimated path length over truth path length | 0.9 to 1.1 (scale check) |
| `drift.rms_err_m` | RMS error after a rotation + translation fit to truth | < 2 m over a 100 m path |
| `drift.drift_pct_of_path` | final error over the path length | < 5 % |
| `drift.heading_drift_deg` | yaw fitted on the first half vs the second half | < 5 deg |
| `alignment.yaw_deg` | the fitted rotation (OpenVINS's global yaw is arbitrary) | informative only |

Notes:
- The alignment fits a rotation and translation, not a scale. A scale error therefore shows up in `path_ratio`, not in
  the rotation. Read `path_ratio` first.
- The alignment is fitted over the whole run, so a stationary start contributes nothing to it. A long stationary stretch
  makes the heading drift less meaningful: check that the recording moves.
- A replay that reports NOT INITIALISED has no trajectory metrics. That is a finding, not a tool error: check the bridge log
  and the stationary start first.

## 4. Synthetic recording (generated from the simulator, labelled SYNTHETIC)

```
/srv/victim/venvs/vnav2/bin/python sim/v2/algo_a/make_synthetic_euroc.py <sim_flight_run_dir> <out_dir> <still_s>
```

It takes the truth track and renders the nadir frames (640 x 400, 20 Hz) from a simulator flight, with the IMU derived
from the truth acceleration (level body, ENU axes, zero gyro, no noise). Conventions are written in
`synthetic_meta.json`. Its use is to test the tool, not to claim VIO performance.

Run on the 30 s segment of `a7_fix_s7` with a 5 s stationary lead-in (`/srv/victim/algo_a_runs/synth_euroc`):

| Result | Value |
|---|---|
| initialised | yes, 5.6 s after the first frame (the stationary lead-in ends at 5 s) |
| features | median 226, min 0, max 268 |
| rms error | 5.0 m after a whole-run fit |
| path ratio (estimate / truth) | 0.40 |
| heading drift (first half vs second half) | -97 deg |

Reading: the estimate tracks for about 3 s (error under 0.2 m), then the error grows and the estimate under-travels
(40 % of the path). This does NOT meet the pass criteria above. Likely causes, not yet tested: the IMU scale or axis
convention of the synthetic recording against the chain's `T_imu_cam`, and frames without features (min 0). Diagnosis
is the next step; it is not a result about the field VIO.

## 5. Before trusting a field result

1. Run it on the synthetic recording first and confirm the tool still reports the same figures (regression check).
2. Check `replay/bridge_stderr.log` for OpenVINS warnings.
3. Check the calibration YAML resolution and intrinsics against the camera.
4. Report the figures with the recording kind (FIELD or SYNTHETIC), the bridge build, and the config commit.

## 6. Excitation follow-up (SYNTHETIC, not conclusive): the scale question is still open

Question: is the 0.40 path ratio (section 4) caused by unobservable scale from low IMU excitation?

What was done:
- `make_synthetic_euroc.py fig8 <out> <still_s> <agl_m> <duration_s>`: a figure-eight (30 m amplitude, 40 s period,
  peak speed 4.7 m/s, peak acceleration 0.74 m/s^2), altitude varying +-10 m around `agl_m`, a smooth start, and the body
  yawing with the velocity (so the gyro carries the turn rate and the frames are rendered with the same yaw).
- `synth_fig8_100` (agl 100 m) and `synth_fig8_30` (agl 30 m), 60 s each, 5 s stationary lead-in.
- Config: `ov_config/estimator_config_dyn.yaml` = the original config with `init_dyn_use: true` (the dynamic initialiser).

Result: NEITHER recording initialised, so no path ratio exists for the excited runs.
- 100 m: 1156 frames logged `[init]: disparity ... (1.50 thresh)` with disparities of 65 to 77 px; never initialised.
- 30 m: the same pattern.
- Earlier (no yaw, dynamic initialiser on): `[init-d]: gyroscope only 0.00 degree change (15.00 thresh)`. That is why yaw was added.
- Earlier (static initialiser, no excitation): `failed static init: no accel jerk detected, platform moving too much`.

So the excited test is blocked by initialisation, not by scale. The question about scale remains open. Next step (not done):
find out why the disparity between the initialisation frames is 65 to 77 px when the vehicle is nearly still during
the lead-in (check the first lead-in frames are identical, and whether the render at the start position matches), then
rerun. Until then, the 0.40 ratio is not explained, and the statement "scale is unobservable with low excitation" is
a hypothesis, not a result.

## 7. Altitude: not tested
The 30 m run shows the same initialisation failure, so the altitude effect on scale cannot be read from these runs.

## 8. Ground texture resolution (note, 29 Nov 2026)
Low-altitude VIO needs ground texture finer than the camera footprint's resolution: at 30 m AGL with the 640 x 400 camera
(f = 933 px) one pixel covers about 3.2 cm of ground, so a texture or terrain model coarser than that gives the tracker
nothing to follow, however good the IMU is. The current synthetic world is not fine enough for the 30 m case, and the
30 m result in section 6 must be read with that in mind. Recordings for low altitude move to the Session 3 high-resolution
world when `HIRES WORLD READY` appears in `docs/task_queue.md` (origin/v2). Until then, no low-altitude simulator claim.

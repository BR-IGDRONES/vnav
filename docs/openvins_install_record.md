# OpenVINS: install and build record (26 Nov 2026)

## 1. System packages: installed (approved, with the two MoP checks)
- Both MoP dry-run checks were run immediately before the install. Check 2 (removals, upgrades, nvidia-l4t, arducam, linux packages) printed **nothing**. Check 1 listed 24 new packages (the 8 requested plus their dependencies).
- Installed with `sudo apt-get install -y --no-install-recommends` of exactly the 8 approved names: libeigen3-dev, libceres-dev, libboost-dev, libboost-filesystem-dev, libboost-system-dev, libsuitesparse-dev, libgoogle-glog-dev, libgflags-dev.
- The first install attempt failed on the apt lock held by a background apt process (nothing changed); the second attempt succeeded.
- After the install: `apt-mark showhold` = 68 packages, including `arducam-nvidia-l4t-kernel` (unchanged). Kernel `6.8.12-1021-tegra` (unchanged). Camera still works: 786 frames, 0 missing (10 s headless test).
- Installed versions: libceres-dev 2.2.0+dfsg-4.1ubuntu2; libsuitesparse-dev 1:7.6.1; libboost-filesystem/system-dev 1.83.0.1ubuntu2; libgoogle-glog-dev 0.6.0; libgflags-dev 2.2.2.

## 2. OpenVINS source
- Cloned v2.7 (commit 93adc24) to `~/OpenVINS` (outside the repository). Licence GPLv3; internal use only.
- Build without ROS: `-DENABLE_ROS=OFF` (the ROS path is optional in the CMake files; no ROS was found, and none was needed).
- ArUco tags: `-DENABLE_ARUCO_TAGS=OFF` (upstream option, "disable if no contrib modules"). Needed because the ArUco tracker uses the OpenCV API removed in 4.7+, and the installed OpenCV 4.8 headers do not provide `opencv2/aruco.hpp`.

## 3. Build: WORKS with upstream master (27 Nov 2026)
- The 27 Nov finding: upstream `master` (commit 6948812, after v2.7) selects the Ceres 2.2 API (`ceres::Manifold`) through `CERES_VERSION_MAJOR == 2 && MINOR >= 2`; the old `LocalParameterization` path remains for older Ceres. No other Ceres-dependent file uses the old API. So the newer commit supports Ceres 2.2 and no Ceres 2.1 build was needed (the user-space Ceres 2.1 fallback was not used).
- Build: `cmake .. -DCMAKE_BUILD_TYPE=Release -DENABLE_ROS=OFF -DENABLE_ARUCO_TAGS=OFF`, `make -j2 run_simulation`. Result: `run_simulation` built (25 MB). Build log: ~/OpenVINS-build3.log; memory log ~/OpenVINS-mem3.log (free memory 2.9 to 4.7 GB during the build).
- Pinned: `~/OpenVINS` detached at 6948812 (upstream master). The v2.7 build (~/OpenVINS/ov_msckf/build) failed on the Ceres API and is kept for the record.

## 3a. Built-in simulator run (config/rpng_sim/estimator_config.yaml)
- Needs the data path `src/open_vins/ov_data/...` relative to the working directory: run from `~/OpenVINS-ws` (where `src/open_vins` links to the clone).
- Result: exit 0; wall 100.6 s; CPU 98 % of one core (user 98.0 s); peak RSS 37 MB; 2917 printed state updates (about 34 ms per update, including the simulator's own work). The simulator printed no accuracy metric itself.
- Accuracy (weak check): the last printed IMU position (0.338, -0.325, 1.992) against the end of the ground-truth trajectory file (0.381, -0.421, 1.961): 0.11 m at one time point. This is an end-point check, not an RMSE. A proper error needs `ov_eval` on the full trajectory (not run).
- Not integrated into the pipeline (as instructed).

## 3b. ov_eval accuracy on the built-in simulator run (27 Nov 2026)
- Label: **OpenVINS built-in simulator, feature points (not images), IMU simulated.** The simulator feeds feature points; no image tracking is included in these numbers.
- Build: `~/OpenVINS/ov_eval/build`, `cmake .. -DENABLE_ROS=OFF -DCMAKE_CXX_FLAGS="-isystem /usr/include/opencv4" -DCMAKE_CXX_STANDARD_LIBRARIES="$(pkg-config --libs opencv4)"`, `make error_singlerun`. The OpenCV link libraries must come at the end of the link line; the earlier linker-flag attempt was dropped by the linker.
- Input: estimate and ground truth from the scratch logger (`~/vnav-scratch/ovsim/sim_record.cpp`, output `est_truth.txt`, 2921 camera-update rows). Files in ov_eval format (TUM order: `t tx ty tz qx qy qz qw`), `est_tum.txt` and `gt_tum.txt`.
- Command: `./error_singlerun none gt_tum.txt est_tum.txt` (and `posyaw`).
- Result, absolute trajectory error (ov_eval units: metres, degrees):

| Alignment | Position RMSE | Position max | Orientation RMSE | Orientation max |
|---|---|---|---|---|
| none | 0.045 m | 0.107 m | 0.182° | 1.045° |
| posyaw | 0.029 m | 0.076 m | 0.145° | 1.086° |

- Caveats: the filter is initialised from ground truth, so this is an estimate after a truth start, not a cold start. Only the simulator's own data (corridor sequence); not a real flight. No relative pose error is quoted here.
- Correction: an earlier note in this session said the ov_eval loader expects quaternion first. The loader (`src/utils/Loader.cpp`) reads `t tx ty tz qx qy qz qw`. The first attempt used the wrong order and gave orientation errors of 10⁶ degrees; that run is discarded.

## 3c. Image-based timing test (27 Nov 2026)
- Label: **OpenVINS, synthetic images, simulated IMU.** Not a real camera or IMU. Camera model is the calculated 2.8 mm profile (f = 933.3 px, 1280×800), not calibrated.
- Harness and configs: `scripts/openvins_timing/` (committed c75ce5c). Times only `VioManager::feed_measurement_camera` (tracking + estimator update) per frame. Image generation and IMU feed are outside the frame timer.
- Input: a fixed random texture moved by a sinusoidal camera path (about ±0.3 m, ±0.2 m, ±0.05 m; scene depth 4 m assumed) with an in-plane rotation of ±23° about the optical axis (period 8 s). The IMU is simulated at 200 Hz from the same path (accel plus gravity, gyro about z) with the sim IMU's noise densities. Synthetic texture, simplified motion.
- Rotation sign: the initialiser needs ≥15° of rotation. Sign −1 initialised at frame 109 (5.5 s); sign +1 initialised at frame 183 (9.2 s). Which sign matches the true geometry was **not verified**; it was chosen because it initialised. This is a limit of the test.
- Run: 90 s of simulated time at 20 Hz (1800 frames, 18,010 IMU messages), single OpenCV thread, release build, one process. Run as fast as possible (not real time).

| Phase | Frames | Median | p99 | Max |
|---|---|---|---|---|
| Steady state (after initialisation) | 1692 | 23.6 ms | 27.0 ms | 45.9 ms |
| Before initialisation (includes the one-time initialiser) | 108 | 14.4 ms | 61.2 ms | 68.1 ms |
| IMU message feed | 18,010 | 0.4 µs | 6.8 µs | 247 µs |

- Budget: 50 ms per frame at 20 Hz. Steady state: 0 frames over 50 ms. Whole run: 2 frames over 50 ms, both in the pre-initialisation phase.
- Load: mean steady frame time 23.3 ms × 20 Hz ≈ 0.47 of one core at real-time rate (estimated from the per-frame times; the run itself used 99 % of one core because it ran as fast as possible).
- Memory: peak RSS 51 MB.
- Warnings: "Propagator::select_imu_readings(): Zero DT between IMU reading 0 and 1" appears repeatedly (duplicate IMU timestamps at window edges in the synthetic feed). Not counted in the timing. Real IMU timestamps must be checked for this.
- What this does not show: accuracy of the synthetic run; real-image tracking cost (texture density, lighting, motion blur); camera-IMU extrinsics or time offset from real calibration; behaviour with the OV9281 profile after calibration.

## 3d. What OpenVINS needs from real hardware (not yet measured)
Labels: VERIFIED from the OpenVINS config files and code; OPEN = needs a measurement or a decision.

| Item | What OpenVINS uses | Status |
|---|---|---|
| IMU rate and timing | Each IMU message needs a timestamp on the same clock as the camera frames. The sim config uses 200–400 Hz | OPEN. Rate and clock source depend on the IMU chosen |
| IMU noise | Noise densities and random walks per axis (`kalibr_imu_chain.yaml` fields `gyroscope_noise_density`, `accelerometer_noise_density`, random walks) | OPEN. Needs an Allan-variance or Kalibr measurement on the actual IMU |
| IMU model | `model` field (`kalibr`, `rpng` or `calibrated`) and the Tw/Ta/Tg/R_IMUtoGYRO/R_IMUtoACC matrices | OPEN. Default identity; the real IMU needs its own intrinsics calibration |
| Camera-IMU extrinsics | `T_imu_cam` per camera (rotation and position of the camera in the IMU frame). Optimised online if `calib_cam_extrinsics: true` | OPEN. Needs a Kalibr-style calibration with the flight camera |
| Camera-IMU time offset | `timeshift_cam_imu` (initial value) and online estimation if `calib_cam_timeoffset: true` | OPEN. The camera timestamp is end of frame (KB §5.5); the convention must be matched in the input |
| Camera intrinsics | `intrinsics` and `distortion_coeffs`, model `pinhole` with `radtan` or `equi` | OPEN. The OV9281 profile is uncalibrated; lens focal length pending |
| Shutter model | The config has no rolling-shutter model | VERIFIED for the OV9281 (global shutter, KB §11). A rolling-shutter camera (IMX477) would need a different model or a global-shutter camera |
| Single camera | `max_cameras: 1`, `use_stereo: false` (used in the timing test) | VERIFIED as configurable |
| IMU source options | (a) Cube Orange+ IMU over MAVLink (SR2 raw sensors, forum figures ~40 Hz, unverified; too low for typical VIO); (b) dedicated IMU read on the Jetson (rate and timing to be verified before purchase) | OPEN. Decision in Phase 5 with a bench test (props off, receive-only) |
| Initialisation | Needs excitation: ≥15° rotation in the dynamic initialiser window (`init_dyn_min_deg`); static initialiser needs a still start | VERIFIED in the timing test. Real flights need an initialisation plan (hover then move) |

## 4. Not done
- Real-image timing and accuracy: needs the OV9281 camera, a calibrated profile and a real IMU (Phase 5).
- Rotation sign check against true geometry in the timing test (not verified).
- Not integrated into the pipeline (as instructed).

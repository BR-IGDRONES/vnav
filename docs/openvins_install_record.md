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

## 4. Not done
- Full accuracy with ov_eval (RMSE over the trajectory). Only the end-point check above.
- Not integrated into the pipeline (as instructed).

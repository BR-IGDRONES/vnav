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

## 3. Build: BLOCKED (needs a decision)
- `make run_simulation` fails in `ov_init/src/ceres/*.h` (about 30 errors, for example `State_JPLQuatLocal.h:32`: "expected class-name before '{'"). The dynamic initializer (`ov_init/src/dynamic/DynamicInitializer.cpp`) uses Ceres' `LocalParameterization` interface, which Ceres 2.2 (the version Ubuntu 24.04 ships, installed above) no longer provides.
- `ov_init` is compiled into the same library as the VIO (`cmake/ROS1.cmake`), so it cannot be left out.
- Options, for your decision:
  1. **Build Ceres 2.1.x from source** into `/usr/local` (a new system install; approval needed, plus about 1 h of build on this board and more memory). Then rebuild OpenVINS against it.
  2. **Use the interim image VIO** in simulation (the fallback in the plan), and revisit OpenVINS later with a matching Ceres.
  3. Another OpenVINS release that matches Ceres 2.2 (not checked; would need a search and a dry-run again).

## 4. Not done
- No CPU, memory or accuracy measurements of OpenVINS (no binary).
- Not integrated into the pipeline (as instructed).

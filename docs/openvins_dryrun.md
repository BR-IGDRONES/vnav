# OpenVINS: dependency dry-run (for approval; NOTHING installed)

Date: 26 Nov 2026. Scope: the two MoP checks only (dependencies and compatibility), with `apt-get -s` (simulation) and `apt-cache policy`. No package was installed, removed or changed, and no build was attempted.

## Licence and use
- OpenVINS is GPLv3. Internal use only, as the operator stated. Not for distribution in a product without a licence review.

## Check 1: installed and candidate versions (apt-cache policy)
| package | installed | candidate (Ubuntu 24.04 noble) |
|---|---|---|
| libeigen3-dev | 3.4.0-4build0.1 | 3.4.0-4build0.1 (already installed) |
| libopencv-dev | 4.8.0 (our build, GStreamer YES) | 4.8.0 (already installed; do not replace) |
| libboost-dev | 1.83.0.1ubuntu2 | 1.83.0.1ubuntu2 (already installed) |
| libboost-filesystem-dev | not installed | 1.83.0.1ubuntu2 |
| libboost-system-dev | not installed | 1.83.0.1ubuntu2 |
| libceres-dev | not installed | 2.2.0+dfsg-4.1ubuntu2 |
| libsuitesparse-dev | not installed | 1:7.6.1+dfsg-1build1 |
| libgoogle-glog-dev | not installed | 0.6.0-2.1build1 |
| libgflags-dev | not installed | 2.2.2-2build1 |

## Check 2: simulated installation (apt-get -s install --no-install-recommends ...)
Command: `apt-get -s install --no-install-recommends libeigen3-dev libceres-dev libboost-dev libboost-filesystem-dev libboost-system-dev libsuitesparse-dev libgoogle-glog-dev libgflags-dev`

Result: **24 new packages** would be installed; **0 packages removed**; 0 upgraded. Full output: `logs/sweep/openvins_dryrun_apt_s.txt`.

New packages: libamd3, libboost-filesystem1.83-dev, libboost-filesystem-dev, libboost-system-dev, libbtf2, libcamd3, libccolamd3, libcholmod5, libgflags2.2, libgoogle-glog0v6t64, libspqr4, libceres4t64, libgflags-dev, libgoogle-glog-dev, libcxsparse4, libklu2, libldl3, libsuitesparse-mongoose3, libumfpack6, librbio4, libspex2, libparu0, libsuitesparse-dev, libceres-dev.

Configuration lock: **0 packages** in the list match nvidia, l4t, arducam, cuda, tensorrt or linux-; the kernel and the camera driver are not touched.

## Compatibility with JetPack 7.2.1 / Ubuntu 24.04 (noble)
- All candidates come from the noble archive (and noble-updates for one boost library), arm64: compatible with Ubuntu 24.04.5 on this board.
- OpenCV is already installed and is not replaced (the OpenVINS core needs OpenCV, which we have).
- **Not checked by this dry-run:** the OpenVINS source itself (not downloaded here), its exact CMake requirements and whether ceres is needed for the core or only for some tools. The ROS 2 build is out of scope (MoP: build without ROS).

## Open for approval
1. Approve the apt install of the 24 packages above, with the exact command: `sudo apt-get install --no-install-recommends libeigen3-dev libceres-dev libboost-dev libboost-filesystem-dev libboost-system-dev libsuitesparse-dev libgoogle-glog-dev libgflags-dev`.
2. Approve fetching the OpenVINS source (GPLv3, pinned commit) and a dry-run of its CMake configuration before any build.
3. Until both are approved, the image VIO in simulation uses our own interim tracker (`src/vnav_vio.py`), behind the same interface.

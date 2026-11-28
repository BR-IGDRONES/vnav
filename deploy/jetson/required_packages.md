# Jetson: packages v2 will need (NOTHING installed without approval)

Recorded 27 Nov 2026 (Phase 0). The Jetson is the TARGET. It pulls the code, tests it, and reports back. It installs nothing from this list until the operator approves each item. Every item has a dry-run command to run first.

Target: NVIDIA Jetson Orin Nano Super Developer Kit, 8 GB, P3767-0005 on P3768-0000, 25 W (nvpmodel ID 1). JetPack 7.2.1, L4T R39.2.1, Ubuntu 24.04.5, kernel 6.8.12-1021-tegra, aarch64, Python 3.12.

Labels: VERIFIED = read on the Jetson in the repo records (with the record named). OPEN = not yet checked, so the check is the first step.

## 1. Already installed (VERIFIED, from the repo records)

| Item | Version | Source of the fact |
|---|---|---|
| JetPack meta-packages | nvidia-jetpack 7.2.1-b49 | `docs/cuda_tensorrt_dryrun.md` §1 (dpkg) |
| CUDA toolkit | cuda-toolkit-13-2 / 13.2.2-1 | same |
| cuDNN | libcudnn9-cuda-13, libcudnn9-dev-cuda-13, 9.20.0.46-1 | same |
| TensorRT | libnvinfer-dev, libnvinfer-bin, libnvinfer-plugin-dev, 10.16.2.10-1+cuda13.2; nvidia-tensorrt-dev 7.2.1-b49 | same |
| L4T / camera driver | nvidia-l4t-* and arducam-nvidia-l4t-kernel 6.8.12-tegra-39.2.1-20260929103746 (on hold) | `docs/knowledge_base.md` §3, §4.2 |
| Ceres and build deps for OpenVINS | libceres-dev 2.2.0, libeigen3-dev, libboost-*-dev, libsuitesparse-dev 1:7.6.1, libgoogle-glog-dev 0.6.0, libgflags-dev 2.2.2 | `docs/openvins_install_record.md` §1 (installed 27 Nov 2026, approved) |
| OpenVINS (source, not in repo) | upstream master 6948812, built `run_simulation`, `ov_eval` | `docs/openvins_install_record.md` §2-3b. Lives in `~/OpenVINS`, outside the repo |
| v4l-utils | 1.26.1 | `docs/knowledge_base.md` §3 |
| OpenCV | 4.8 with GStreamer (per the v2 brief) | v2 brief. **OPEN:** not re-read in the repo records; first check on the Jetson: `python3 -c "import cv2; print(cv2.__version__)"` and `cv2.getBuildInformation()` |

Known hold status: `apt-mark showhold` = 68 packages. The CUDA, TensorRT, cuDNN and nvidia-jetpack packages are NOT on hold. A plain `apt upgrade` would move them to 7.2.2 (TensorRT 10.16.2 → 11.4.1, CUDA 13.2 → 13.4). See `docs/cuda_tensorrt_dryrun.md` §2 and §5 (decision 2: hold them). **Needs operator approval before any upgrade run.**

## 2. Needed for v2 (each item: why, dry-run check, status)

Dry-run rule: run the check, read the output, and send it to the operator. Do not run the install line until approved.

| # | Item | Why v2 needs it | Dry-run check (read-only) | Status |
|---|---|---|---|---|
| J1 | python3-zmq (pyzmq) and libzmq5 | Message bus between services (ZeroMQ) | `apt-get -s install python3-zmq libzmq5` | OPEN: check |
| J2 | python3-numpy 1.26.x (system) | Locked version (`requirements-lock.txt`) | `apt-cache policy python3-numpy` then `apt-get -s install python3-numpy` | OPEN: check |
| J3 | pymavlink 2.4.50 (pip, pure Python, aarch64 safe) | MAVLink GPS_INPUT, FC telemetry | `pip download --no-deps -d /tmp/x pymavlink==2.4.50` (download only, no install) | OPEN: check |
| J4 | PyYAML 6.0.1 | Config files (already in the lock) | `python3 -c "import yaml; print(yaml.__version__)"` | OPEN: check |
| J5 | pybind11 and C++ build tools (cmake, g++) | C++ hot paths only where profiling shows need (A10) | `apt-cache policy pybind11-dev cmake` and `apt-get -s install pybind11-dev cmake` | OPEN: check |
| J6 | TensorRT Python bindings (`import tensorrt`) and `trtexec` | TensorRT FP16 backends from the same ONNX models | `python3 -c "import tensorrt as t; print(t.__version__)"`; `which trtexec` | OPEN: check (the forum record says the Python bindings may be missing after an ISO install) |
| J7 | ONNX (`onnx` pip) for building TensorRT engines from ONNX on the Jetson | Engines are built on the Jetson from ONNX (never copied) | `pip download --no-deps -d /tmp/x onnx` (download only) and check the aarch64 wheel exists for cp312 | OPEN: check |
| J8 | GTSAM (factor graph, Phase 4 A6) | Sliding-window fusion | No aarch64 Python 3.12 wheel is verified yet. **Check the PyPI wheel list for `gtsam` cp312 aarch64 first** before any build from source | OPEN: check. Likely a source build (heavy) |
| J9 | GStreamer plugins for the OV9281 and Argus paths | Existing capture path (`vnav_capture.py`, `vnav_v4l2.py`) | `gst-inspect-1.0 nvarguscamerasrc` and `dpkg -l | grep gstreamer1.0` | OPEN: check (Argus was verified in Phase 1) |
| J10 | ArduPilot SITL: NOT needed on the Jetson | SITL runs on the VPS | none | Not required |

ONNX Runtime and the model runtimes for the VPS are NOT on this list. The Jetson uses TensorRT for the matchers. ONNX Runtime CPU is for the VPS only. A Jetson ONNX Runtime build is only needed if the TensorRT path fails, and that would be a separate item with its own dry-run.

## 3. Tests the Jetson runs after pull (planned in `docs/jetson_handoff.md`, Phase 5)

Listed here so the package list matches the test list: camera capture (OV9281 and IMX477), TensorRT backend builds and latency, real latency of the fast path, thermal behaviour (`tegrastats`), 30-minute soak. Each of these needs only the packages in section 1 plus the items J1 to J7.

## 4. Rules that apply to every item here

- No `apt upgrade`, `apt full-upgrade`, `apt dist-upgrade`, `do-release-upgrade`, `apt-mark unhold`, firmware flash, Jetson-IO change, or edit of `/boot/extlinux/extlinux.conf` (`CLAUDE.md`, configuration lock).
- Check the installed version first. Check JetPack 7.2.1 / Ubuntu 24.04 compatibility. Show the exact command. Wait for approval.
- The VPS may not stand in for a Jetson check. Packages are checked on the Jetson.

## Session 2 (algo-a) additions (28 Nov 2026)

Appended by Session 2 (algorithms A). Nothing above this line was edited.

- **gtsam 4.2.2** (Python wheel, `pip install gtsam==4.2.2`): needed for the A6 factor graph if adopted. Jetson install NOT checked: check the aarch64 wheel exists for Python 3.12 on JetPack 7.2.1 / Ubuntu 24.04 before adopting. Not installed on the Jetson.
- **OpenVINS** (optional, development comparison only, GPLv3, not in the product): needs Ceres and Eigen; not yet built.

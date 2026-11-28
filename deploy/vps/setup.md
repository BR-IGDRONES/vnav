# VPS development machine: setup record (VNAV v2)

Recorded 27 Nov 2026 (Phase 0). The VPS is the CODE machine. It builds, tests and simulates. It never flies, never talks to a flight controller, and does not run the Jetson's camera. Jetson numbers are measured on the Jetson only.

Every install on this VPS is listed in section 3, with the command and the version it produced.

## 1. Machine

| Item | Value |
|---|---|
| OS | Ubuntu 24.04.4 LTS (noble) |
| Kernel | 7.0.0-1020-azure |
| CPU | AMD EPYC 7763 64-Core Processor (virtualised), x86_64 |
| Cores | 8 vCPU (1 socket, 4 cores, 2 threads per core) |
| RAM | 31 GiB, no swap |
| Disk (root) | 290 GB, 68 GB free at 77 % used when recorded (free space moved between 17 GB and 68 GB during the session; check before any large build or soak) |
| GPU | none (`nvidia-smi` absent). The VPS runs ONNX Runtime on CPU only |
| Python | 3.12.3 (system) |
| Architecture note | VPS is x86_64; the Jetson is aarch64. Flight-service code must not depend on x86-only wheels or intrinsics. |
| GitHub | `gh` logged in with the BR-IGDRONES account (active). Clone: `~/vnav2` = `/srv/victim/vnav2` |
| Git identity | smiley-victim (repo config) |
| Sudo | passwordless `sudo` for the `victim` user (used only for the apt installs below) |

## 2. Repository state at setup

| Item | Value |
|---|---|
| Clone | `https://github.com/BR-IGDRONES/vnav.git` into `~/vnav2` (fresh; no copied folder used) |
| Default branch on origin | `consolidate` (HEAD) |
| Branch `dev` | created locally from `origin/dev` at `c4106cf` |
| Branch `v2` | created from `dev` at `c4106cf` (the v2 work branch) |
| Tags (not moved, not deleted) | demo-v1 → 8827908, demo-v2 → bc38c6e, demo-v3 → 470329a, demo-v4 → 7b83796 (annotated tag objects: e837818, 01f24e8, 1273f50, b50bc37) |
| Other remote branches | consolidate, demo-v2-frozen, demo-v3-frozen, demo-v4-frozen, fix-prep, master, s1-velocity, s1v2 |

Note: `status.md` says the trunk is `master`, and the repo's default HEAD is `consolidate`. Nothing changed.

## 3. Installs on this VPS (each one recorded)

Installed with `sudo apt-get install -y --no-install-recommends` on 27 Nov 2026.

| Package | Version installed | Why |
|---|---|---|
| python3-numpy | 1:1.26.4+ds-6ubuntu1 | Matches `requirements-lock.txt` (numpy 1.26.4) |
| python3-opencv | 4.6.0+dfsg-13.1ubuntu1 (pulls libopencv 4.6, GStreamer build: `GStreamer: YES`) | Test and tool runs. **Version differs from the Jetson (4.8).** See section 5 |
| python3-scipy | 1.11.4-6build1 | Matches lock (SciPy 1.11.4) |
| python3-pytest | 7.4.4-1 | Test runner (the test catalogue uses unittest; pytest kept for v2 tests) |
| python3-zmq | 24.0.1-5build1 | ZeroMQ bindings for the v2 message bus (Phase 2) |
| cmake | 3.28.3-1build7 | Build tool for C++ modules (pybind11, Phase 4 A10) |
| gir1.2-gstreamer-1.0, gir1.2-gst-plugins-base-1.0, gstreamer1.0-plugins-base, python3-gi | gi 3.48.2-1 (installed ok) | `vnav_capture.py` imports `gi` GStreamer bindings; without them 3 capture tests error |

Python virtual environment (outside the repo, so `.venv/` in `.gitignore` is not needed):

| Item | Value |
|---|---|
| Path | `/srv/victim/venvs/vnav2` |
| Created with | `python3 -m venv --system-site-packages` (system OpenCV, numpy and scipy visible) |
| pip install | `pymavlink==2.4.50` (the version pinned in `requirements-lock.txt`) |
| Use | `/srv/victim/venvs/vnav2/bin/python -I -m unittest discover -s tests -t .` |

Installed later in Phase 1 (27 Nov 2026), each recorded here:

| Item | Version | Install | Why |
|---|---|---|---|
| opencv-python-headless | 4.8.1.78 (pip wheel, `--no-deps`, into the venv) | `pip install --no-deps opencv-python-headless==4.8.1.78` | API parity with the Jetson (OpenCV 4.8). No GStreamer in this wheel: GStreamer tests are Jetson-only (`VNAV_PLATFORM=jetson`) |
| onnxruntime | 1.20.1 (pip, into the venv) | `pip install onnxruntime==1.20.1` | VPS CPU inference for the matcher backends. Licence verified from installed metadata (MIT) |
| poppler-utils | apt | `sudo apt-get install -y --no-install-recommends poppler-utils` | `pdftotext` to read the Copernicus licence PDFs (licence check, `docs/licences.md`) |
| ArduPilot source | Copter-4.7.3, commit d9c5097c3d8333435712ffed86bca8ce00c4bb46 | `git clone --depth 1 --branch Copter-4.7.3 --recurse-submodules --shallow-submodules https://github.com/ArduPilot/ardupilot.git /srv/victim/src/ardupilot-4.7.3` | SITL for the v2 simulator (Phase 2). Same tag as the Jetson |
| ArduPilot prerequisites | apt packages and a Python venv at `/srv/victim/venv-ardupilot` (created by ArduPilot's own script) | `Tools/environment_install/install-prereqs-ubuntu.sh -y` | Build tools for waf. Includes a wxPython build for MAVProxy's GUI (slow; not needed for SITL) |
| ArduCopter SITL build | board `sitl`, target `copter` | `./modules/waf/waf-light configure --board sitl && ./modules/waf/waf-light copter` | Build status is recorded in §7 |

Not installed yet (each needs a recorded install in the phase that uses it): GTSAM, pybind11, OpenVINS on the VPS, DINOv2 model runtime, Docker images.

## 4. Unit test results on this VPS

Command: `cd ~/vnav2 && /srv/victim/venvs/vnav2/bin/python -I -m unittest discover -s tests -t .`

| Run | Result |
|---|---|
| system python, no venv | 81 tests: 1 failure (`test_cv2_not_from_venv_pip`), 17 errors (`pymavlink` missing) |
| venv + pymavlink | 91 tests: 7 errors (GStreamer `Gst` namespace missing) |
| venv + pymavlink + GStreamer gi | 93 tests: 87 pass, 4 errors, 2 skipped |
| venv + pymavlink + GStreamer gi + OpenCV 4.8 wheel (calib API now matches the Jetson) + test fixes | **100 tests: all OK, 3 skipped** (Jetson-only camera and GStreamer checks, with reasons) |

The 4 remaining errors are all in `tests/test_calib.py`: the code calls `cv2.aruco.CharucoBoard.generateImage` and `getChessboardCorners`, which the OpenCV 4.6 aruco module does not provide under those names. The Jetson's OpenCV 4.8 provides them. This is an environment version gap, not a logic failure, and it is decided in section 5.

Defect in the test suite (recorded, not fixed on legacy code): `tests/test_opencv_build.py::test_cv2_not_from_venv_pip` assumes a venv is active. Run with system python, `venv` resolves to `/usr` and the check fails for the system OpenCV. It passes inside the venv. Fix in v2.

## 5. Decisions needed or open (VPS)

1. **OpenCV version: DECIDED (operator, 27 Nov 2026).** The VPS venv uses `opencv-python-headless==4.8.1.78` for API parity with the Jetson. No source build. The GStreamer and camera tests are Jetson-only and skip on the VPS with a reason. The apt OpenCV 4.6 stays installed but is not used by the venv.
2. **Disk.** Free space moved from 17 GB to 68 GB within the session, so the disk is at risk when logs or SITL instances grow. Log retention and a size cap go into the v2 logging design (Phase 2).
3. **Automatic updates.** `unattended-upgrade` ran at 06:32 on 27 Nov. It can change system packages (including numpy and OpenCV). Pin or hold the packages the tests depend on before Phase 2 CI.

## 6. Commands used to reproduce this record

```bash
gh auth status
git clone https://github.com/BR-IGDRONES/vnav.git ~/vnav2
cd ~/vnav2 && git checkout -b dev origin/dev && git checkout -b v2
sudo apt-get install -y --no-install-recommends python3-numpy python3-opencv python3-scipy python3-pytest python3-zmq cmake
sudo apt-get install -y --no-install-recommends gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gstreamer1.0-plugins-base python3-gi
python3 -m venv --system-site-packages /srv/victim/venvs/vnav2
/srv/victim/venvs/vnav2/bin/pip install "pymavlink==2.4.50"
/srv/victim/venvs/vnav2/bin/python -I -m unittest discover -s tests -t .
```

## 7. ArduCopter SITL build status (27 Nov 2026)

| Step | Status |
|---|---|
| Source clone at Copter-4.7.3 (d9c5097c3d8333435712ffed86bca8ce00c4bb46) | done |
| ArduPilot's full prerequisites script (`install-prereqs-ubuntu.sh`) | stopped by the operator's instruction: it was compiling wxPython (MAVProxy GUI, not needed for SITL). Its apt packages were installed. The build processes were stopped by PID |
| SITL-only apt packages (noble) | `build-essential ccache g++ gawk make python3-pexpect libtool libxml2-dev libxslt1-dev python3-dev python3-pip python3-setuptools python3-numpy python3-pyparsing python3-psutil` (installed with apt-get, `--no-install-recommends`) |
| Python for waf | venv `/srv/victim/venvs/ardupilot-build` (system site packages), `empy==3.3.4` (the version the ArduPilot script pins), installed with pip |
| `./modules/waf/waf-light configure --board sitl` | done: succeeded (log `/srv/victim/src/ardupilot_configure.log`) |
| `./modules/waf/waf-light build --targets bin/arducopter -j8` | done in 3 min 26 s (1419 steps). Binary: `/srv/victim/src/ardupilot-4.7.3/build/sitl/bin/arducopter` (5.6 MB) |
| Headless smoke test (`sim/sitl_smoke.py`) | **PASS**: heartbeat, EKF position OK after 41 s (EKF flags 831), arm, takeoff to 9.2 m (target 10 m, 90 % threshold), LAND, disarm after 24 s. Arming checks were not changed. Result: `sim/results/sitl_smoke_vps.json` |

MAVProxy was not installed (optional). The smoke test uses pymavlink 2.4.50 in `/srv/victim/venvs/vnav2` directly.

Test notes from the first run: the EKF check failed in the first attempt because `EKF_STATUS_REPORT` is not in the default SITL stream rates. The script now requests it with `MAV_CMD_SET_MESSAGE_INTERVAL`. The first attempt is kept in the log history only.

## 8. Shell environment (27 Nov 2026)

ArduPilot's prerequisites script appended `source /srv/victim/venv-ardupilot/bin/activate` to `/srv/victim/.profile`, so every login shell activated that venv. The operator asked for it to be removed. The line was removed (backup kept as `/srv/victim/.profile.bak-before-ardupilot-activate-removal`). Nothing depends on it: all project commands call their venv by full path (`/srv/victim/venvs/vnav2/bin/python`, `/srv/victim/venvs/ardupilot-build/bin`).

## Session 2 (algo-a) additions (28 Nov 2026)

Appended by Session 2 (algorithms A). Nothing above this line was edited.

- **gtsam 4.2.2** installed into the VPS venv `/srv/victim/venvs/vnav2` with `pip install "gtsam==4.2.2"`. Verified: `import gtsam` works (`gtsam/__init__.py` under `venvs/vnav2/lib/python3.12/site-packages`). Used by the A6 factor-graph work. Not in `requirements-lock.txt` yet: add it there when A6 is adopted.
- **OpenVINS**: no checkout found on this VPS (`/srv/victim/OpenVINS` absent). Build not attempted yet; see docs/algo_a_results.md for the 30-minute time-box decision.

### Session 2 (algo-a): OpenVINS build plan on the VPS (28 Nov 2026, NOT YET INSTALLED)
- Source: github.com/rpng/open_vins at commit 6948812 (upstream master, the commit that builds against Ceres 2.2). Cloned to `/srv/victim/OpenVINS`, outside the repository. Licence GPLv3: internal development only; product VIO remains our own filter (planned).
- Apt packages needed (NOT installed; need sudo and owner approval): libeigen3-dev, libceres-dev (2.2), libboost-dev, libboost-filesystem-dev, libboost-system-dev, libsuitesparse-dev, libgoogle-glog-dev, libgflags-dev, libopencv-dev (OpenCV 4.x C++ headers). These are the same packages the Jetson build used (docs/openvins_install_record.md section 1), plus libopencv-dev for the C++ headers.
- Build (after approval): `cmake .. -DCMAKE_BUILD_TYPE=Release -DENABLE_ROS=OFF -DENABLE_ARUCO_TAGS=OFF` then `nice -n 10 make -j2 run_simulation`.
- Installed (28 Nov 2026, owner approved, `sudo apt-get install -y --no-install-recommends`): libeigen3-dev 3.4.0-4build0.1; libceres-dev 2.2.0+dfsg-4.1ubuntu2; libboost-dev / libboost-filesystem-dev / libboost-system-dev 1.83.0.1ubuntu2; libsuitesparse-dev 1:7.6.1+dfsg-1build1; libgoogle-glog-dev 0.6.0-2.1build1; libgflags-dev 2.2.2-2build1; libopencv-dev 4.6.0+dfsg-13.1ubuntu1 (note: the Jetson used OpenCV 4.8; this VPS has 4.6, a difference to record).
- Added (28 Nov 2026, owner approved): libboost-thread-dev 1.83.0.1ubuntu2; libboost-date-time-dev 1.83.0.1ubuntu2 (both needed by the pinned OpenVINS CMake). Configure then succeeds: `cmake .. -DCMAKE_BUILD_TYPE=Release -DENABLE_ROS=OFF -DENABLE_ARUCO_TAGS=OFF` in `/srv/victim/OpenVINS/ov_msckf/build`.
- Build (ov_msckf_lib, nice -n 10, make -j2): started 28 Nov 2026; log `/srv/victim/OpenVINS/build_lib.log`. Earlier status (superseded): cmake configure in `/srv/victim/OpenVINS/ov_msckf/build` (flags as above) FAILS: `find_package(Boost COMPONENTS system filesystem thread date_time)` needs the Boost `thread` and `date_time` components, which are not among the nine approved packages (`libboost-thread-dev`, `libboost-date-time-dev`). Waiting for owner approval to install these two; nothing else installed. Make not started.

## 9. Learned matchers (Session 3, algo-b, 28 Nov 2026)

Runtime (VPS) venv `/srv/victim/venvs/vnav2` is unchanged: ONNX Runtime 1.20.1 (MIT, verified from installed metadata),
OpenCV 4.8.1, numpy 1.26.4. The learned matcher runs on it without torch.

Export venv (torch, lightglue, ONNX export tools), used ONLY to export graphs, never at run time:
```bash
python3 -m venv --system-site-packages /srv/victim/venvs/algo-b-export
/srv/victim/venvs/algo-b-export/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 torchvision==0.20.1
/srv/victim/venvs/algo-b-export/bin/pip install onnx==1.17.0 onnxruntime==1.20.1 kornia==0.7.4
/srv/victim/venvs/algo-b-export/bin/pip install "git+https://github.com/cvg/LightGlue.git"   # resolved to 5a650c44 (committed 25 Oct 2026)
/srv/victim/venvs/algo-b-export/bin/pip install onnxscript          # needed by the dynamo exporter (LightGlue graph)
/srv/victim/venvs/algo-b-export/bin/pip install "numpy==1.26.4"     # pulled to 2.x by the lines above; pinned back
```
Notes from the install: the resolver pulled `opencv-python` 5.x via kornia/lightglue into the export venv, and numpy
2.x via onnxscript; both are inside the export venv only. `onnxscript` upgrades numpy again (dependency conflict warning
with scipy 1.11 in the system site packages); that does not affect the runtime venv.

Model files: `python3 tools/matchers/fetch_models.py` (sha256 pinned in the script). Exports:
`/srv/victim/venvs/algo-b-export/bin/python -I tools/matchers/aliked_onnx/export_aliked.py` then `verify_onnx.py` (parity).
Model directory `/srv/victim/models/vnav-matchers`, outside git.

## Gazebo Harmonic and the ArduPilot Gazebo plugin (28 Nov 2026, approved by the owner)
- OSRF apt repository added (`/etc/apt/sources.list.d/gazebo-stable.list`, key `/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg`).
- Installed: gz-harmonic (Gazebo Sim 8.15.0), libgz-transport13-dev 13.7.0, rapidjson-dev, libgstreamer1.0-dev and plugins-base dev,
  cppzmq-dev. Plugin built from `github.com/ArduPilot/ardupilot_gazebo` at commit f116b03 in `/srv/victim/src/ardupilot_gazebo/build`.
- **Upgraded package: libsqlite3-0 to 3.45.1-1ubuntu2.11** (a dependency of gz-harmonic; the only pre-existing package whose version
  changed in this install). Recorded here as the owner asked. Nothing else existing was upgraded; no NVIDIA, kernel or boot package.

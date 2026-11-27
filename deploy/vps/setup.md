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

Not installed yet (each needs a recorded install in the phase that uses it): ArduPilot 4.7.3 SITL, ONNX Runtime, GTSAM, pybind11, OpenVINS on the VPS, a DINOv2/ALIKED/LightGlue model runtime, Docker images.

## 4. Unit test results on this VPS

Command: `cd ~/vnav2 && /srv/victim/venvs/vnav2/bin/python -I -m unittest discover -s tests -t .`

| Run | Result |
|---|---|
| system python, no venv | 81 tests: 1 failure (`test_cv2_not_from_venv_pip`), 17 errors (`pymavlink` missing) |
| venv + pymavlink | 91 tests: 7 errors (GStreamer `Gst` namespace missing) |
| venv + pymavlink + GStreamer gi | **93 tests: 87 pass, 4 errors, 2 skipped** |

The 4 remaining errors are all in `tests/test_calib.py`: the code calls `cv2.aruco.CharucoBoard.generateImage` and `getChessboardCorners`, which the OpenCV 4.6 aruco module does not provide under those names. The Jetson's OpenCV 4.8 provides them. This is an environment version gap, not a logic failure, and it is decided in section 5.

Defect in the test suite (recorded, not fixed on legacy code): `tests/test_opencv_build.py::test_cv2_not_from_venv_pip` assumes a venv is active. Run with system python, `venv` resolves to `/usr` and the check fails for the system OpenCV. It passes inside the venv. Fix in v2.

## 5. Decisions needed or open (VPS)

1. **OpenCV version.** The VPS has 4.6 (apt). The Jetson has 4.8 with GStreamer. Options: (a) build OpenCV 4.8 from source with GStreamer on the VPS (long build, ~30-60 min on 8 vCPU, adds a dependency record); (b) use a pip `opencv-contrib-python-headless==4.8.x` wheel in the venv for tests (no GStreamer, so the GStreamer test would fail there); (c) keep 4.6 and mark the 4 aruco tests as environment-skipped. **Recommended: (a) in Phase 2**, so the VPS and the Jetson run the same OpenCV API. Until then the 4 tests stay as recorded errors.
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

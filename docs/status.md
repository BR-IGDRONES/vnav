# GPS-Denied Visual Navigation – Project Status Summary

**Date:** 19 November 2026
**Current phase:** Phase 2 – Camera Calibration (entry tasks)
**Completed:** Phase 1 – Jetson and Camera Bring-up

---

## 1. Project phase overview

| Phase | Title | Status |
|---|---|---|
| 1 | Jetson and Camera Bring-up | ✅ Complete |
| 2 | Camera Calibration | ▶️ **Current**, entry tasks in progress |
| 3 | Computer Vision | Not started |
| 4 | Visual Odometry | Not started |
| 5 | Visual-Inertial Odometry | Not started |
| 6 | Flight Controller Integration | Not started |
| 7 | Navigation Validation | Not started |
| 8 | Controlled UAV Testing | Not started |

---

## 2. Hardware

| Item | Details | Status |
|---|---|---|
| Companion computer | NVIDIA Jetson Orin Nano Super Developer Kit, 8 GB, 25W mode | ✅ Verified |
| Camera | Arducam for Raspberry Pi HQ Camera, Sony IMX477, 12.3 MP, rolling shutter, CS mount | ✅ Verified |
| Camera device | `/dev/video0`, Argus `sensor-id=0`, kernel name `imx477 10-001a` | ✅ Verified |
| Lens | Not yet identified | ⏳ Phase 2 entry task |
| CSI connector | Not yet recorded (CAM0 / CAM1) | ⏳ Phase 2 entry task |
| Flight controller (primary) | CubePilot Cube Orange+, ArduPilot | Selected, integration in Phase 6 |
| Flight controller (alternative) | CUAV X7+, ArduPilot | Available |
| Bench flight controllers | Zerodrag Strix H7, DakeFPV H743 | Available for early MAVLink link tests |
| IMU for VIO | Dedicated IMU or flight-controller IMU via MAVLink | Decision in Phase 5 |

---

## 3. Software and configuration

| Item | Value | Status |
|---|---|---|
| JetPack / L4T | 7.2.1 / R39.2.1 | ✅ Verified |
| Ubuntu / kernel | 24.04.5 LTS / 6.8.12-1021-tegra | ✅ Verified |
| Camera driver | `arducam-nvidia-l4t-kernel` 6.8.12-tegra-39.2.1 (matches kernel) | ✅ Verified |
| Boot configuration | `DEFAULT JetsonIO`, Arducam IMX477 Dual overlay | ✅ Verified |
| Configuration lock | All `nvidia-l4t-*` and Arducam packages on hold | ✅ Applied |
| CUDA / TensorRT / cuDNN | Not installed (base system only) | Install when a later phase requires it |

---

## 4. Phase 1 results (complete)

| Result | Value |
|---|---|
| Camera modes | Mode 0: 4032×3040 @ 21 fps · Mode 1: 3840×2160 @ 30 fps · Mode 2: 1920×1080 @ 60 fps |
| Working mode for VO | **Mode 2: 1920×1080 @ 60 fps** (same field of view as 4K) |
| Field of view | Mode 0 full sensor; modes 1 and 2 centre 16:9 crop (≈ 71% of sensor height) |
| Frame rate | 60.00 fps |
| Dropped frames | 0 (in all tests) |
| Frame interval stability | 16.666 – 16.667 ms |
| Extended run | ≈ 8.4 min, 0 drops, no errors |
| Peak temperature (camera load) | 52.3 °C |
| Timestamps | `CLOCK_MONOTONIC`, end of frame, hardware sequence counter |
| Exposure setting (mode 2) | Capped at ≤ 16 ms to hold 60 fps |
| Indoor image quality | Maximum gain at 60 fps; hazy, low contrast, colour cast |

Moved to later phases:
- Capture-to-processing latency → Phase 3.
- Full-length (≥ 30 min) soak under VO load → Phase 7.

---

## 5. Phase 2 checklist (current)

| # | Task | Status |
|---|---|---|
| 2.1 | Identify the lens: focal length, aperture, mount, focus and aperture rings | ⏳ Next |
| 2.2 | Record the CSI connector label | ⏳ Next |
| 2.3 | Clean the lens, set the aperture, arrange good, even lighting | ⏳ |
| 2.4 | Verify exposure and gain in mode 2 (gain well below maximum) | ⏳ |
| 2.5 | Set focus for operational distance; lock focus and aperture | ⏳ |
| 2.6 | Prepare calibration target (checkerboard or ChArUco, rigid and flat, scale verified) | ⏳ |
| 2.7 | Capture calibration images in mode 2, covering the full image area | ⏳ |
| 2.8 | Compute focal length, principal point, distortion; report reprojection error | ⏳ |
| 2.9 | Validate on images not used for calibration | ⏳ |
| 2.10 | Dark-frame check for hot pixels | ⏳ |
| 2.11 | Determine camera mounting position and orientation | ⏳ |
| 2.12 | Save versioned calibration file (mode, resolution, lens, focus, aperture) | ⏳ |

**Phase 2 exit criteria:** calibration computed in mode 2 with locked focus and aperture, acceptable reprojection error, validated on independent images, and saved with full settings recorded.

---

## 6. Key engineering decisions

| Decision | Detail |
|---|---|
| VO working mode | Mode 2, always set explicitly (Argus defaults to mode 1) |
| Exposure limit | ≤ 16 ms in mode 2; shorter limits expected for flight |
| Processing format | Grayscale |
| Power mode | 25W for all performance work |
| Software updates | Frozen; changes only through a planned, documented procedure |
| Calibration validity | Valid only for mode 2 with the locked lens, focus and aperture |
| Flight controller | Cube Orange+ primary (triple, isolated, temperature-controlled IMUs); CUAV X7+ alternative |

---

## 7. Risks being tracked

| Risk | Mitigation |
|---|---|
| Rolling shutter under motion and vibration | Short exposure, vibration isolation, Phase 7 testing |
| Low light indoors | Lens and aperture check, good bench lighting |
| Driver tied to exact L4T release | Package holds; planned upgrades only |
| Thermal load not yet tested with processing | Full soak under VO load in Phase 7 |
| Cube Orange+ needs a carrier board | Confirm carrier board and ports in Phase 6 |

---

## 8. Project documents

| Document | Purpose |
|---|---|
| System Prompt v3 | Guidance and rules for continuing the project with the assistant |
| Visual Nav Knowledge Base | Verified hardware, configuration, capabilities and measured performance |
| Project Status Summary | This document: where the project stands and what comes next |

---

## 9. Next actions

1. Read the lens markings, take a side photo of the camera, and note the CSI connector label.
2. Clean the lens and set the aperture.
3. Under good lighting, capture a mode 2 frame and check exposure and gain.
4. Set and lock focus for the operational distance.
5. Prepare the calibration target.

# GPS-Denied Visual Navigation – Project Status Summary

**Date:** 19 November 2026
**Current phase:** Phase 2 – Camera Calibration (entry tasks)
**Completed:** Phase 1 – Jetson and Camera Bring-up
**Plan:** 13-phase plan from the Master Guide (Section 8)

---

## 1. Project phase overview

| Phase | Title | Status |
|---|---|---|
| 1 | Jetson and Camera Bring-up | ✅ Complete |
| 2 | Camera Calibration | ▶️ **Current**, entry tasks in progress |
| 3 | Computer Vision Pipeline | Not started |
| 4 | Visual Odometry (short: pipeline proof, tracking, record/replay, drift baseline) | Not started |
| 5 | Visual-Inertial Odometry | Not started |
| 6 | Flight Controller Link and Data Rig | Not started |
| 7 | Recording Flights (logging only) | Not started |
| 8 | Map Package and Offline VPS | Not started |
| 9 | Particle Filter Fusion (offline replay) | Not started |
| 10 | Real-time Onboard Integration | Not started |
| 11 | Flight Controller Output (simulation, then bench) | Not started |
| 12 | Navigation Validation (shadow flights) | Not started |
| 13 | Controlled UAV Testing | Not started |

**Phase 4 scope:** short. Prove the camera pipeline, tracking, record/replay and a drift baseline. No custom VO; OpenVINS comes in Phase 5.

**Track B (optional, parallel):** offline VPS and particle-filter prototyping on the UAV-VisLoc dataset, on the laptop only. It never changes the phase order or gates any phase. Its results are prototypes and don't count as Phase 8/9 verification.

---

## 2. Hardware

| Item | Details | Status |
|---|---|---|
| Companion computer | NVIDIA Jetson Orin Nano Super Developer Kit, 8 GB, 25W mode | ✅ Verified |
| Camera | Arducam for Raspberry Pi HQ Camera, Sony IMX477, 12.3 MP, rolling shutter, CS mount | ✅ Verified |
| Camera device | `/dev/video0`, Argus `sensor-id=0`, kernel name `imx477 10-001a` | ✅ Verified |
| Lens (current) | Arducam 35 mm, F1.6 (markings read 20 Nov 2026) — horizontal FOV ≈ 9.7° in mode 2 | ❌ Fails footprint check (20 m at 120 m AGL); replace |
| CSI connector | Not yet recorded (CAM0 / CAM1) | ⏳ Phase 2 entry task |
| Flight controller (primary) | CubePilot Cube Orange+, ArduPilot | Selected, integration in Phase 6 |
| Flight controller (alternative) | CUAV X7+, ArduPilot | Available |
| Bench flight controllers | Zerodrag Strix H7, DakeFPV H743 | Available for early MAVLink link tests |
| IMU for VIO | Dedicated IMU or flight-controller IMU via MAVLink | Decision in Phase 5 |

### 2.1 Hardware still required

| Item | Why it's needed | Needed by |
|---|---|---|
| **Wide-angle lens — REQUIRED** (35 mm lens failed). Spec: focal length 2.8–3.5 mm; CS mount (or C + adapter); image circle ≥ 1/2.3"; rectilinear, low distortion (not fisheye); manual focus and iris with lock screws; rated ≥ 5 MP. Confirm every value on the vendor datasheet | Footprint ≥ 200 m wide at cruise height for VPS matching; wide FOV also helps VIO | Phase 2 (before calibrating) — **blocks 2.4–2.10, 2.13** |
| Calibration target (checkerboard or ChArUco, rigid and flat) | Intrinsic calibration | Phase 2 |
| NVMe SSD | Logging (raw mode 2 ≈ 249 MB/s) | Phase 3 |
| Dedicated IMU (only if chosen over FC IMU) | Well-timed IMU data for VIO | Phase 5 |
| Cube Orange+ carrier board (if not on hand) | Cube Orange+ cannot be used without one | Phase 6 |
| GPS module for the FC | Ground truth during development; backup source | Phase 6 |
| Downward rangefinder (lidar type) | Height above ground → image scale for VPS and VIO | Phase 6 |
| Flight-grade Jetson power supply | Never power the Jetson from an unsuitable FC BEC | Phase 6 |
| Vibration-isolated camera mount | Motion blur and rolling-shutter wobble are top failure causes | Phase 7 |

Data still required: licensed satellite imagery and DEM for the operating area (Phase 8).

---

## 3. Software and configuration

| Item | Value | Status |
|---|---|---|
| JetPack / L4T | 7.2.1 / R39.2.1 | ✅ Verified |
| Ubuntu / kernel | 24.04.5 LTS / 6.8.12-1021-tegra | ✅ Verified |
| Camera driver | `arducam-nvidia-l4t-kernel` 6.8.12-tegra-39.2.1 (matches kernel) | ✅ Verified |
| Boot configuration | `DEFAULT JetsonIO`, Arducam IMX477 Dual overlay | ✅ Verified |
| Configuration lock | All `nvidia-l4t-*` and Arducam packages on hold | ✅ Applied |
| CUDA / TensorRT / cuDNN | Not installed (base system only) | Controlled install in Phase 10, after compatibility check |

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
- Full-length (≥ 30 min) soak under full load → Phase 10.

---

## 5. Phase 2 checklist (current)

| # | Task | Status |
|---|---|---|
| 2.1 | Identify the lens: focal length, aperture, mount, focus and aperture rings | ✅ Arducam 35 mm F1.6 (mount, image format and ring details not yet recorded) |
| 2.2 | Lens footprint check: footprint width = AGL × 5.95 mm / focal length (mm). Pass = ≥ 200 m at 100–120 m AGL (needs f ≤ 2.98 mm at 100 m, f ≤ 3.57 mm at 120 m). If it fails, choose a wider lens **before** calibrating | ❌ **Failed:** 35 mm → 17 m at 100 m, 20.4 m at 120 m (need ≥ 200 m). Wider lens required |
| 2.3 | Record the CSI connector label | ⏳ |
| 2.4 | Clean the lens, set the aperture, arrange good, even lighting | ⏳ |
| 2.5 | Verify exposure and gain in mode 2 (gain well below maximum) | ⏳ |
| 2.6 | Set focus for operational distance (infinity for flight); lock focus and aperture | ⏳ |
| 2.7 | Prepare calibration target (checkerboard or ChArUco, rigid and flat, scale verified) | ⏳ |
| 2.8 | Capture calibration images in mode 2, covering the full image area | ⏳ |
| 2.9 | Compute focal length, principal point, distortion; report reprojection error | ⏳ |
| 2.10 | Validate on images not used for calibration | ⏳ |
| 2.11 | Dark-frame check for hot pixels | ⏳ |
| 2.12 | Determine camera mounting position and orientation | ⏳ |
| 2.13 | Save versioned calibration file (mode, resolution, lens, focus, aperture) | ⏳ |

**Phase 2 exit criteria:** lens meets the footprint requirement; calibration computed in mode 2 with locked focus and aperture; reprojection error low and consistent on held-out images; undistorted straight lines are straight; file saved with full metadata.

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

## 6A. USB camera evaluation (20 Nov 2026)

Device: `18ec:5555` "USB2.0 PC CAMERA" (Arkmicro, UVC 1.00), on a USB 2.0 port (480 Mb/s), `/dev/video1` (video) + `/dev/video2` (metadata). IMX477 unaffected, still on `/dev/video0`.

| Requirement | Measured / verified | Result |
|---|---|---|
| Output format | MJPG (compressed) only; no raw YUYV/GREY listed | ❌ compressed |
| Resolution | 640×480 only | ⚠️ low for VPS |
| Frame rate | Advertised 60 fps; **measured steady 25.0 fps** (mean 39.97 ms, sd 1.93 ms, min 19.99, max 80.00; 60 s run, 2227 intervals after start-up, 0 missing sequence numbers) | ❌ below 30 fps |
| Manual short exposure | No exposure control exposed | ❌ |
| Gain / white balance lock | Gain exposed (16–255 default range); no white-balance control | ⚠️ partial |
| Focus | No focus control | ❌ cannot lock |
| Timestamp | `ts-monotonic`, source `ts-src-soe` = **start of exposure** (IMX477 is end-of-frame) | ⚠️ different convention; needs correction |
| Shutter | Not confirmed (sensor unknown) | ⚠️ assumed rolling |
| Sensor / lens / FOV | Datasheet search for `18ec:5555` found nothing. Frame shows strong barrel distortion (curved rails and walls at edges), so it is wide-angle and probably not rectilinear | ❓ unverified |

**Start-up artefact:** first frame interval was 668 ms (driver start-up), then settled at 20/40 ms.

**Verdict: (b) bench/test camera only. Not usable for navigation.**
- Fails four hard requirements: compressed-only output, 25 fps (< 30), no manual exposure, no focus lock.
- Field of view not measured: it does not change the verdict, so the tape test is not needed for this camera.
- Possible bench use: testing the USB capture and replay code path. Never for flight, and never as a substitute for the IMX477.

Evidence: `logs/usbcam_20261120/usb_ts_60fps.txt`, `stills/usbcam/usb_640x480_last_frame.jpg`.
IMX477 re-check after the USB test: mode 2 capture succeeded (`stills/imx477_recheck_119.jpg`, sharp lab scene).

---

## 7. Risks being tracked

| Risk | Mitigation |
|---|---|
| Rolling shutter under motion and vibration | Short exposure, vibration isolation; measure in Phase 7 recording flights |
| Rolling shutter error too large for VIO/VPS | **Decision point in Phase 7:** if significant, move to a global-shutter camera and repeat all calibration |
| Lens footprint too narrow for VPS matching | **Occurred:** 35 mm lens gives 20 m. Procure a 2.8–3.5 mm low-distortion lens; repeat check 2.2 on its datasheet value, then confirm by tape measurement |
| Satellite imagery / DEM licence | Imagery must be recent and licensed for offline onboard use; source and licence decided in Phase 8 |
| UAV-VisLoc dataset licence (Track B) | Non-commercial terms: use for laptop prototyping only, never in a delivered map package; confirm terms before use |
| Orin Nano 8 GB shared memory budget | VIO on CPU, matcher on GPU; modest keypoint counts; explicit memory budget measured in Phase 10 |
| Low light indoors | Lens and aperture check, good bench lighting |
| Driver tied to exact L4T release | Package holds; planned upgrades only |
| Thermal load not yet tested with processing | ≥ 30 min soak under full load in Phase 10 |
| Cube Orange+ needs a carrier board | Confirm carrier board and ports in Phase 6 |

---

## 8. Project documents

| Document | Purpose |
|---|---|
| `docs/master_guide.md` | Final design (Modules A–G), latency budget, failure handling, 13-phase plan and pass criteria |
| `docs/knowledge_base.md` | Verified hardware, configuration, capabilities and measured performance |
| `docs/status.md` | This document: where the project stands and what comes next |
| `docs/system_prompt_v4.md` | Guidance and rules for continuing the project with the assistant |

---

## 9. Next actions

Latest check (20 Nov 2026): camera working in mode 2 (`stills/scene_mode2_20261120.jpg`). Lens on hand is Arducam 35 mm F1.6, which **fails** the footprint check. Lens-dependent tasks are blocked until a wide-angle lens is fitted.

Can proceed now (lens-independent):
1. Record the CSI connector label (2.3).
2. Dark-frame check for hot pixels, lens capped (2.11) — sensor property, valid for any lens.
3. Prepare and verify the calibration target (2.7).
4. Procure the wide-angle lens (spec in §2.1).

After the new lens arrives:
5. Repeat footprint check (2.2) from datasheet, then confirm with tape at 1 m.
6. Clean lens, set aperture, lighting (2.4); exposure/gain check (2.5); focus at infinity and lock (2.6); then calibration (2.8–2.10, 2.13).

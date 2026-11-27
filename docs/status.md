# GPS-Denied Visual Navigation – Project Status Summary

## RESUME HERE (VNAV v2, 27 Nov 2026)

**Read first:** `docs/phase2_gate.md` (gate status, NOT PASSED for nominal), `docs/decisions.md` (D-001 to D-016),
`docs/v2_audit.md`, `docs/system_design_v2.md`, `docs/requirements.md`, `docs/hazard_analysis.md`.

**Operating mode:** autonomous; the Jetson run is done by the operator (`git pull` there). STOPs: sending to a flight
controller, Jetson system apt installs, a blocking licence, moving tags, secrets.

**Phase status (honest):**

| Phase | Status |
|---|---|
| 0 Setup and audit | Done |
| 1 Design, licences, P1 safety case, self-review | Done (`docs/phase1_review.md`). Open: TensorRT licence text (Jetson action) |
| 2 Clean repo and services | **Not passed.** Done: core library; all 12 service cores with tests (about 150 v2 tests); installer; CI workflow; systemd units; closed-loop SITL harness; replay determinism check; failsafe latency matches demo-v4 (8.1 s vs 8.2 s). Open: nominal route and landing without an EKF failsafe (1 in run 24); service runners; pre-flight BIT in SITL; coverage measurement; installer re-run on the final tree |
| 3 Honest benchmark | Not started |
| 4 Algorithms A1-A10 | Not started (online boresight A1 and DEM ray casting A1 are the first blockers) |
| 5 Check twice, Jetson handoff | Not started |

**Next actions, in order:**
1. Remove the nominal EKF failsafe during descent below the VPS band. Candidate causes recorded in `docs/phase2_gate.md`. Decide and record the fix; do not relax the criteria.
2. Write the service runners and run the pre-flight BIT against SITL, including injected faults.
3. Measure coverage in `libs/vnav_core` and `services/fusion`; re-run the installer on the final tree.
4. Start Phase 3 only after the Phase 2 gate passes.

**Stage A progress (27 Nov 2026):**
- D-017: error-model VIO (demo-v4 parameters) added as a labelled mode, now the default for the Phase 2 gate.
- D-018: reported sigma includes modelled coast drift.
- Model-VIO nominal run 26 (commit 588c5d2, `/srv/victim/sitl_work/s26`): 199 of 199 VPS fixes accepted, route completed,
  max AGL 164 m. One transient "EKF Failsafe" flag that cleared with no LAND mode change before the route ended. The
  strict criterion (zero EKF failsafe messages) counts it, so the nominal gate is NOT passed.
- Still to do in Stage A: the coast coverage check (90 to 99 %), the failsafe run in the error-model mode, and the
  decision on the transient flag (criteria stay as written).

**Stage A, latest (27 Nov 2026):**
- Run 32 (c042819 family, alone): route complete, 199 of 199 VPS fixes, one EKF failsafe flag during descent (D-021 then
  added the learned heading standard error to the drift).
- Run 33 (commit c042819): zero EKF failsafes, 199 of 199 VPS fixes, route complete, but NO DISARM after touchdown (D-022).
  Nominal gate NOT passed. Next: find why the landed detector did not complete (EKF state after the glitch sequence).
- Earlier results and the reason each failed: `docs/decisions.md` D-017 to D-022, `docs/evidence/`.

**Two tracks (27 Nov 2026):**
- Track 1, run 33 no-disarm (D-022): dataflash read. Land detector flags stay at 112 after touchdown (motor-at-lower-limit,
  throttle-mix-at-min and accel-stationary not set). Found our GPS_INPUT sent a constant altitude (584 m) and zero vertical
  velocity with ignore_flags = 0. Fix: GPS_INPUT ignores altitude, vertical velocity and vertical accuracy; barometer
  height and no GPS vertical velocity in the EKF (D-023). Run 34 in flight (`/srv/victim/sitl_work/n34`).
- Track 2, Stage B: ZeroMQ bus (`services/common/bus.py`) with schema-checked messages, committed and tested.
  Runners for the 12 services are next; each wraps its core and is unit-tested without SITL.

**Phase 2 gate, error-model mode (27 Nov 2026), see `docs/phase2_gate.md`:**
- Nominal PASSED on the strict criteria in runs 35, 37 and 38 (seeds 7, 7, 8): zero EKF failsafe messages, all VPS fixes
  accepted, route complete, LAND, disarm after landing.
- Failsafe PASSED: LAND 8.0 s after the stream stop (demo-v4 8.2 s), disarm 137 s after the stop (demo-v4 135 s).
- Still open: the image-VIO mode (Stage D, A5); services as separate processes (Stage B, bus written, runners next); fault
  injection; pre-flight BIT in SITL; coverage; installer re-run on the final tree; the 3-lane parallel repeat.

**Vertical honesty and Stage B (27 Nov 2026):**
- D-025: altitude and vertical velocity are sentinels and ignored; barometer height; no GPS vertical velocity. Re-tested:
  nominal seeds 7 and 8 and the failsafe gate all PASS (`docs/phase2_gate.md` Update 3).
- Stage B: shared runner (`services/common/runner.py`), ZeroMQ bus, fusion and fc_bridge runners on the bus, tested without
  SITL. Runners for capture, imu, vio, vps, map, flight_memory, recorder, supervisor, gcs_status and web_view are NOT written.
- Not done: separate-process gate and fast-path latency; fault injection; pre-flight BIT against SITL; coverage; installer re-run;
  Stage C benchmark; Stage D algorithms (A5 VIO with IMU, A7 flight memory, A1 online boresight).

**Push access (27 Nov 2026):** the gh account `BR-IGDRONES` (admin on the repo) is now the active account for github.com;
it was previously logged in but not active. Pushes work again. d873e82 and 65f098a are pushed to origin/v2. Tags demo-v1..demo-v4 unchanged.

Stage B runners written and unit-tested without SITL (tests/test_v2_services_runners.py, 10 bodies on the shared runner):
capture, imu, vio, vps, map, flight_memory, recorder, supervisor, gcs_status, web_view. NOT yet done: the separate-process
gate (B2), fault injection (B3), pre-flight BIT (B4), coverage (B5), installer re-run (B5). vio and vps need a frame
source; the shared-memory frame reader is not written, so their process entry points stop with a named reason.

**RESUME HERE (27 Nov 2026, after Stage B code work):**
- Done and pushed: one service base (`services/common/service.py`); shared-memory frame ring (`services/common/frame_ring.py`);
  capture, vio and vps on the rings; the signing-key bug fix; installer lifecycle and rollback test; coverage measured.
- Gate status: `docs/phase2_gate.md` Update 4 lists every Stage B criterion and what is still open.
- Next, in order: (1) split the SITL harness into a camera, IMU and SITL-link publisher, so the services run as separate
  processes; (2) wire the vps map tile source and matcher; (3) write the pre-flight BIT and its SITL checks; (4) run B2 nominal
  and failsafe gates as systemd user units; (5) fault injection; (6) only then Stage C, D and E.
- Not started: Stage C benchmark, Stage D algorithms, Stage E handoff.
- Git: push as BR-IGDRONES (see docs/finish_plan.md rules).

**Running:** nothing of mine in the background.

---

## v1 status (27 Nov 2026, EOD). Archived in place, not the v2 plan

_The text below was the v1 RESUME HERE. It describes the `dev` branch (demo-v4) and the Jetson runs. Its CUDA line is out of date (see the open decisions above)._

## RESUME HERE (v1, 27 Nov 2026, EOD)

**Latest (27 Nov, end of day):**
- **Linger enabled** (approved; `Linger=yes`). Long runs use systemd user units and survive a session end.
- **OpenVINS (not in the pipeline):** ov_eval on the built-in simulator (feature points, not images): position RMSE 0.045 m, orientation RMSE 0.18°. Image timing on synthetic 1280×800 frames with a simulated 200 Hz IMU: post-init median 23.6 ms, p99 27.0 ms, max 45.9 ms; 51 MB peak. Hardware requirements in `docs/openvins_install_record.md` §3d. Harness: `scripts/openvins_timing/` (c75ce5c).
- **Demo-v4 tagged** on dev at 7b83796 after a dry-run from a clean clone (camera headless 30 s: 0 missing frames; nominal flight: completed, landed, 0 failsafes; failsafe flight: EKF Land 8.1 s after the stream stop, landed). `~/vnav-demo` is now on branch `demo-v4-frozen`.
- **Next-phase plan:** `docs/next_phase_plan.md` (planning only).
- **Knowledge Base:** not edited. Proposals P1–P3 in `docs/kb_proposals_27nov.md`, waiting for "approved".

**Branch state:** `dev` (HEAD d341d01 or later) contains: demo-v3 code, the S-1b/S-3 fixes, the consolidation (one runner `sitl/closed_loop_v7.py`, one filter `src/vnav_pf.py`, old versions in `archive/`), the exposure read-back, the OpenVINS record and timing harness. Unit suite: 98 tests OK (before the exposure test; the camera test passes on the camera). Tags: demo-v1 (8827908), demo-v2 (bc38c6e), demo-v3 (470329a), demo-v4 (7b83796, annotated tag object b50bc37).

**Soak (done, 27 Nov 11:30):** 35 cases; the first soak was killed at the session end (lingering off) and restarted; 30 nominal: route complete 30/30, EKF failsafe 0/30; seed-1 short 5/5 complete. Coverage min 90.8 %, median 100 %; nominal mean NEES median 1.31 (range 0.79-3.34). Details: docs/health_board.md.

**Consolidation check:** one soak-equivalent case rerun from merged dev (seed 1, h1.0): route 965 vs 966, mean NEES 1.42 vs 1.43, coverage 100 % both, filter median error 0.50 vs 0.51 m. Matches within run-to-run variation (F-1).

**OpenVINS:** upstream master 6948812 builds against system Ceres 2.2 (ROS off, ArUco off, -j2). Built-in simulator (config/rpng_sim/estimator_config.yaml, run from ~/OpenVINS-ws): exit 0, 100.6 s wall, 98 % of one core, 37 MB peak; end-point check 0.11 m (no RMSE; ov_eval not run). Not integrated.

**Camera exposure:** read back at start (exposure 681, gain 100); `--exposure-ctrl` and `--analogue-gain-ctrl` added (raw). UNITS NOT VERIFIED: method (mains-flicker sweep) in docs/exposure_units.md. Do not use for flight until verified.

**Linger (proposal, not run):** `sudo loginctl enable-linger jetson` keeps the systemd user manager running after logout, so transient units (soaks, flights, batches) survive a session end. Nothing changes for interactive use. Needs your approval (sudo).

**Imagery doc:** own-drone orthomosaic section complete (ODM command verified; AGPLv3; PC not Jetson).

**Postponed (one line each):**
- S-2 step test: run the 18 m EKF step on a dedicated run and check the controller's response; plan: an injected step at a set time, check the EKF and the commanded position.
- S-1b (dataflash stops at 352.5 s): plan: add a logging-health check to the runner (writes per second), and check the SD write path during long runs.
- Filter width: all repeats too wide at 50/75 % removal; plan: re-fit on real flight data (Phase 7-9), no tuning before then.
- Image VIO in simulation: plan: replace the error model with image VIO behind the same VIO interface; full-rate rendering, solo runs.
- Lens focal length: plan: pending the operator's lens answer; calibration (docs/calibration_ov9281.md) measures it.
- Field data: plan: first own-drone mapping flight (docs/imagery_sources_india.md), then real footage through scripts/footage_vps.py.
- OV9281 exposure units: plan: mains-flicker sweep on the camera (docs/exposure_units.md).
- OpenVINS integration: plan: after an ov_eval accuracy run on the full trajectory; not in the pipeline yet.

**Running:** nothing.

## 1. Project phase overview

| Phase | Title | Status |
|---|---|---|
| 1 | Jetson and Camera Bring-up | ✅ Complete |
| 2 | Camera Calibration | ⏸ **Deferred.** Full calibration of the flight camera required before Phase 5 (gate in §5D) |
| 3 | Computer Vision Pipeline | ▶️ **Current** (on nominal profile) |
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
| Lens (development) | Arducam 35 mm, F1.6 (markings read 20 Nov 2026), horizontal FOV ≈ 9.7° in mode 2 | 🔧 Development configuration only. Footprint fails at 100–120 m AGL (§5A) |
| CSI connector | Not yet recorded (CAM0 / CAM1) | ⏳ Phase 2 entry task |
| Flight controller (primary) | CubePilot Cube Orange+, ArduPilot | Selected, integration in Phase 6 |
| Flight controller (alternative) | CUAV X7+, ArduPilot | Available |
| Bench flight controllers | Zerodrag Strix H7, DakeFPV H743 | Available for early MAVLink link tests |
| IMU for VIO | Dedicated IMU or flight-controller IMU via MAVLink | Decision in Phase 5 |

### 2.1 Hardware still required

| Item | Why it's needed | Needed by |
|---|---|---|
| **Production camera and lens** (not needed for development). Chosen before Phase 7 against the operating envelope (Module H). Candidate range 2.8–3.5 mm is an estimate, to be confirmed by Step 0 and the envelope script. See §5B for requirements | Navigation footprint and blur limits at the real operating altitudes | Pre-Phase 7 gate. Not blocking Phase 2 |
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

Phase 2 now means: calibrate the active camera in its **development configuration** (IMX477 + 35 mm, mode 2). Pass criteria apply to that configuration. Result: a bench-verified profile only.

| # | Task | Status |
|---|---|---|
| 2.0 | Step 0: operating envelope answered; calculated VPS band and blur limits for 2.8, 4, 6, 12 and 35 mm | ✅ Done 20 Nov 2026 (Master Guide, Module H) |
| 2.1 | Identify the lens: focal length, aperture, mount, focus and aperture rings | ✅ Arducam 35 mm F1.6 (mount, image format, ring details: step 3) |
| 2.2 | Footprint check: footprint width = AGL × 5.95 mm / focal length | ❌ **Failed at 100–120 m AGL** (35 mm: ~17–20 m; 200 m needs ~1,176 m AGL). Final suitability decided by the envelope and camera profile |
| 2.3 | Record the CSI connector label | ✅ **CAM0** (printed label, 20 Nov 2026). Matches software evidence: live camera on I²C mux channel 0 (DT node `rbpcv3_imx477_a`); channel 1 empty |
| 2.11 | Dark-frame check, lens capped, mode 2: hot and stuck pixels | ✅ **Done** (20 Nov 2026): 0 hot, 0 cold, 0 stuck above threshold at 5 settings. See §5C |
| 2.1a | Remaining lens details (mount, image format, rings, lock screws, spacer ring) | Not recorded. Not needed for the development camera; verified from images in Step 4 instead |
| 2.4 | Clean the lens; set the aperture to F4 | ✅ Done 20 Nov 2026 |
| 2.5 | Verify exposure and gain in mode 2 (gain well below maximum) | ⏳ Step 4 |
| 2.6 | Focus at 3.00 m bench distance (approved); rings taped (no lock screws) | ✅ Set to 3 m mark; focus and aperture rings taped (confirmed 20 Nov 2026) |
| 2.7 | Calibration target sized for ~10° FOV (board, square size, dictionary, working distance) | ⏳ Step 5 |
| 2.T | Tooling: capture script, ChArUco calibration (standard + rational), validation, straight-line check, corner map, YAML output, envelope script | ⏳ Step 6 |
| 2.8 | Capture calibration images, mode 2, covering the full image | ⏳ Step 7 |
| 2.9 | Compute intrinsics; report reprojection error and focal-length uncertainty | ⏳ Step 7 |
| 2.10 | Validate on held-out images | ⏳ Step 7 |
| 2.12 | Record mounting position and orientation | ⏳ Step 7 |
| 2.13 | Save versioned camera profile (bench-verified, calculated envelope) | ⏳ Step 7 |

**Phase 2 status:** deferred (see §5D). Remaining tasks: 2.7–2.10, 2.12, 2.13 for the flight camera, before Phase 5.

**Phase 2 exit criteria:** bench-verified profile for the development configuration: reprojection error low and consistent on held-out images; undistorted straight lines are straight; focal-length uncertainty stated; profile saved with full metadata. Feature tracking, VO, VPS and FC work stay blocked until this passes.

---

## 5D. Phase 2 deferred and Phase 3 started (20 Nov 2026)

**Decision:** full intrinsic calibration of the 35 mm development lens is skipped for now, because the camera may be swapped. Development moves forward on a **nominal** profile.

**Done in Phase 2:**
- Lens identified: Arducam 35 mm F1.6 (HD VIII). Focus scale 0.5, 0.8, 2, 3, ∞ m; aperture ring 1.6–16; no lock screws.
- CSI connector recorded: **CAM0** (matches mux channel 0).
- Dark-frame check: 0 hot, 0 cold, 0 stuck above threshold at five settings (§5C).
- Focus set at the 3 m mark and aperture set to F4. Rings to be taped (no lock screws).
- Nominal profile created: `calib/profiles/imx477_35mm_nominal_f3m_F4/profile.yaml`, approval "calculated, nominal, uncalibrated".

**Gate before Phase 5 (VIO):** full calibration (Phase 2 tasks 2.7–2.10, 2.12, 2.13) of the camera actually flown, with its profile bench-verified and then envelope recomputed. Phases 3 and 4 may run on the nominal profile.

**Rules while uncalibrated:**
- Every result that uses the nominal profile is labelled "uncalibrated".
- No metric accuracy claims (distances, speeds, positions, drift in metres) from uncalibrated results. Relative and qualitative results are fine.
- Every run log records the profile id.

---

## 5F. Phase 3: tracking quality, texture honesty, display decoupling (20 Nov 2026, nominal profile, uncalibrated)

**Thresholds (provisional, to confirm with the test set):**
- Absolute min-eigenvalue gate `MIN_EIG_ABS = 0.004` (normalised `cv2.cornerMinEigenVal`, block 5, half-res). Measured on this camera: lab wall patch max 0.0017; printed page median 0.0008, 26% of pixels above 0.005. The gate sits above the flat-wall maximum.
- Forward-backward error limit 1.0 px. RANSAC homography inlier threshold 3.0 px.
- Health: LOST if fewer than 15 tracks; LOW_TEXTURE if fewer than 60 tracks, or inlier ratio below 0.6, or forward-backward survival below 0.6; otherwise GOOD.

**Fixes from the live run (20 Nov, your --show run):**
- Display blocked capture (502 gaps over 50 ms, max 298 ms). Fixed: capture and tracking run in a worker thread; the display runs on the main thread at ~12 Hz and reads only the latest result. Camera frame drops are counted from timestamps.
- Dots on a blank sheet: the old threshold was relative to the strongest corner in each frame, so it always found something. Fixed by the absolute gate above.

**Measured (headless, 30 s, static camera):**

| Run | Loop fps | Track rate | Frame gaps > 50 ms | Loop gaps > 50 ms | Proc median / p99 | Camera frames missing (est.) |
|---|---|---|---|---|---|---|
| Earlier, half-res, no display | 58.0 | 29.0 Hz | 0 | 0 | 10 / 32 ms | 0 |
| This build, two smoke runs | 58.0 | 29.0 Hz | 0 | 0–1 | 11.6 / 27 ms | 0–2 |

Stage p99 (latest): detect 26 ms (about 6 re-detections per run), forward-backward 21 ms, LK 7 ms, RANSAC 4 ms.

**Record and replay with live digest:** a 5 s clip recorded while the live pass ran on the same frames. Live and replay give the same SHA-256 over 150 tracked frames. This closes the live-vs-replay item for the same code path.

**Encoded recording test:**
- Hardware H.264 encoder: **none on this board** (correction 24 Nov 2026, section 5U). `nvv4l2h264enc` is absent; only the hardware decoder is present.
- x264 (CPU, ultrafast): about 40 fps, about 1.6 cores average, 5.1 MB per 5 s (about 8 Mbit/s). Cannot keep up with 60 fps, and would compete with tracking.
- openh264: about 16 fps, encoder error in the log. Not used.
- Conclusion: encoding is not viable for 60 fps logging on this board without the hardware encoder. Use raw grayscale for short clips until NVMe is installed.

**Absolute capture latency** (unchanged): start-of-frame to buffer push, median 31.95 ms, sd 0.75 ms (element-reported, not yet verified against a physical event). Open, needed before Phase 5.

**Motion caveat:** the inlier ratio and residual are trivially good on a static camera (1.0 and 0.05 px). They only become meaningful with motion. The test set below includes motion.

**Test set (30 s each, to be run by the user):**

| Label | Scene | Motion |
|---|---|---|
| page slow | printed page on the wall, 3 m | slow, gentle sideways move |
| page fast | same | quick pan |
| poly slow | plain white polythene sheet | slow |
| poly fast | same | quick |
| wall slow | blank wall | slow |
| wall fast | same | quick |

Expected: page gives many features, high inlier ratio, GOOD most of the time. Polythene and wall give few features and LOW_TEXTURE, not fake tracks. Table printed by `scripts/texture_table.py`.

**Open items:**
1. Test set (user, physical).
2. Live view with `--show` after the test set.
3. Processing p99 of about 27–32 ms: within the 33 ms budget but not "well under". Detection is the largest stage.
4. Absolute capture latency (open, before Phase 5).
5. Hardware encoder and NVMe: not installed.

**Tools:** `src/vnav_tracker.py`, `src/vnav_capture.py`, `src/vnav_logging.py`, `scripts/track_view.py`, `scripts/record_clip.py`, `scripts/replay_clip.py`, `scripts/texture_table.py`.

---

## 5G. Phase 3 status, test set, logging plan (20 Nov 2026)

**Test set: not recorded.** The six runs (page/poly/wall, slow/fast) left no folder, frame log or summary in `~/vnav/logs/` after 15:31. The last run that reached this machine is 20261120_152923 (smoke). The table is therefore not available. To repeat: `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "<label>"`, one run per label.

**Encoder: none on this module (confirmed 24 Nov 2026, section 5U).** Local check: `nvv4l2h264enc` is absent, and the Nvidia plugin set has only the hardware decoder (`nvv4l2decoder`). Third-party sources agree (RidgeRun; jetson-ffmpeg FAQ; NVIDIA forum): Orin Nano has no NVENC. The official NVIDIA Orin Nano datasheet was not reachable from this session, so this is recorded as *consistent with sources, official datasheet check open*.

**Logging options (measured on the 300-frame clip):**

| Option | Rate | CPU | Notes |
|---|---|---|---|
| Raw gray 960×540 @ 30 Hz | 15.55 MB/s (56 GB/h) | ~0 | Exact replay. Needs NVMe |
| Raw gray 1920×1080 @ 60 Hz | 124 MB/s (447 GB/h) | ~0 | Too large even for NVMe over a long run |
| zlib level 1 on 960×540 | 6.4 MB/s, 2.4:1 | 33% of one core | Lossless, cheap, saves 60% |
| x264 ultrafast on 960×540, 30 Hz | 2.1 Mbit/s | 239% of one core | Not viable with tracking (6 cores total) |

**Proposal:** log raw grayscale at the tracking resolution and rate (960×540 at 30 Hz, 15.5 MB/s) to NVMe. It needs no CPU, it is lossless, and replay is exact. Add zlib level 1 only if NVMe capacity becomes the constraint. Until NVMe is installed, keep clips short under the guard.

**Phase 3 pass criteria (Master Guide):**

| Criterion | Status |
|---|---|
| Stable tracking on recorded data | ✅ replay deterministic; live equals replay (SHA-256) |
| Stable tracking on live scenes | ⚠️ static page GOOD; moving-scene test set **not recorded** |
| Capture-to-processing latency measured and recorded | ⚠️ start-of-frame to push 31.95 ms (element-reported, not verified physically); end-of-frame correction open (before Phase 5) |
| Logging runs without frame drops | ❌ not yet. Smoke runs estimated 0–2 missing frames per run; need a longer run with zero drops, on NVMe |
| Work items from the Master Guide Phase 3 list | Done: capture, grayscale, tracking, outlier rejection, live view. Missing: NVMe logging design (proposal only), power-supply record |

**Phase 3 is not passed. Phase 4 cannot start yet.** Remaining for the pass:
1. Test set recorded (six runs).
2. Live `--show` run confirmed on the desktop.
3. A logging run of at least 5 minutes at 30 Hz with zero dropped frames, on NVMe.
4. NVMe installed and logging to it.
5. Power-supply details for the Jetson recorded (voltage, source, rating).

---

## 5H. Test-set review, fixes and logging pass (20 Nov 2026, nominal profile, uncalibrated)

**Test set (valid runs, all 30 s, scale 0.5):**

| Run | Flag GOOD | LOW_TEXTURE | LOST | Notes |
|---|---|---|---|---|
| page slow (headless) | 99.5% | 0.5% | 0% | page in view |
| page fast (headless) | 78% | 20% | 2% | page in view |
| poly slow (headless) | 46% | 16% | 37% | **page in view, not polythene** |
| page slow (--show) | 78% | 12% | 10% | page in view |
| poly fast (--show) | 82% | 15% | 2% | **page in view, not polythene** |
| wall slow (--show) | 71% | 12% | 17% | **page in view, not the wall** |
| wall fast (--show) | 59% | 16% | 25% | **page in view, not the wall** |
| page show (--show) | 71% | 17% | 12% | page in view |

**The blank-surface runs were not blank.** Stills from wall slow, poly slow and poly fast show the printed page in frame. Features sit on the page text, not on the wall or the polythene. The wall and polythene results are therefore invalid, and they were not evidence of fake tracks. The page must be removed from the camera's view for those tests.

**Threshold scale (item 1):** the eigenvalue scale changes only modestly with image scale. On a flat wall patch the maximum goes from 1.2e-3 at full resolution to 1.7e-3 at half. The 0.004 gate still sits above the flat-wall maximum at half resolution. Recomputing at half resolution does not change it.

**Caveat found:** the gate is not contrast-invariant. Pure white noise with a standard deviation of 16 grey levels passes it (about 11,000 pixels), while noise at 8 levels or less does not. Real sensor noise at high gain is probably below that level, but the defocus test (below) is the check.

**Lifetime "median 1" (item 4):** no calculation error. The median is taken over tracks that have already died. New weak features die within one or two steps, so the median is biased toward short lives. Now reported: 80% of finished tracks end within two steps, and tracks still alive at the end have a median age of 386 steps (about 13 s). Known-motion test (image shifted by 0.7 px per frame): alive tracks reach an age of 60 steps, finished median 11.

**Re-detection churn:** during motion, the track count falls from 300 to about 120 within about 10 steps, so re-detection runs in 35–55% of steps. On the nearly still clip it runs in 1%.

**Processing p99 (item 5), proposed fix, not yet applied:**
- Eigenvalue map is the largest cost: `cornerMinEigenVal` takes about 10 ms per frame at 960×540.
- Lower re-detection threshold from 120 to 60 tracks. On the clip: p99 from 18 ms to 8 ms, re-detection from 1% to 1%, median tracks from 153 to 94 (still GOOD).
- Replace the eigenvalue map with a box-filtered structure tensor. Estimated 4 ms; to be measured before adoption. It needs the threshold re-measured because the normalisation changes.

**Frames missing with --show (item 7):** 7–10 with the display, against 0–1 headless. Cause: the 4-frame capture buffer was too small. Display drawing and the GUI compete with the capture for CPU. Fixes applied: capture buffer 4 → 8 frames (about 133 ms of headroom), and display at half size, about 8 Hz. Headless regression after the change: 0 missing, 29 Hz, 0 gaps over 50 ms. **The --show run needs repeating to confirm.**

**Logging pass (provisional Phase 3 pass):**

| Setting | Value |
|---|---|
| Duration | 180.1 s |
| Format | raw grayscale, 960×540, 30 Hz (every second frame) |
| Frames logged | 5,372 (29.82 Hz). File size 2,784,844,800 bytes = 5,372 × 518,400 exactly |
| Logger drops | **0** (write queue peaked at 88 of 256) |
| Camera frames missing (estimated from timestamps) | **2 of 10,744** |
| Camera gaps over 50 ms | 0 |
| Frame interval | median 16.60 ms, sd 1.17 ms |
| Storage | system SD/eMMC. Sustained direct write measured at 30 MB/s (needs 15.5), so about 1.9× headroom. NVMe not installed |

The first two attempts failed: 153 camera frames missing and 28 logger drops with a 64-frame queue. A run with no disk writes had 1 missing frame, so the disk writes caused the drops. Larger queue (256) and chunked writes (8 frames) fixed it.

**Strict status:** the logging criterion is "zero dropped frames". Logger drops are zero. Two camera frames are estimated missing, so this is not strictly met. Repeat on NVMe.

**Power supply:** the entry sent with this review was a template with no measured values (`19 V, 2.37 A, kit adapter / will provide later`). Recorded as **not yet confirmed**. The actual voltage, current and source are needed from the label or the supply.

**Phase 3 status:** pass pending operator batch (see §5J). Phase 4 started in parallel, as recorded in §5J.

---

## 5I. Phase 3 rules (20 Nov 2026)

- **Logging pass is provisional on the system disk** (SD/eMMC, sustained 30 MB/s). It must be **repeated on NVMe when installed**. It does **not** block Phase 4.
- **Re-detection threshold lowered from 120 to 60 tracks** (p99 fix, item 1). Headless regression: processing p99 16.9 ms (was 27–36 ms), 5 re-detections per 30 s, 0 gaps over 50 ms, median tracks 74. Margin to the GOOD minimum (60) is now smaller, so watch LOW_TEXTURE counts in the test set.
- **Structure-tensor replacement for the eigenvalue map:** not applied yet (waiting for approval).

---

## 5J. Operator batch and autonomous work (20 Nov 2026)

**Pending, operator batch (one session, about 15 minutes):**
- wall slow, wall fast (page removed from view, camera on plain wall, check frame first)
- poly slow, poly fast (polythene, page removed from view)
- paper defocus (white paper 2–5 cm in front of lens, fully defocused)
- page show fixed (`--show`, page in view)
- power-supply label (read the adapter label "OUTPUT … V … A" and record it)

**Deviation recorded:** Phase 4 work starts now, in parallel with the pending operator batch. Phase 3 stays **"pass pending operator batch"**. This is not a pass. Phase 4 work on synthetic and static data does not change the Phase 3 gate for flight data.

**Logging rule:** the logging pass is provisional on the system disk and must be repeated on NVMe when installed. It doesn't block Phase 4.

---

## 5K. Autonomous work: texture honesty, tracking accuracy, Phase 4 (20 Nov 2026)

Labels on every result: **uncalibrated, nominal profile, SYNTHETIC or STATIC (not real motion)**. Results: `logs/synth_results.json`, `logs/phase4_results.json`. Tools: `scripts/synth_tests.py`, `scripts/phase4_eval.py`, `scripts/vo_baseline.py`.

**Problems found and fixed (all verified by replay or regression):**
1. **Detection cap:** the strongest 3,000 candidates clustered on dense text, leaving ~31 spaced points. Fixed by vectorised detection: strongest pixel per 12×12 cell, then strongest cells (spacing ≥ 12 px).
2. **Re-detection at 60 tracks:** churn during motion, and the pool sat near the GOOD minimum. Default raised to **120**. Live page: 96% GOOD, minimum 120, processing p99 32.7 ms.
3. **Drift under rotation:** long tracks accumulate error. At 2°/step the median error was 1.7 px, with 44 steps above 2 px, all flagged GOOD. Fixed with a **per-track age limit of 8–15 steps** (staggered so retirements don't empty the pool). Median error falls to 0.44 px, with no failing steps.
4. **Noise flagged GOOD:** new noise (std 16) gave ~3% GOOD. Fixed by counting **persistent tracks** (surviving ≥ 3 steps) for the flag. New noise now gives 0% GOOD.
5. **Lifetime "median 1":** not a calculation error. It is a selection bias: the median is over tracks that already died. Reported now with alive-track ages.
6. **Display frame drops with --show:** 4-frame capture buffer too small. Now 8, with the display at half size and ~8 Hz.
7. **Wall and polythene runs:** the printed page was in view in those runs, so they were not blank-surface tests (operator batch).

**Texture honesty (synthetic, static):**

| Image | Features (median) | Flags |
|---|---|---|
| Uniform 128 | 0 | LOST |
| Noise std 1–8, new each frame | 0 | LOST |
| Noise std 16, new each frame | 300 (raw) | 0% GOOD, 80% LOST, 20% LOW |
| Noise std 16, static pattern | 223 | 90% GOOD (fixed texture, trackable) |
| Page blurred σ 2–16 px (defocus) | 0 | LOST |
| Page contrast ×1.0 / ×0.5 | 257 | 85% GOOD (15% = 3-step warm-up) |
| Page contrast ×0.25 / ×0.1 | 0 | LOST |
| Blank-wall simulation (×0.1 contrast + noise) | 0 | LOST |

**Tracking accuracy under known synthetic motion (error vs ground truth, 60 steps):**

| Motion | Error median / p90 (px) | Failing steps (unflagged) |
|---|---|---|
| Translate 1, 3, 6 px/step | 0.001 / ≤ 0.005 | 0 |
| Rotate 0.5°/step | 0.12 / 0.31 | 0 |
| Rotate 2°/step | 0.44 / 1.23 | 0 |
| Scale +1%/step, −1%/step | 0.12 / 0.30; 0.18 / 0.51 | 0 |
| Combined (rot 1°, scale +1%, shift 2 px) | 0.23 / 0.65 | 0 |

**Relative motion and drift (per step, vs ground truth, 40–60 steps):** rotation error ≤ 0.004°, scale error ≤ 0.003%, translation error ≤ 0.03 px. Drift after the sequence 0.001–0.52 px, i.e. ≤ 0.15 % of path. These are noise-free synthetic transforms on a static page; real motion will be worse.

**Failure detection (Phase 4 criterion "tracking failures always flagged"):**
- Blur ramp from step 20 (σ up to 9.5 px): 6 track-failing steps, **all flagged** (not GOOD).
- Brightness jump ×1.6: no failures, no false alarms beyond the warm-up.
- Rotation 2°/step: 1 track-failing step **flagged GOOD**. Not caught.
- **Known limit, occlusion:** a black rectangle fixed in the image (steps 15–24) creates 11–21 fake tracks (5–8% of tracks, error > 2 px). RANSAC rejects them from the motion estimate, so the motion estimate is unaffected (error ~0.1 px). **All those steps are flagged GOOD.** The inlier ratio stays at ~0.97 against 1.0 on clean data, and the live page's 5th percentile is already 0.79, so no threshold separates this case. Open: a contamination check (for example, fraction of RANSAC outliers over time) needs real data to set.

**Scale ambiguity:** the same 3 px per step means 0.8, 1.6 and 3.2 m/s at 50, 100 and 200 m AGL. Pixels per second alone cannot give metres. A 1% per step zoom is either altitude change or lens zoom; the monocular image cannot tell which. The synthetic scale estimate is 1.01001 against 1.01000.

**Replay:** every synthetic dataset replays bit-identically (SHA-256). The static clip (142754) replays identically (`118ac47e…`).

**Thresholds (adjusted from data, provisional until real motion):**
- GOOD: ≥ 60 **persistent** tracks, inlier ratio ≥ 0.6, forward-backward survival ≥ 0.6. Live page: no GOOD frame fell below any of these. Persistent count ≥ 100 on most frames.
- LOST: < 15 persistent tracks. LOW_TEXTURE: in between, or quality checks fail.
- Absolute gate 0.004: unchanged. It separates flat wall (max 0.0017 at half resolution) from page text. Noise above std ~12 passes it, which is why the persistence rule is needed.

**Processing (live page, 30 s, default settings):** p50 12.8 ms, **p99 33.0 ms**. Detection (eigenvalue map ~10 ms) is the tail. Structure-tensor replacement (~4 ms estimated) is still pending approval. Without it, p99 is at the 33 ms budget, not well under.

**Phase 4 status (Master Guide criteria):**

| Criterion | Status |
|---|---|
| Repeatable drift numbers on known paths | ✅ synthetic known paths (repeatable, replay identical). ⏳ real known path pending operator batch |
| Tracking failures always flagged | ⚠️ blur, exposure and translation faults flagged. **Occlusion contamination and one rotation step not flagged.** Partial |
| Relative motion, scale ambiguity, record/replay | ✅ demonstrated on synthetic and static data |
| Drift-baseline tool ready for real data | ✅ `scripts/vo_baseline.py` (reports pixel path; metres only after calibration and an external reference) |

**Phase 4 is not passed.** Its real-motion criteria need the operator batch (real known paths) and a decision on the contamination check.

---

## 5L. Static and consistency checks, detection experiment, calibration tooling, geodesy, Phase 5 note (20 Nov 2026)

**Operator checklist (waits for one session, about 15 minutes). Keep this list current.**
1. **Wall slow**: page removed from view, plain wall in view (check frame first). `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "wall slow"`. Move slowly.
2. **Wall fast**: same setup. `--label "wall fast"`. Quick pan.
3. **Polythene slow**: polythene in view, page out of view. `--label "poly slow"`.
4. **Polythene fast**: same. `--label "poly fast"`. Quick pan.
5. **Paper defocus**: white paper 2–5 cm in front of the lens. Don't touch focus. `--label "paper defocus"`. Expect LOST almost always.
6. **Page show fixed**: page in view. `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --show --label "page show fixed"`. Expect about 29 Hz, 0–1 frames missing.
7. **Live LOW bursts check**: after run 6, check the stills of the LOW_TEXTURE steps with many removed tracks (the 1.5 px consistency check; see §5L). Tell me whether the stills look like real motion or noise.
8. **Slide test (known path)**: tape 1.00 m on the floor parallel to the page. `python3 -I scripts/record_clip.py --seconds 5` while sliding the camera exactly 1.00 m in about 4 s. Tell me the start time. Needs about 620 MB of our cap; I'll clear space first.
9. **Power supply**: read the adapter label `OUTPUT … V … A` and send it as printed.
10. **Decision (no hardware)**: occlusion fake tracks at 1.5 px (14 events remain) versus live GOOD at 1.0 px (80%). Tell me which you prefer, or a different check.

**Static-in-image and consistency checks (tracker, §5L):**
- Static check: tracks moving less than 0.5 px over 2 steps while the dominant motion is at least 1.5 px are removed. It did not catch the occlusion: the fake tracks there slide along the occluder edge (4–9 px per 2 steps), so they are not static. It does catch a fixed textured patch (51 removed, 1 bad event left).
- Consistency check: tracks that disagree with the frame's similarity motion by more than the threshold are removed.
  - 2.0 px: occlusion bad-track events about 130 (not removed).
  - 1.5 px (default): 14 events; live page GOOD 96%.
  - 1.0 px: 1 event; live page GOOD 80% (LOW 17%): breaks the live-page rule.
- Contamination flag: LOW_TEXTURE when at least 3% of tracks and at least 5 are removed.
- Clean synthetic datasets: no new removals at 1.5 px. Blur and exposure datasets unchanged.
- Known limit: no single threshold meets both the occlusion case and the live page. Decision above.

**Static mask in the profile format:** `static_mask.polygons_full_res_px` (full-sensor pixels). Empty for the bench nominal profile. Tested: no features are detected inside a masked region.

**Structure-tensor detection experiment: rejected.** The hand-built min-eigenvalue map matches OpenCV's `cornerMinEigenVal` exactly, up to a constant factor (3.845 × 10⁻⁸), so the threshold would not change. But it is slower: 15.6 ms against 9.8 ms. It fails the rule (p99 below 25 ms and a clear drop), so it was not kept. Nothing to revert: the tracker still uses `cornerMinEigenVal`.

**Processing, live page with final configuration:** p50 13 ms, p99 31 ms (over 30 s, one run). A quadratic set rebuild in the removal step was found and fixed. Target below 25 ms not met.

**Unit tests: 32, all passing** (`python3 -I -m unittest discover -s tests -t .`, stdlib only). Covering: tracker (flags, uniform, static texture, translation accuracy, age bound, static mask, fixed patch, digest), profile loader (ID check, mask scaling), WGS84/ENU library (round trip 0.1 mm, reference magnitudes, orthonormal), calibration (board geometry and exact PNG size, detection vs ground truth, pipeline on synthetic renders, envelope formulas, criteria logic).

**WGS84 ↔ ENU library: `src/vnav_geo.py`.** One conversion path (Master Guide 3.3). Round trip 0.1 mm over 500 random points and 20 km of ENU. First-order approximation tests agree to a few metres at 55 km. `pyproj` not installed, so no third-party check.

**Calibration tooling (camera-agnostic; synthetic test only):**
- `src/vnav_calib.py`: ChArUco board 7×5 squares, 50 mm squares, 37 mm markers, DICT_4X4_50 (24 inner corners). Printable PNG at exact scale (300 dpi: 370 × 270 mm with 10 mm margin). Detection, standard vs rational fit, held-out check, straight-line check, corner coverage map, versioned YAML, envelope, pipeline.
- `scripts/calib_synth_run.py` on 40 synthetic views with known intrinsics (f = 900 px, k1 = −0.28): detection 100%; focal length −0.35%; fit RMS 0.33 px; held-out RMS 0.32 px; **principal point x +3.3 px (weakest result)**; rational model focal error −0.13%.
- The file path (PNG session + index) works on 30 synthetic views: focal length +0.9% (scatter of about ±1% with view count).
- Renderer convention: measured an offset of about +0.33 px between detected corners and the true projection. Corrected with a documented −0.35 px image shift in the renderer only. The detector's floor is about 0.4 px RMS at this board size.
- `scripts/make_profile.py` (envelope script): refuses bench-verified unless the criteria pass, refuses flight-verified (needs flight data), and marks synthetic profiles.
- Proposed bench criteria (to confirm on the real camera): fit RMS ≤ 0.5 px, held-out RMS ≤ 0.7 px with at least 10 held-out views, straight lines improved.
- `scripts/calib_capture.py` and `scripts/calib_run.py`: written, **not run** (need camera and the printed board). Operator step.
- Board for Step 5 (proposed): 7 × 5 squares, 50 mm, 37 mm markers, DICT_4X4_50, printed at 100 %. Board 350 × 250 mm. Fits the 510 × 287 mm frame at 3 m. Verify the scale with a ruler before use.

**Phase 5 research note: `docs/phase5_decision_note.md` (commit 4be759d).** Verified, partial and open items labelled, sources cited. Summary:
- OpenVINS ROS 2 launch: verified (official tutorial). Rolling-shutter support upstream: not confirmed. Ubuntu 24.04 / ROS 2 Jazzy: open.
- JetPack 7.2.1 / Ubuntu 24.04: partial (NVIDIA notes). ROS 2 Jazzy recommended: partial (NVIDIA forum).
- Cube Orange+ IMU over MAVLink: forum reports of about 40 Hz (SR2 raw sensors), and PX4 near 50 Hz. Too low for typical VIO, and the forum figures are unverified.
- Recommendation, provisional: measure both sources in Phase 5 before deciding. A dedicated IMU read on the Jetson is the likely choice if the FC path stays below the needed rate. No part is recommended until its datasheet is checked.

**Structure of the autonomous work: all commits in this round:** `fd8f3ed`, `c2aac01`, `4da20b1`, `221af13`, `8a3663a`, `14fdb84`, `383830a`, `6d3fee3`, `4d445a0`, `4be759d`, `fae2890`.

---

## 5M. Decisions, procurement, printable board (20 Nov 2026)

**Decisions (from the operator):**
- **Consistency threshold 1.5 px kept.** RANSAC protects the motion estimate. The remaining gap (flags on occlusion contamination) is a **known limit**. Known airframe parts will use the static mask, and thresholds will be re-tuned on real flight data in Phase 7.
- **Processing p99 ~31 ms accepted for this tool.** The Phase 3–4 Python tracker is a test and pipeline tool. In Phase 5, OpenVINS does its own tracking, so tracker speed will not gate Phase 5. Stop optimising it unless something breaks.

**Printable ChArUco board (done):** `calib/board/charuco_7x5_50mm_A3.pdf` (A3 landscape, 420 × 297 mm), with a 100 mm check line, printing and mounting instructions (`calib/board/PRINTING.md`), and the generator `scripts/make_board_pdf.py`. Scale verified on the rendered PDF with Ghostscript at 300 dpi: 50 mm square measures 49.95 mm; check line measures 100.6 mm (0.6 mm longer, from the line's end caps). Still to do: print on A3 and check the scale with a ruler (operator).

**Procurement list: `docs/procurement.md`.** Research only. Verified / partial / open labels on every value. Key findings:
- **Every global-shutter Jetson driver found targets JetPack 6, not JetPack 7.2.1.** Driver proof for 7.2.1 is the long-lead risk for the production camera.
- The Arducam xISP AR0234 works only on **CAM1** on Orin Nano. Our IMX477 is on CAM0 (verified label), so a port move would be needed.
- No 6 mm **M12** lens was found. The 6 mm lenses found are CS-mount.
- NVMe carrier slot: M.2 Key-M 2280, PCIe 3.0 x4 (verified, NVIDIA hardware spec page).
- Rangefinder TF-Luna type number conflicts between ArduPilot's wiki and Benewake's guide. Check on the installed firmware.
- No India availability or price confirmed for any item.

**Phase 5 research note:** `docs/phase5_decision_note.md` (unchanged). Procurement adds the IMU candidates and the Cube Orange+ verification steps.

**Operator checklist (one session, about 15 minutes). Items 1–9 and 11. Item 10 decided.**
1. **Wall slow**: page removed from view, plain wall in view (check the preview first). `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "wall slow"`. Move slowly.
2. **Wall fast**: same setup. `--label "wall fast"`. Quick pan.
3. **Polythene slow**: polythene in view, page out of view. `--label "poly slow"`.
4. **Polythene fast**: same. `--label "poly fast"`. Quick pan.
5. **Paper defocus**: white paper 2–5 cm in front of the lens. Don't touch the focus ring. `--label "paper defocus"`. Expect LOST almost always.
6. **Page show fixed**: page in view. `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --show --label "page show fixed"`. Expect about 29 Hz and 0–1 frames missing.
7. **Live LOW bursts check**: after run 6, look at the stills of LOW_TEXTURE steps with many removed tracks. Tell me whether they look like real motion or noise.
8. **Slide test (known path)**: tape 1.00 m on the floor, parallel to the page. `python3 -I scripts/record_clip.py --seconds 5`, sliding the camera exactly 1.00 m in about 4 s. Tell me the start time. Needs about 620 MB of our cap (I'll clear space first).
9. **Power supply**: read the adapter label `OUTPUT … V … A` and send it as printed.
10. ~~Consistency threshold decision~~: **decided, 1.5 px** (see above).
11. **Calibration (later, with the printed board)**: print `calib/board/charuco_7x5_50mm_A3.pdf` at 100 %, check the 100 mm line and one 50 mm square with a ruler, mount on rigid flat backing. Then `scripts/calib_capture.py` (about 40 views, the board covering the frame), then `scripts/calib_run.py <session_dir>`.

**Known limits (recorded):**
- The static and consistency checks do not separate occlusion fake tracks from live-page transients. Consistency at 1.5 px leaves 14 bad-track events in 8 occlusion steps, which are flagged GOOD. RANSAC protects the motion estimate. Re-tune on flight data in Phase 7.
- Tracker processing p99 ~31 ms. Accepted for the Phase 3–4 tool. OpenVINS replaces it in Phase 5.
- Calibration principal point on synthetic renders: +3.3 px in x. Focal length scatter about ±1% with view count. Re-check on the real board.

---

## 5N. Integration build: Step 1 plan written, waiting for approval (20 Nov 2026)

**Deliberate deviation from the phase order (recorded, per operator):** the complete system (modules A–H) is built now and tested in replay and simulation, camera-agnostic. Real hardware (camera, IMU, rangefinder, GPS) plugs in via profiles and config with recalibration only, no code change. Pending operator checks and calibration stay on the list and do not block building. Phase 3 stays "pass pending operator batch". Phases 5–13 proceed in software only.

**Safety gates (unchanged):**
1. Nothing is sent to a real flight controller. ArduPilot SITL only. Bench (props off) needs separate approval.
2. No flight use until the Master Guide validation phases pass.
3. Simulation, synthetic, replay and public-data results are labelled as such.

**Step 1 status:** `docs/integration_plan.md` written (modules A–H, data flow, interfaces, test sources, install proposal, dataset licences). **Waiting for "approved".** No installs have been made.

Read-only check on this Jetson: pymavlink not installed; no ArduPilot SITL on PATH; NumPy, SciPy, OpenCV (GStreamer), PyYAML, PIL, PyGObject present. Disk: 16 GB free on the system disk.

**Licence status for test data (not yet confirmed from primary pages):** EuRoC and TUM VI licences open. UAV-VisLoc is non-commercial (research only). Sentinel-2 is free with attribution but 10 m (too coarse for VPS). EOX Cloudless terms changed (non-commercial CC BY-NC-SA; commercial needs licence).

---

## 5A. Decisions (20 Nov 2026)

| # | Decision |
|---|---|
| 1 | The drone carries **one** navigation camera. Only one camera profile is active at a time. |
| 2 | Development camera: IMX477 + Arducam 35 mm F1.6 (only camera in stock). Used through Phase 6 for code, calibration tools and recording. A production camera may replace it later. |
| 3 | Footprint check 2.2 is recorded as **failed at 100–120 m AGL**. Final suitability is decided by the operating envelope (Step 0) and the camera profile. The 35 mm lens needs about 1,180 m AGL for a 200 m footprint. |
| 4 | Phase 2 = calibrate the active camera in the 35 mm development configuration. Pass criteria apply to it. Result is bench-verified only. |
| 5 | Phase 5 VIO results with the 35 mm lens are **code and pipeline tests only**. |
| 6 | **Pre-Phase 7 gate:** before any recording flight, the flight camera is chosen, its profile is bench-verified, fully recalibrated (intrinsics, camera–IMU, mounting), and its envelope covers the operating envelope. See Master Guide, "Gate before Phase 7". |
| 7 | All code reads the active camera profile. No camera, lens, resolution or mode is hardcoded. Changing camera = new profile + recalibration. |
| 8 | Takeoff, landing and low altitude use VIO + rangefinder + known start point, **not** VPS. |
| 9 | Knowledge Base is not edited. Entries (lens, camera profile) are proposed after verification and written only after the user approves. |
| 10 | Altitude per mission is set by the operator within the company's approvals and the approved camera envelope. Altitude legality is not re-assessed in this project. |

---

## 5B. Production camera requirements (derived, to confirm with Step 0)

| Requirement | Basis |
|---|---|
| Footprint ≥ 200 m wide at planned cruise AGL | VPS matching (Module D) |
| VPS upper altitude GSD ≤ map resolution (0.5–1 m/px) at cruise | Module H formulas |
| Blur ≤ 1 px at planned speed and flight exposure cap | Module H |
| Frame rate ≥ 30 fps at a usable resolution, with raw or reduced grayscale output | Pipeline budget (Module C, latency budget) |
| Manual exposure with a short flight cap (target ≤ 2–4 ms in daylight) | Motion blur, rolling-shutter effects |
| Lockable focus and aperture; manual or locked white balance | Calibration validity (Module B) |
| Timestamps: CLOCK_MONOTONIC; end of frame, or documented convention with correction | Time base (Section 3.4) |
| Low-distortion rectilinear lens (not fisheye); CS or C mount; ≥ 1/2.3" image circle | Calibration and footprint geometry |
| Rigid, vibration-isolated mount on the airframe | Rolling shutter and blur |
| Every spec value verified on the vendor datasheet; nothing assumed | Project rule (CLAUDE.md) |
| Driver/interface verified on JetPack 7.2.1 before any install (none without approval) | Configuration lock |

---

## 5C. Dark-frame check, Step 2 (20 Nov 2026)

Lens capped. Mode 2 (1920×1080), V4L2 RG10 raw, `bypass_mode=0` (same path as the Knowledge Base §9 raw check). 60 frames per setting, first 5 skipped. Script: `scripts/dark_frame_check.py`. Evidence: `logs/darkframe_20261120/` (raw files and `darkframe_summary.json`, not committed).

| Exposure | Gain (V4L2) | Black level | Temporal noise (sd, median) | Threshold | Hot | Cold | Stuck |
|---|---|---|---|---|---|---|---|
| 1 ms | 16 (1×) | 64 DN | 0.33–0.43 DN | 3 DN | 0 | 0 | 0 |
| 4 ms | 16 (1×) | 64 DN | 0.33–0.43 DN | 3 DN | 0 | 0 | 0 |
| 16 ms | 16 (1×) | 64 DN | 0.35–0.43 DN | 3 DN | 0 | 0 | 0 |
| 16 ms | 128 (8×) | 64 DN | 0.79–0.97 DN | 3.9–4.9 DN | 0 | 0 | 0 |
| 16 ms | 357 (max, ~22×) | 64 DN | 1.54–1.96 DN | 7.7–9.8 DN | 0 | 0 | 0 |

Findings:
- **No hot, cold or stuck pixels** above threshold at any setting. Nothing persists across settings.
- Detection limit: a defect smaller than about 3 DN at low gain (≈ 8 DN at maximum gain) would not be seen. Defects that small are unlikely to matter for VPS, but this is a limit, not a clean bill of health.
- Raw data is 10-bit (DN = container ÷ 64). Dark noise is below one DN at 1× gain, so most pixels read the same DN and per-pixel noise can only be estimated coarsely.
- **Open question for Step 6:** `bypass_mode=1` (raw, ISP bypassed) produced no frames within 120 s and was not pursued further. This capture path used the ISP (`bypass_mode=0`), as in the Knowledge Base. Decide in Step 6 which path feeds calibration (Argus or V4L2 raw), and check whether the ISP changes geometry. No change to the configuration lock.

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
| Lens footprint too narrow for VPS matching | **Occurred** with the development lens (35 mm, about 17 m wide at 100 m AGL). Handled by the envelope and camera profile, and by choosing a production lens before Phase 7 |
| Development results may not transfer to the production camera | Recalibrate and re-run envelope and tests on the production profile. Treat Phase 5 VIO results on the 35 mm lens as pipeline tests only |
| One lens cannot cover every altitude | Envelope-based mission check; VPS disabled outside the band, filter coasts on VIO, health shows DEGRADED with reason |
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

**Step 4 (blocked on one decision):** focus distance. See the question in the chat. Recommendation: lock focus at infinity, matching flight, and calibrate with a target at 35 m or more. A bench distance of about 2 m changes the focal length by 1.8% and leaves everything beyond about 2 m out of focus, so it is not valid for flight.

**Then, one step at a time:**
- Step 4: clean, set and lock aperture; set and lock focus (after the decision above). Verify with images that the lens is sharp at the calibration distance and that focus and aperture stay fixed.
- Step 5: calibration target for ~10° FOV (board size depends on the Step 4 distance).
- Step 6: tooling, camera-agnostic, including the envelope script. Decide the calibration capture path (see §5C).
- Step 7: capture, calibrate, validate; first camera profile (bench-verified); propose its Knowledge Base entry.

**Production lens:** open. Candidate research waits until after Phase 2.


**NVMe now urgent.** Disk: 16 GB free before this round, tight. Test raw files deleted after their summaries were kept (3-min logging raw 2.8 GB, 1-min raw 141 MB, dark-frame raws 1.2 GB). NVMe is needed for any logging beyond short tests.


---

## 5P. SITL integration status and MoP (23 Nov 2026, SITL only, nothing sent to hardware)

**MoP v2.0: not on disk.** `docs/Installation_MoP_GPS_Denied_Navigation_v2_0.docx` does not exist; the only MoP file is `docs/Installation_MoP_GPS_Denied_Navigation.docx`, titled "Installation MoP – Initial Version", 19 Nov 2026 (v1.0). Not renamed, not extracted, not reconciled. Waiting for the v2.0 file.

**Done and committed:**
- OV9281 calculated profiles 1.3–6.0 mm; `calib/SIM_PROFILE` = 2.8 mm; `calib/ACTIVE_PROFILE` unchanged (`babcc95`).
- SITL parameter record `docs/sitl_params.md`. `ARMING_SKIPCHK` = 0 (renamed from ARMING_CHECK); arming checks on (`32c0f69`, `b10933a`).
- GPS_INPUT: altitude from baro/AGL, vertical velocity ignored, speed_accuracy = velocity accuracy (bug fixed) (`b10933a`).
- Arm and guided takeoff accepted in SITL with GPS_INPUT as the only position source.

**Not passing:**
- Closed loop: VPS 0/311 accepted; ~225 m PF/EKF error; route not flown. Cause: ~125 m drift during climb with a fixed home point, not yet diagnosed.
- Failsafes (fix removal, forced LOST, stream stop): not run.
- Honest simulation: error model implemented as flags, not validated.
- Gazebo dry-run: not started.

**Next actions:**
1. Diagnose the climb drift (EKF yaw alignment and zero GPS velocity during climb; check ESTIMATOR_STATUS flags).
2. Get the MoP v2.0 file.
3. Then failsafes, honest-simulation tests, and the Gazebo dry-run.

## MoP v2.0 reconciliation (21 Nov 2026)

Source: `docs/Installation_MoP_GPS_Denied_Navigation_v2_0.docx` (Version 2.0, 21 Nov 2026), text in `docs/installation_mop_v2.md`. The MoP is the installation procedure; this document keeps the design. Where they differ, the list below is the record.

Agreed with the MoP: 13-phase plan; OV9281 (SKU B0223, Jetson version) is the navigation camera; IMX477 is the bench camera; Jetvariety driver for L4T 39.2.1 is a **test build** (MoP 1.8): open item and risk, **no driver installed**; 2.8 mm VPS band 146–467 m (0.5 m map); fix-removal 2-sigma ≥ 90 % (MoP 9.2); GPS type 14, delay ≤ 250 ms (MoP 11.4).

Conflicts and decisions for the project lead:
- **C1 Phase 2 held-out threshold.** MoP: reprojection below 0.5 px on held-out images. Our calibration code (`src/vnav_calib.py`) proposes fit ≤ 0.5 px and held-out ≤ 0.7 px. Decision: use 0.5 px (MoP) or keep 0.7 px.
- **C2 Lens focal values.** MoP table: 1.3 mm → f_px 448, 2.2 mm → f_px 723. The MoP's own formula (f_px = f_mm / 0.003) gives 433 and 733. Our profiles follow the formula (1.3 mm: 67.7–216.7 m; 2.2 mm: 114.6–366.7 m). MoP table: 70–224 m and 113–362 m. 2.8, 3.6, 6 and 12 mm agree. Decision: which rule to use. Lens focal lengths must be measured or read from the datasheet before any real profile.
- **C3 Map resolution.** MoP gives a 1 m map column as well as 0.5 m. Our VPS band uses 0.5 m only. Decision: which map resolution to build.
- **C4 Simulation method.** MoP 11.2 starts Gazebo (iris_runway.sdf) and runs `sim_vehicle.py --model JSON --console --map` with MAVProxy. Our SITL runs with built-in physics, headless, no MAVProxy. Gazebo is not started (see the Gazebo dry-run). Decision: whether Gazebo is needed at all.
- **C5 EKF source switch.** MoP 11.4 wants an RC switch (RCx_OPTION = 90, EKF_SOURCE_SET, confirmed in source) for GPS/pipeline switching. Not configured in our SITL. Decision: which RC channel on the real aircraft.
- **C6 Camera SKU.** MoP 1.8: B0223 (Jetson) only; B0224 (Raspberry Pi version) is not supported on the Jetson. Recorded in procurement.

Not in conflict, but to remember: MoP 1.8 says the driver needs written confirmation from Arducam and approval before install.


## 5Q. Part 1-3 status (23 Nov 2026, SITL and simulation only)

- **MoP v2.0**: file found (`Installation_MoP_GPS_Denied_Navigation_v2.0.docx`, Version 2.0, 21 Nov 2026), copied to `..._v2_0.docx`, text extracted to `docs/installation_mop_v2.md`. The v1.0 file is no longer in docs/, so nothing was renamed. Conflicts C1-C6 listed in sections above.
- **Gazebo dry-run**: complete, nothing installed. `docs/gazebo_dry_run.md`. Jetty on noble; 357 packages (-dev pulls the GUI stack); about 136 MB download, about 806 MB installed. Awaiting approval.
- **VIO**: attitude-compensated VIO (`process_attitude`): warp to north-up nadir with attitude, valid-pixel mask, translation by consensus. Unit tests: 4 axis tests pass. Open fault on the real SITL climb (see docs/sitl_params.md).
- **Closed loop**: chain runs from first tick; arm and takeoff work; 10 Hz sender; frame-to-send latency measured. Route not flown: VIO fault above.
- **Failsafes (Part 4)**: not started. Honest simulation (Part 5): not started.
- Unit tests: 59 pass.

Next actions: (1) isolate the north VIO fault on the logged climb (renderer vs truth in the 88-107 s window); (2) fly the nominal route; (3) failsafes; (4) honest simulation.

## MoP v2.0 decisions (23 Nov 2026, operator)

- **C1 Phase 2 pass:** reprojection error below 0.5 px on calibration images AND on held-out images (at least 10 held-out views, straight lines improved). Code: `src/vnav_calib.py` (`passes_bench_criteria`), tests updated.
- **C2 Lens focal lengths:** the MoP values are right. They come from the vendor horizontal FOV: 1.3 mm (110 deg) gives f_px 448.1; 2.2 mm (83 deg) gives f_px 723.4 at 1280 px. The 1.3 mm and 2.2 mm profiles are rebuilt from FOV and note their source. 2.8, 3.6 and 6 mm keep f_mm / 0.003 (agrees with the MoP table).
- **C3 Map resolution:** every profile carries VPS bands for both 0.5 m/px and 1.0 m/px. The map package's real resolution decides at runtime.
- **C4 Simulation paths:** both are kept. The MoP 11.2 Gazebo test uses MAVProxy and iris_runway. The closed loop uses pymavlink.
- **C5 Source switching:** RC switch (RCx_OPTION 90 = EKF_SOURCE_SET, confirmed in source) is configured in SITL during the failsafe and switching tests.
- **C6 Camera SKU:** documentation only. B0223 is the Jetson version; B0224 is not supported on the Jetson.

## 5R. Gazebo install and MoP 11.2 smoke test (23 Nov 2026) - PASS

- OSRF key fingerprint verified (D248 6D2D D83D B692 72AF E988 6717 0598 AF24 9743); source and key added as recorded in docs/gazebo_dry_run.md. Apt update: OSRF index OK; an unrelated Mozilla PPA returned 503 (ignored, no package from it).
- Dry-run re-check with the real configuration: 357 packages, second check empty. Installed exactly that list, no upgrade.
- After install: apt-mark holds unchanged (68 nvidia-l4t/arducam packages still held); kernel 6.8.12-1021-tegra; OpenCV 4.8.0 reports GStreamer YES; mode 2 Argus capture of 60 frames succeeded; free disk 18 GB.
- MAVProxy installed into ~/vnav/.venv. Its dependencies pulled opencv-python 5.1 (shadowing the GStreamer build) and numpy 2.5 (conflicting with system scipy). Removed opencv-python from the venv; numpy pinned to 1.26.4. Unit suite then passes (61 tests).
- ardupilot_gazebo cloned to ~/ardupilot_gazebo (commit f116b03), built with GZ_VERSION=jetty; plugins built (ArduPilotPlugin, CameraZoom, GstCamera, Parachute).
- Smoke test (headless): `gz sim -s -r iris_runway.sdf` (gz-sim 10), `sim_vehicle.py -v ArduCopter -f gazebo-iris --model JSON --no-mavproxy --no-rebuild` (no --console, no --map), same GZ_PARTITION and GZ_IP=127.0.0.1. Arm throttle and takeoff 5 accepted; altitude 5.0 m held for 45 s; arming checks on. Land (mode LAND) and disarm confirmed at 0.0 m.
- MAVProxy issue: `mode GUIDED` through MAVProxy's name mapping was sent as Autotune (ack FAILED). Direct DO_SET_MODE 4 (GUIDED) acknowledged. Use the numeric mode or check mode_mapping before the real test. Open item.
- tegrastats during hover: RAM 3500/7547 MB; CPU 20-40% per core; SoC about 48-49 C; board power about 5.8-6.2 W. Gazebo server about 117% of one core.
- Processes stopped by PID: SITL (sim_vehicle) and gz-sim-main server.
- GUI (for the operator, on the Jetson desktop): `source ~/vnav/sitl/gz_env.sh && gz sim -g` (server must be running with the same GZ_PARTITION).

## 5S. Part 3 VIO fault: findings and fallback (23 Nov 2026, 45-minute limit)

- **Fixed (verified by tests, tests/test_vio_closedloop_path.py):** the pitch and roll signs in the SITL-to-renderer mapping were inverted. Ground-point check: nose-down now moves the point under the image centre forward; right-wing-down moves it right. Yaw mapping was already correct (heading sweep passes at 0, 90, 180, 270 deg).
- **Not the whole fault:** replaying the logged climb with the corrected mapping changes the north sum from +1.1 m to -0.2 m (truth -10.2 m). The VIO still misses north motion on that sequence. Open.
- **Fallback added (labelled):** `src/vnav_vio_model.py` VioErrorModel = SIM truth displacement + 1.5 % scale drift + 1.0 deg heading bias + 0.02 m noise. Selected with `closed_loop.py --vio model`. Every result that uses it is labelled "VIO error model, not image-based VIO". VPS remains image-based (it uses the north-up warped frame).

## 5T. Part 4 nominal route (23 Nov 2026) - partial

Run: `sitl/closed_loop.py --name nominal_model --vio model`. Labels: SITL, SYNTHETIC world, calculated OV9281 2.8 mm profile, **VIO ERROR MODEL (not image-based VIO)**. VPS image-based.
- Route flown: about 1.8 km at about 160 m AGL (1,860 route ticks).
- Landing did not complete within the runner's 90 s limit (vehicle still descending at 62 m); the limit is now 180 s. Not yet re-run.
- EKF3 vs truth (route): median 5.1 m, p95 8.1 m, max 10.0 m.
- PF vs truth (route): median 3.8 m, p95 7.3 m.
- VPS: 198/198 accepted inside the 146-467 m band; 92 attempts outside it (climb and landing).
- Frame-to-send latency: median 84 ms, p95 138 ms, p99 157 ms, max 179 ms (below 250 ms).
- GPS_INPUT rate 10.0 Hz; largest EKF jump 2.3 m per tick.
- GPS1_DELAY_MS set to 85 (measured median 84 ms); read back after restart: 85.0. WP_SPD read back: 1000.0. ARMING_SKIPCHK 0 (checks on).

Not done: failsafes (a) drop 25/50/75 %, (b) forced LOST, (c) stream stop; source switching with RC option 90 (C5); Part 5 honest simulation. Image-based VIO north fault still open (Part 3).


## 5U. Housekeeping, 24 Nov 2026 (Part 1)

**Encoder note (correction).** The Jetson Orin Nano has **no hardware video encoder**. The NVIDIA ffmpeg build lists `h264_nvenc` and `hevc_nvenc` only as compiled-in codec names. Trying them fails with "Cannot load libnvidia-encode.so.1" and "minimum required Nvidia driver for nvenc is 570.0". That message does not mean the hardware exists: the encoder library is not present for this board. No driver change is planned or allowed (configuration lock). Earlier wording in this file that said the encoder was missing "until a driver is installed" is superseded by this section. Video is written with OpenCV's built-in H.264 (avc1); the system ffmpeg has no H.264 or MPEG-4 encoder and no scale filter.

**MAVProxy `mode GUIDED` bug: cause and fix.**
- Symptom: `mode GUIDED` through MAVProxy was sent as mode 15 (AUTOTUNE on a copter; GUIDED on a Plane). Numeric `mode 4` worked.
- Cause: pymavlink's `mavutil.mavfile_state` gives every new system a default vehicle type of `MAV_TYPE_FIXED_WING` (mavutil.py line 151). MAVProxy's active system id stays 0 until its main loop processes a heartbeat, and `--cmd` runs before that. The name lookup then uses the Plane table, where GUIDED = 15. The vehicle's own heartbeat was correct (system 1, type 2, autopilot 3).
- Fix: `scripts/mavproxy_vnav.py` runs MAVProxy unchanged except that the default type is `MAV_TYPE_QUADROTOR`. No venv file is changed. Verified: `mode GUIDED` gives "Got COMMAND_ACK: DO_SET_MODE: ACCEPTED" and "Mode GUIDED".

**Venv protection.** `requirements-lock.txt` (frozen working set, numpy 1.26.4, pymavlink 2.4.50, MAVProxy 1.8.75; OpenCV excluded). `pip-constraints.txt` makes pip refuse opencv-python, opencv-contrib-python and the headless variants (dry run: refused). `tests/test_opencv_build.py` fails if cv2 does not report GStreamer YES or is loaded from the venv.

## 5V. Filter uncertainty check, watchdog and open decisions (25 Nov 2026)

**Filter uncertainty: NOT a pass.** Coverage of the 95 % ellipse (NEES <= 5.99) is 19-63 % on the runs checked so far, against the MoP 9.2 target of 90 %.
- Metric: the old check (error <= 2 x sqrt(trace)) is not a 2-D coverage. Corrected metric: NEES from the full 2x2 covariance (runs from 25 Nov log it).
- Measured causes (from the logged data, not tuned against truth inside the filter):
  1. Start of the route, before any VPS fix: the filter is about 10 m off while its spread is 2-5 m. The VIO error accumulated during the climb is not represented.
  2. After fixes: the posterior spread (about 0.4 m per axis) is smaller than the fitted VPS error (0.64 m per axis, 110 fixes, rms per axis). The filter is overconfident between and after fixes.
- Changes made: per-particle VIO scale and heading hypotheses (optional in the filter; the case runner uses a FIXED prior of 2 % scale and 1.5 deg heading, not the injected error); VPS sigma fixed at 0.9 m per axis from the fit (the old footprint heuristic gave about 7 m, too wide); full covariance logged every tick.
- VPS fit (tune_nominal, 204 accepted fixes): rms 0.83 m (E), 0.93 m (N); inlier count does not predict the error (correlation -0.04). Recorded in scripts/tune_from_logs.py output.
- **GPS_INPUT horizontal accuracy:** ArduPilot 4.7.3 stores it as `state.horizontal_accuracy` (libraries/AP_GPS/AP_GPS_MAV.cpp:102). EKF3 uses it as the horizontal position measurement noise, one value for both axes, floored at `_gpsHorizPosNoise` and capped at 100 m (libraries/AP_NavEKF3/AP_NavEKF3_Measurements.cpp:621-628). We send the 1-sigma of the major axis (sqrt of the largest covariance eigenvalue).
- Velocity accuracy: still the assumed 0.3 m/s (not yet fitted from logs). Open.

**Watchdog and latency.** The 759 ms frame-to-send value in the forced-LOST run was a main-loop stall of 0.77 s at t = 261 s (AGL 41 m, no VPS activity, no events). The sender was not at fault: it kept sending the last state, so the age grew by 100 ms per send until the loop resumed. The cause is not yet established. The runner now writes a stall log (all thread stacks when the loop is silent for 300 ms) and logs garbage-collection pauses above 50 ms (stall_log.jsonl in each run folder). tegrastats is logged in every case folder.

**Open decisions for you (not changed):**
1. FS_EKF_ACTION: kept at 1 (Land). Choice for test flights with a safety pilot: Land, or AltHold (hold position and wait for the pilot). Your decision.
2. Which filter prior to use in the real system: the scale and heading prior values come from the logged VIO error. The real VIO error will differ; the prior must be re-fitted from real flight logs.
3. Velocity accuracy source (assumed 0.3 m/s): fit from logs or measure on real VIO.

## 5W. Old-filter matrix results and two runner defects (25 Nov 2026)

- **Stall cause (evidence: stall_log.jsonl of v3_drop50):** every main-loop stall (300-345 ms, five in that run) had the main thread inside `cv2.imwrite` of a camera frame. The frame dump ran in the tick loop; SD-card writes stalled the loop. Fixed in `sitl/closed_loop_v5.py` by a background frame writer. The v3 and v4 runs had the same defect; their latency maxima are affected by it.
- **v3_drop50 is invalid as evidence:** the stalls made the run miss its route window (timeout at 480 s, route 3677 ticks, 10 of 404 VPS fixes accepted). Re-run as v5_drop50.
- **v3_drop75: filter divergence during landing.** Accurate (0.5-0.9 m) until about 350 s; then coasting below the VPS band with no VIO below 60 m, with the coast spread of 0.02 m per tick. The filter's spread stayed near 1.9 m while the vehicle moved about 290 m; the EKF failsafe fired at 415 s. The coverage number of this run (70.9 %) is meaningless because the error is 447 m at the end. The corrected coast spread (max speed x dt) addresses this gap; re-run as v5_drop75.
- Old-filter matrix (before), full-covariance coverage on the 95 % ellipse, short routes: heading 0.5 deg 70.0 %, 1.0 deg 62.8 %, 2.0 deg 28.3 %; scale 0.5 % 10.8 %, 3 % 20.2 %. Full-length: nominal 6.7 %, drop 25 % 2.2 %, drop 50 % 1.7 % (invalid, stalls), drop 75 % 70.9 % (diverged, meaningless). None passes.

**Correction (25 Nov 2026).** Low coverage on the 95 % ellipse means the filter is OVER-confident: the errors are larger than its reported spread. It does not mean the spread is too wide. My earlier explanation of the scale 0.5 % case (10.8 %) as an over-correction from a too-wide prior was wrong. For scale 0.5 % the filter's spread is too small for the actual error, the same failure as the other cases. The 2 % scale prior is wider than the 0.5 % injected error, so it does not cause the failure.

## 5X. v6 heading-0.5 case and two report notes (25 Nov 2026)

- **v6_h0.5_s1.5** (corrected filter, short route): coverage on the 95 % ellipse 100 %; median NEES 0.52, mean 0.58. For a calibrated 2-D filter the median NEES is about 1.39, so this filter is now too WIDE (conservative). It passes the coverage criterion but its reported uncertainty is about twice the real error. Calibration target to be kept in the v5 matrix review.
- Frame-to-send ages above 250 ms in that case: 20 of 3,260 complete GPS_INPUT sends, maximum 389 ms. No watchdog stall was logged. The age is measured from the start of the tick that produced the state, so the tail is the slowest tick (up to 237 ms; median tick 59 ms) plus sender wait. Counted and flagged in the report.
- The sends file of that run was cut short at the end (the runner's end-of-run write did not finish). `scripts/make_run_report_v2.py` reads it leniently and says so in the report. The v5 runs use the same runner; their reports should be regenerated with v2 after the matrix.

## VPS fix-error correlation and how the filter handles it (26 Nov 2026)

Measured from logged VPS fixes (`scripts/vps_error_correlation.py`, truth at capture time; not used inside the filter):

| run | fixes | total sd E / N (m) | lag-1 rho E / N | bias sd E / N (m) | uncorrelated sd E / N (m) |
|---|---|---|---|---|---|
| v5_h0.5_s1.5 | 109 | 0.506 / 0.45 | 0.948 / 0.969 | 0.493 / 0.443 | 0.116 / 0.079 |
| tune_nominal | 204 | 0.833 / 0.929 | 0.959 / 0.983 | 0.815 / 0.921 | 0.169 / 0.12 |
| m_h1.0_s1.5 | 110 | 0.685 / 0.592 | 0.976 / 0.962 | 0.677 / 0.58 | 0.107 / 0.116 |

Consecutive VPS fixes are 95-98 % correlated: the fix error is bias-dominated (slowly varying, from the shared tilt and map offset). The uncorrelated part is about 0.1 m per axis.

How the filter handles it: the posterior is floored at the BIAS part of the fix error (0.5 m per axis), not the total (0.9 m). Averaging fixes as if independent would over-shrink the spread; the floor stops that. Tuning (one short case each): floor 0.4 m and 0.5 m gave the same coverage (100 %) and similar NEES, so the floor is not the main source of width; the 2 % scale prior was (1 % gives mean NEES 1.54). The floor is one fixed setting for all v7 cases.

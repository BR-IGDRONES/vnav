​# GPS-Denied Visual Navigation — Master Design & Implementation Guide

**Version:** 1.0 · **Date:** 19 November 2026
**Companion documents:** Visual Nav Knowledge Base (verified facts) · System Prompt v4 (assistant guidance)

---

## 0. How to use this document

Three documents work together:

| Document | Role | Authority |
|---|---|---|
| **Knowledge Base** | Verified hardware, configuration and measured results | Authoritative. Treated as fact |
| **This Master Guide** | Final design, module specifications, phase plan and pass criteria | The plan we build to |
| **System Prompt v4** | How the assistant guides each step | Rules of engagement |

If this guide and the Knowledge Base disagree, the Knowledge Base wins and this guide is updated.

Values marked **(target)** are proposed engineering targets. Refine them with measured data and record the measured values in the Knowledge Base.

---

## 1. Purpose and final approach

### 1.1 Objective

Give the UAV a trustworthy **absolute position (latitude/longitude) with uncertainty** when GPS is unavailable, unreliable or denied, so that ArduPilot can continue navigating to a commanded target, and fall back safely when the estimate can't be trusted.

### 1.2 Final approach in one line

**Fast VIO → particle filter anchored to a satellite map (VPS) → ArduPilot EKF3, delivered as a GPS substitute, with strict verification, honest uncertainty and independent failsafes.**

### 1.3 Why each layer exists

| Layer | Strength | Weakness | Covered by |
|---|---|---|---|
| **VIO** (camera + IMU) | Smooth, fast (20–30 Hz), accurate short-term, metric | Drifts over distance; gives no lat/long | VPS fixes |
| **VPS** (camera vs satellite map) | Absolute lat/long; no drift | Slow (1–3 Hz); fails over featureless ground; occasionally confidently wrong | VIO motion + filter verification |
| **Particle filter** | Keeps several hypotheses, rejects bad fixes, coasts through gaps, reports uncertainty | Only as good as its inputs | Calibration + pre-flight route check |
| **ArduPilot EKF3** | 400 Hz IMU fusion, lag compensation, flight control | Can't judge whether external data is valid | Health monitor fills accuracy fields honestly |

### 1.4 Honest limits accepted from day one

- Over water, uniform farmland or repetitive patterns, VPS gives no fixes. The filter coasts on VIO and the error grows until it re-anchors.
- Night operation with a daylight camera is impossible. Thermal matching (Stage 2) is research-level and must be measured, not assumed.
- Satellite imagery must be recent enough and licensed for offline onboard use.
- Camera-only VO never guarantees GPS-denied navigation or Return-to-Home. Independent recovery is always required.

---

## 2. Platform

### 2.1 Verified platform (from the Knowledge Base, Phase 1 complete)

| Item | Verified value |
|---|---|
| Companion computer | NVIDIA Jetson Orin Nano Super Developer Kit 8 GB (module P3767-0005, carrier P3768-0000) — **not** Orin NX |
| Power mode | 25 W (nvpmodel ID 1) for all performance work |
| Software | JetPack 7.2.1 · Jetson Linux R39.2.1 · Ubuntu 24.04.5 LTS · kernel 6.8.12-1021-tegra |
| Installed stack | BSP only. CUDA, TensorRT, cuDNN probably absent |
| Camera | Arducam HQ (Sony IMX477), 12.3 MP, 1.55 µm, 1/2.3", **rolling shutter**, MIPI CSI-2, RAW10 RGGB, CS mount |
| Camera driver | arducam-nvidia-l4t-kernel 6.8.12-tegra-39.2.1-20260824170248 |
| Device | /dev/video0 · imx477 10-001a · Argus sensor-id=0 |
| Working mode | Mode 2: 1920 × 1080 @ 60 fps (set `sensor-mode=2` explicitly) |
| Exposure cap | ≤ 16 ms in mode 2 (`exposuretimerange='"13000 16000000"'`) |
| Timestamps | CLOCK_MONOTONIC, end of frame, hardware sequence counter |
| Measured | 60.00 fps, 0 drops over ~8.4 min, peak 52.3 °C (camera only) |
| Primary FC | CubePilot Cube Orange+ (needs carrier board), ArduPilot |
| Alternative FC | CUAV X7+ |
| Bench-only FCs | Zerodrag Strix H7, DakeFPV H743 (MAVLink link tests only) |
| Configuration lock | nvidia-l4t-* and arducam-nvidia-l4t-kernel on hold. No apt upgrade, flashing, Jetson-IO changes or unholding outside a documented procedure that re-verifies the camera |

### 2.2 Gaps to close for the final design

| Gap | Why it's needed | Phase |
|---|---|---|
| Lens identification and selection | Ground footprint per frame decides whether VPS can match (see 2.3.3) | 2 |
| Rangefinder (downward, lidar type) | Height above ground → image scale for VPS and VIO | 6 |
| IMU source decision | VIO needs well-timed IMU data | 5 |
| GPS module on the FC | Ground truth during development, and backup source | 6 |
| NVMe storage | Logging (raw mode 2 is ~249 MB/s) | 3 |
| Flight-grade power supply for Jetson | Never power from an unsuitable FC BEC | 6 |
| Vibration-isolated camera mount | Motion blur and rolling-shutter wobble are top failure causes | 7 |
| CUDA / TensorRT | GPU matcher | 10 (controlled install, compatibility verified first) |
| Satellite imagery + DEM (licensed) | The map VPS matches against | 8 |

### 2.3 What this specific hardware means for the design

#### 2.3.1 Orin Nano Super (8 GB shared CPU/GPU memory)

- Run **VIO on the CPU** and the **matcher on the GPU**, so they don't compete.
- Keep the matcher modest: SuperPoint + LightGlue at **512–1024 keypoints**, TensorRT FP16. Published Orin Nano measurements put LightGlue alone at roughly 8 ms (512 kp) and 22 ms (1024 kp) per pair. Feature extraction is extra. Measure our own numbers.
- Run VPS at **1–2 Hz**. The filter doesn't need more.
- Choose a **lightweight filter-based VIO** (e.g. OpenVINS). Optimization-based VINS-Fusion took ~62 ms per frame even on the more powerful Orin NX.
- Budget memory explicitly: VIO + VPS engine + map tiles in RAM + logging must fit comfortably in 8 GB with headroom.
- TensorRT engines are tied to the exact TensorRT version and GPU. **Always build engines on the Jetson from ONNX**; never copy prebuilt engines from elsewhere.

#### 2.3.2 IMX477 rolling shutter

Rows are exposed at slightly different times, so fast rotation or vibration bends the image.

- Keep exposure **short in flight** — far below the 16 ms ceiling. In daylight, aim for ≤ 2–4 ms **(target)** and accept higher gain if needed.
- Isolate vibration mechanically. Verify with recorded flight video before any VIO work in the air.
- Check whether the chosen VIO models rolling shutter. If it doesn't, measure the error it causes in Phase 7 tests.
- For VPS, frames are near-nadir and flight is smooth at altitude, so the effect is smaller, but the sharpness gate still applies.
- **Decision point (Phase 7):** if rolling-shutter error is significant, plan a global-shutter camera upgrade. All calibration must then be repeated.

#### 2.3.3 Mode 2, lens and ground footprint

Mode 2 is a centre crop (about 71% of sensor height) at 2× reduction. The lens therefore sets the ground footprint.

Using the calibrated focal length in pixels (`f_px`, from Phase 2):

- **Ground sampling distance:** `GSD (m/px) = AGL height (m) / f_px`
- **Footprint width:** `1920 × GSD`, height `1080 × GSD`

Satellite imagery is typically 0.3–1 m per pixel. If the drone image covers only ~100 m of ground, it shrinks to very few map pixels and matching fails. **Requirement (target):** the footprint at planned cruise height should be **≥ 200 m wide**. This usually means a **wide-angle lens**. Cruise altitude is set per mission inside the active camera profile's approved envelope (Module H).

Lens rules:
- Wide FOV, but avoid strong fisheye distortion.
- Focus at infinity (operational distance for flight), then lock focus and aperture.
- Recalibrate after any lens, focus, aperture or mode change.

---

### 2.4 Development vs production camera

- **Development configuration (current):** IMX477 with Arducam 35 mm F1.6, mode 2. It is the only camera in stock and is used through Phases 2–6 to build and test code, calibration tools and recording. Its footprint fails the VPS requirement (about 17 m wide at 100 m AGL; a 200 m footprint needs about 1,176 m AGL). Phase 5 VIO results with this lens are **code and pipeline tests only**.
- **Production configuration (not yet chosen):** a camera and lens chosen against the operating envelope (Module H) before Phase 7, with its own profile, full recalibration (intrinsics, camera–IMU, boresight) and envelope coverage of the mission.
- Results from the development configuration do not transfer automatically to the production camera. Only one camera profile is active on the drone at a time.

---

## 3. System architecture

### 3.1 Data flow

```
                    ┌──────────── OFFLINE (ground, before flight) ────────────┐
                    │ Licensed satellite tiles + DEM                          │
                    │ → tile grid, DINOv2 global descriptors, SuperPoint      │
                    │   features per tile                                     │
                    │ → route match-rate check along the planned path         │
                    └──────────────────────────┬──────────────────────────────┘
                                               │ map package copied to NVMe
JETSON ORIN NANO SUPER                         ▼
 IMX477 (mode 2) ──► acquisition ──┬──► VIO (CPU, 20–30 Hz) ──────────────┐
 IMU (source per Phase 5) ─────────┤                                      │ relative motion
 Rangefinder / baro / heading ─────┘                                      │ + pose history buffer
                                   └──► VPS (GPU, 1–2 Hz, async)          │
                                        local map search near estimate    │
                                        → verified fix + covariance       │
                                        (stamped with frame time)         ▼
                                                     PARTICLE FILTER (20–30 Hz)
                                                     gating · coasting · recovery
                                                     online heading/scale correction
                                                               │
                                                     HEALTH MONITOR (state: GOOD /
                                                     DEGRADED / LOST)
                                                               │ MAVLink GPS_INPUT 5–10 Hz
                                                               ▼ (honest accuracy fields)
CUBE ORANGE+ (ArduPilot)
   EKF3 (IMU 400 Hz, delay compensation) → navigation → motors
   FC-owned failsafes: loiter / RTL / land
```

### 3.2 Responsibilities

| Jetson (companion) | Flight controller |
|---|---|
| Image capture, VIO, VPS, particle filter | Motor outputs, attitude stabilisation |
| Uncertainty and health assessment | Flight modes, arming/disarming |
| Sending validated position + accuracy | Flight-critical failsafes |
| Logging everything | Executing approved navigation commands |
| Requesting a failsafe action when LOST | Final authority. Must never accept stale or invalid data |

### 3.3 Coordinate frames (fix these early, never mix)

| Frame | Definition | Used by |
|---|---|---|
| WGS84 | Latitude, longitude, altitude | Map tiles, GPS_INPUT, mission targets |
| Local ENU | Metres east/north/up from a fixed origin (takeoff point) | Particle filter state, VIO world frame |
| Body (FRD) | Forward-right-down on the airframe | ArduPilot attitude |
| Camera | Optical frame (x right, y down, z forward) | VIO, VPS geometry |
| Map pixel | Column/row in a tile | VPS matching |

Rules:
- One conversion library for WGS84 ↔ ENU, unit-tested once and used everywhere.
- Camera ↔ body transform comes only from calibration (Phase 2 mounting + Phase 5 extrinsics + Phase 8 boresight).
- Every message records its frame explicitly.

### 3.4 Time base

- Jetson master clock: CLOCK_MONOTONIC (the camera already stamps with it).
- Camera timestamps are **end of frame**. Correct them to mid-exposure (and account for rolling-shutter readout) before VIO uses them.
- Map Jetson time ↔ FC time with MAVLink time synchronisation, and measure the offset and jitter.
- **Every measurement carries the time it was taken, not the time it arrived.**

---

## 4. Module design

### Module A — Offline map preparation (ground station / PC)

**Purpose:** build the map package the drone carries and check the route before flight.

**Steps**
1. **Acquire imagery** for the mission area plus a corridor margin (start with ±2 km **(target)** around the route; widen for long routes). Use the most recent imagery available, and **confirm the licence allows offline onboard use**.
2. **Acquire a DEM** for the same area (used to compute height above ground beyond rangefinder range: `AGL = baro altitude − DEM terrain height`).
3. **Reproject** everything into one consistent projection with a known metres-per-pixel scale. Record the projection and scale in the package metadata.
4. **Tile** the map with overlap (e.g. 512 × 512 px tiles, 50% overlap **(target)**).
5. **Precompute per tile:** a DINOv2 global descriptor (for coarse search and recovery) and SuperPoint keypoints/descriptors (for fine matching).
6. **Route check:** score each route segment for matchability (texture, edge structure; ideally a trial match with recorded imagery). Flag water, uniform fields and repeating patterns.
7. **Package:** tiles + descriptors + DEM + metadata (projection, scale, imagery date, licence, checksum) → copied to the Jetson NVMe.

**Pass criteria:** the package loads on the Jetson; a known landmark's lat/long round-trips through tile pixel coordinates with error below one map pixel; every route segment has a matchability score.

**Decision rule:** if a route segment scores poorly for a long stretch, re-route, or accept VIO-only coasting there with a defined maximum length (see Module G).

---

### Module B — Calibration and time synchronisation

**Purpose:** remove the systematic errors that dominate accuracy.

| Calibration | Tool / method | Phase | Repeat when |
|---|---|---|---|
| Camera intrinsics (f, principal point, distortion) | Checkerboard / ChArUco, mode 2 only | 2 | Lens, focus, aperture or mode changes |
| Dark frame / hot pixels | Lens covered | 2 | Sensor change |
| Mounting position and orientation | Measured on airframe | 2, 7 | Any remount |
| IMU noise and bias | Static recording (Allan variance) | 5 | IMU change |
| Camera–IMU extrinsics + time offset | Kalibr (or equivalent verified for Ubuntu 24.04) | 5 | Any remount |
| Rolling-shutter line delay | Calibration tool support or measurement | 5 | Mode change |
| Compass | ArduPilot compass calibration on the airframe | 6 | Hardware change near compass |
| **Boresight** (exact camera tilt vs body) | Fly over known area with GPS, compare projected image centre to truth | 8 | Any remount |
| Jetson ↔ FC clock offset | MAVLink time sync, measured | 6 | Every boot (automatic) |

**Why boresight matters most:** a 2° tilt at 466 m altitude moves the image centre about 16 m on the ground. That was the largest single error source in the GeoAnchor study, so it gets its own calibration step.

All calibration results are versioned files recording mode, resolution, lens, focus, aperture, date and reprojection error.

---

### Module C — VIO (fast relative motion)

**Purpose:** smooth, metric, low-latency motion between map fixes.

- **Framework:** evaluate OpenVINS first (filter-based, CPU-efficient). Before installing, verify compatibility with JetPack 7.2.1 / Ubuntu 24.04 and the ROS 2 version (if used). Record CPU load and latency on the Orin Nano.
- **Inputs:** grayscale mode 2 frames (optionally downscaled, and/or every second frame → 30 Hz), timestamp-corrected; IMU at its native rate; altitude/rangefinder for scale support.
- **Outputs:** pose and velocity in local ENU at 20–30 Hz, covariance, tracking-health flag, and a **pose history buffer** (last ~5 s **(target)**, timestamped).
- **Health signals:** tracked-feature count, reprojection residuals, IMU/vision consistency, time since last good update.
- **Rule:** VIO never outputs lat/long and is never sent to the FC alone in the final system. Its job is motion between fixes.

**Pass criteria (target):** runs at ≥ 20 Hz with p99 processing latency < 50 ms on the Orin Nano; drift < 2% of distance on recorded handheld/vehicle datasets; tracking failures detected and flagged, never silently wrong.

---

### Module D — VPS (absolute position from the map)

**Purpose:** answer "where am I on the map?" — and say "I don't know" when unsure.

**Per-frame pipeline (1–2 Hz):**

1. **Frame selection / sharpness gate.** Skip frames much blurrier than their neighbours. A blurred frame tends to produce a *confidently wrong* match, which is worse than no match.
2. **Normalisation.** Undistort, rotate to north-up using the current heading, and rescale to the map's metres-per-pixel using `AGL / f_px`. The drone image now looks like the map.
3. **Search window.** Crop the map around the filter's current estimate. Radius = 3σ of the filter's uncertainty + half the image footprint, clamped to a minimum and maximum **(target)**. Small uncertainty → small crop → fast, and fewer look-alike areas.
4. **Matching.** SuperPoint + LightGlue (TensorRT FP16, 512–1024 keypoints). The map side uses precomputed features.
5. **Geometry.** RANSAC homography (near-nadir, so planar), then project the image centre into map coordinates, then correct for roll, pitch and boresight: ground offset ≈ `AGL × tan(tilt)`.
6. **Verification — all must pass:**
   - inlier count ≥ threshold, and inlier ratio ≥ threshold;
   - homography sanity: scale close to 1 and rotation close to 0 after normalisation, no extreme skew;
   - thresholds set from **correct-place vs wrong-place pairs on our own data**, chosen for **zero false accepts** on the validation set.
7. **Output:** lat/long, heading residual, scale residual, covariance, inlier stats, accepted/rejected + reason, all stamped with the **camera frame's capture time**.

**Global search (recovery only):** at startup without a known position, or when the filter reports LOST, compare the frame's DINOv2 descriptor against all tiles in the corridor, then verify the top candidates with the full pipeline. Global search is slower and riskier, so the filter must confirm it over several frames.

**Matcher acceptance test (mandatory before use):** build a test set of real drone frames paired with (a) the correct map crop and (b) random wrong crops from the same area. The matcher must separate them cleanly. If SuperPoint + LightGlue can't, evaluate LoFTR. A "stronger" matcher that matches everything (including wrong places) is rejected regardless of its benchmark scores.

**Pass criteria (target):** zero false accepts on the wrong-place test; correct-fix acceptance ≥ 50% of frames on the planned route; median single-fix error ≤ 10 m at cruise height; processing ≤ 300 ms per fix on the Orin Nano.

---

### Module E — Particle filter fusion (the decision-maker)

**Purpose:** turn drifting motion plus unreliable fixes into one trustworthy position with honest uncertainty.

**Why a particle filter:** map-matching errors aren't Gaussian. Usually a few metres, occasionally a confident jump to a look-alike place. A Kalman filter can be dragged off permanently by one such outlier; a particle filter keeps several hypotheses and lets the flight decide between them.

**State (start simple):** east, north (local ENU, metres). Later extensions: heading bias and scale-error states, estimated online from accepted fixes.

**Altitude** is handled separately (baro + rangefinder / DEM) and isn't part of the filter state.

**Cycle:**

| Step | When | What |
|---|---|---|
| Predict | Every VIO update (20–30 Hz) | Move each particle by the VIO displacement (heading-bias corrected) + noise proportional to distance travelled |
| Delay handling | When a VPS fix arrives | The fix belongs to capture time *t*. Shift it to now: `fix_now = fix_t + (VIO_now − VIO_t)` using the pose buffer |
| Gate | Before update | Reject fixes outside the filter's uncertainty (e.g. Mahalanobis gate) |
| Update | Accepted fix | Weight particles by likelihood (Gaussian with VPS covariance + small outlier floor) |
| Resample | Effective particle count < N/2 | Systematic resampling |
| Inject | Uncertainty large and a strong verified fix appears | Replace a fraction of particles around the fix (allows recovery) |
| Coast | No fixes | Predict only; uncertainty grows honestly |
| Output | Every cycle | Weighted mean, covariance, Neff, multimodality flag |

**Parameters (target, tune on replay data):** N = 300–1000 particles (published results show 100 was nearly as good as 2000); gate at 3σ; inject fraction 10–20%.

**Output smoothing:** limit how fast the published position can move beyond physical drone motion, so the FC never sees a teleport. Large corrections are blended in over a few seconds.

**Online calibration (Phase 9 extension):** each accepted homography contains a small residual rotation and scale. Averaged over time, these estimate compass bias and scale error and feed back into the predict step. In published tests, this cut odometry drift from about 3.8% to 0.9% of distance.

**Pass criteria (target, on replayed real flights):** 100% output coverage; median error ≤ 15 m and p95 ≤ 50 m on routes with good match rate; uncertainty consistent with true error (true error inside reported 2σ ≥ 90% of the time); no output jump larger than the configured limit.

---

### Module F — Flight controller interface

**Development stages:**

| Stage | Message | Purpose |
|---|---|---|
| Phase 6 | Receive-only (ATTITUDE, HIGHRES_IMU/RAW_IMU if used, GPS_RAW_INT, SYSTEM_TIME, TIMESYNC) | Telemetry, ground truth, time sync |
| Phase 5/7 (optional) | ODOMETRY to EKF3 ExtNav, **SITL only** | Validate VIO frames/units in isolation |
| Phase 11 onward | **GPS_INPUT** | Final absolute position + velocity + accuracy |

**Why GPS_INPUT for the final system:** the output is lat/long, and ArduPilot's developers recommend the GPS route because it initialises EKF3 more easily than vision messages without GPS.

**GPS_INPUT rules:**
- Rate: 5–10 Hz, steady.
- Fill position, velocity (from filter + VIO) and accuracy fields from the filter's covariance. **Never** send fixed "perfect" accuracy values.
- Health mapping: GOOD → valid 3D fix with true accuracy; DEGRADED → valid fix with larger accuracy; LOST → no-fix, so EKF3 stops trusting it.
- Set ignore flags for any field not provided. Verify ArduPilot's handling of every field in SITL before hardware.
- Configure the FC's GPS type to MAVLink input. Check the exact parameter names for the installed firmware version in the official docs (names change between versions).
- Set the GPS delay parameter to the **measured** fast-path latency: `GPS1_DELAY_MS` in ArduPilot 4.7.3. It must stay well below ArduPilot's 250 ms limit. *Rename note (27 Nov 2026): the older name `GPS_DELAY_MS` no longer exists in 4.7.3 (source comment: "18 was GPS_DELAY_MS"); the parameter is group GPS, index 1, name DELAY_MS.*
- If a real GPS is fitted, use EKF3 source sets with an RC switch for manual selection during testing.

**Pass criteria:** in SITL and on the bench (props off), EKF3 stays healthy, reports the expected position, and correctly falls back when the stream degrades or stops.

---

### Module G — Health monitor and failsafe logic

**States (target thresholds, tune in Phase 12):**

| State | Condition | Jetson action | Expected FC behaviour |
|---|---|---|---|
| GOOD | σ ≤ 10 m, VIO healthy, fix within last N s | Normal output | Continue mission |
| DEGRADED | 10 m < σ ≤ 50 m, or coasting | Output with large accuracy; alert GCS | Continue; operator informed |
| LOST | σ > 50 m, or VIO failed, or filter multimodal | Send no-fix; request loiter + climb; start global recovery | Loiter / hold |
| UNRECOVERED | LOST for longer than T | Request RTL or land | FC failsafe executes |
| COMPANION DOWN | No messages from Jetson | — | FC GPS-loss failsafe (land/RTL per config) |

**Additional checks:** stale-data timeout (no message older than X ms sent), CPU/GPU temperature and throttling, frame drops, disk space, matcher latency.

**Rule:** the FC's own failsafes are configured and tested independently of the Jetson, and are never disabled to make a test pass.

---

### Module H — Camera profiles and operating envelope

**Purpose:** keep the system camera-agnostic, and keep every navigation use inside a verified envelope of altitude and speed.

**Camera profile.** One versioned folder per camera + lens + focus + aperture + mode, stored under `calib/profiles/<profile_id>/` with a `profile.yaml` (CLAUDE.md: calibration files live in `calib/`). It holds:
- **config:** device, Argus sensor id, sensor mode, resolution, frame rate, timestamp convention (end-of-frame or start-of-exposure), exposure limits (minimum, maximum and flight cap), processing format.
- **calibration:** intrinsics (focal length in px, principal point, distortion model and coefficients), reprojection error, held-out validation result, date, file checksum. Later additions: camera–IMU extrinsics and time offset (Phase 5), boresight (Phase 8).
- **operating envelope:** computed by a script from the calibration (formulas below).
- **approval level and evidence** (below).

**Rules**
1. All code reads the active profile. Camera, lens, resolution and mode are never hardcoded. Changing camera = new profile + recalibration, with no code change.
2. Only one profile is active at a time (one navigation camera per drone).
3. Every log records the profile id and calibration version used.
4. Only a flight-verified envelope may be used for navigation.
5. Mission check: planned altitudes and speeds must fall inside the approved envelope. Otherwise warn or reject.
6. Runtime: outside the envelope, VPS is disabled, the filter coasts on VIO, and health shows DEGRADED with the reason.

**Envelope formulas** (mode 2 active width 5.95 mm, 1920 px across; `f_px` from calibration; nominal `f_px ≈ f_mm / 0.0031 mm` before calibration):
- Ground sampling distance: `GSD(h) = h / f_px` (m/px). Footprint width: `W(h) = 1920 × GSD(h)`.
- **VPS lower altitude:** `h_min = 200 m × f_px / 1920`, so that W(h_min) ≥ 200 m.
- **VPS upper altitude:** `h_max = r × f_px`, so that GSD ≤ map resolution `r`. Compute for `r` = 0.5 m/px and 1.0 m/px.
- **Motion-blur limit:** blur (px) = `v × t_exp / GSD(h)`. Limit ≤ 1 px (target), so `v_max(h) = h / (f_px × t_exp)`. Compute per altitude band for the profile's flight exposure cap.
- **AGL source limits:** rangefinder usable range (chosen in Phase 6). Above it, AGL = baro − DEM (Module A), with its own error budget.

**Approval levels** (each needs the evidence listed):
- **calculated:** formulas from nominal values only. Planning use.
- **bench-verified:** calibration passed the Phase 2 pass criteria on held-out images. Development use (bench, recording, offline replay).
- **flight-verified:** measured VPS match rate and position error per altitude band, and measured blur limit, from recording flights. Navigation use allowed.

The development profile (IMX477 + 35 mm) can reach **bench-verified** only. Its VPS band starts at about 1,176 m AGL, so it is not usable for navigation at practical altitudes.

**Takeoff, landing and low altitude.** Below the VPS lower altitude, and during takeoff and landing, VPS is not used. Position comes from VIO + rangefinder, with the known start point (takeoff point) as the origin. The mission check must state this explicitly.

**Operating envelope (answers recorded 20 Nov 2026):**

| Item | Answer |
|---|---|
| Navigation altitude | Not fixed. Set per mission by the operator inside the active camera profile's approved envelope. The lens/profile defines the capability; the mission planner and GCS use it |
| Permissions | Company holds the required flight permissions. Altitude per mission is set by the operator within the company's approvals and the approved camera envelope. |
| Aircraft type | Not fixed yet |
| Speed | Not fixed yet. The envelope script reports max speed per altitude (blur limit), and the mission check uses it |
| Day / night | Day only (daylight camera). Night is a later stage |
| Route length | Not fixed. Long routes expected: route match-rate check and coasting limits apply as designed (Module A, Section 6.2) |

**Calculated envelope, IMX477 mode 2 (calculated, nominal focal length).** Nominal `f_px = f_mm / 0.0031 mm`, from the 3.1 µm effective pixel in the Knowledge Base. The 35 mm row is replaced by calibrated values after Phase 2 Step 7.

VPS band per lens (footprint ≥ 200 m at the lower limit; GSD ≤ map resolution at the upper limit):

| Lens (nominal f) | f_px | VPS lower AGL (footprint ≥ 200 m) | VPS upper AGL, 0.5 m/px map | VPS upper AGL, 1 m/px map |
|---|---|---|---|---|
| 2.8 mm | 903 | 94 m | 452 m | 903 m |
| 4 mm | 1,290 | 134 m | 645 m | 1,290 m |
| 6 mm | 1,935 | 202 m | 968 m | 1,935 m |
| 12 mm | 3,871 | 403 m | 1,935 m | 3,871 m |
| 35 mm | 11,290 | 1,176 m | 5,645 m | 11,290 m |

Max speed for motion blur ≤ 1 px, `v_max = GSD / t_exp = 0.0031 × h / (f × t_exp)`, at sample altitudes:

| Lens (nominal f) | AGL | Max speed, 1 ms | Max speed, 2 ms | Max speed, 4 ms |
|---|---|---|---|---|
| 2.8 mm | 100 m | 110.7 m/s | 55.4 m/s | 27.7 m/s |
| 2.8 mm | 200 m | 221.4 m/s | 110.7 m/s | 55.4 m/s |
| 2.8 mm | 400 m | 442.9 m/s | 221.4 m/s | 110.7 m/s |
| 4 mm | 100 m | 77.5 m/s | 38.8 m/s | 19.4 m/s |
| 4 mm | 200 m | 155.0 m/s | 77.5 m/s | 38.8 m/s |
| 4 mm | 400 m | 310.0 m/s | 155.0 m/s | 77.5 m/s |
| 6 mm | 100 m | 51.7 m/s | 25.8 m/s | 12.9 m/s |
| 6 mm | 200 m | 103.3 m/s | 51.7 m/s | 25.8 m/s |
| 6 mm | 400 m | 206.7 m/s | 103.3 m/s | 51.7 m/s |
| 12 mm | 100 m | 25.8 m/s | 12.9 m/s | 6.5 m/s |
| 12 mm | 200 m | 51.7 m/s | 25.8 m/s | 12.9 m/s |
| 12 mm | 400 m | 103.3 m/s | 51.7 m/s | 25.8 m/s |
| 35 mm | 100 m | 8.9 m/s | 4.4 m/s | 2.2 m/s |
| 35 mm | 200 m | 17.7 m/s | 8.9 m/s | 4.4 m/s |
| 35 mm | 400 m | 35.4 m/s | 17.7 m/s | 8.9 m/s |


Speeds for altitudes below a lens's VPS lower limit apply to VIO only, not VPS.

---

## 5. Latency budget

**Design rule: nothing slow ever sits in the fast path.**

| Path | Stage | Target |
|---|---|---|
| **Fast path** (drives flight) | Exposure + readout + capture | 10–20 ms |
| | Timestamp correction + grayscale | < 5 ms |
| | VIO update | 30–50 ms |
| | Particle filter predict + output | < 5 ms |
| | MAVLink serialisation + UART to FC | 5–10 ms |
| | **Total (capture → FC)** | **< 100 ms typical, < 150 ms p99** |
| **Slow path** (background) | Normalise + match + verify (VPS) | 100–300 ms, asynchronous |
| | Effect on control latency | **None** — applied at its capture time, shifted to now via the VIO buffer |

Hard limit: ArduPilot accepts external position delay up to 250 ms. Measure the real fast-path latency in Phase 10 and configure `GPS1_DELAY_MS` (4.7.3; formerly `GPS_DELAY_MS`) to match.

---

## 6. Accuracy and long-distance checklist

### 6.1 Accuracy

- [ ] Lens gives ≥ 200 m ground footprint at cruise height (target)
- [ ] Intrinsics calibrated in mode 2, validated on held-out images
- [ ] Camera–IMU extrinsics and time offset calibrated
- [ ] Hardware timestamps corrected to mid-exposure
- [ ] Short exposure in flight; vibration-isolated mount verified with flight video
- [ ] AGL from rangefinder, or baro − DEM beyond its range
- [ ] Images normalised (north-up, metric scale) before matching
- [ ] Matcher passes the wrong-place acceptance test
- [ ] Boresight calibrated and verified with GPS flights
- [ ] Compass calibrated; online heading-bias correction enabled
- [ ] Map imagery recent and correctly georeferenced

### 6.2 Long distance

- [ ] Route match-rate check done for every new route
- [ ] Local search keeps compute constant regardless of route length
- [ ] Filter coasts through gaps and re-anchors (tested with fixes deliberately removed)
- [ ] Maximum allowed coasting distance defined, and enforced by Module G
- [ ] Map corridor wide enough for worst-case drift during gaps
- [ ] Battery margin for loiter / retry / return
- [ ] Thermal throttling checked in a ≥ 30 min soak under full load
- [ ] Stage 3 terrain matching considered for long featureless stretches in hilly regions

Reference result (GeoAnchor, real flights): on a 74 km flight, VO alone drifted 2.8 km, single-frame matching failed on 23% of frames, yet the fused system kept 100% coverage at about 6 m median error. Flights whose map match rate was below 50% failed — which is why the route check exists.

---

## 7. Failure modes and handling

| Failure | Cause | Prevention / handling | Module |
|---|---|---|---|
| Position drifts | VIO error accumulates | VPS fixes through the particle filter | C, E |
| Sudden wrong position | Look-alike area matched | Verification, gating, multiple hypotheses, output rate limit | D, E |
| No fixes for a long stretch | Water, farmland, repetitive patterns, old imagery | Route check, coasting with honest σ, max coast distance | A, E, G |
| Blurry / bent images | Vibration, long exposure, rolling shutter | Damped mount, short exposure, sharpness gate | B, D |
| Constant offset | Camera tilt (boresight) | Boresight calibration | B |
| Curving drift | Compass bias | Compass calibration + online correction | B, E |
| Wrong scale | Bad AGL (rangefinder out of range, terrain) | Rangefinder + DEM fallback, scale residual monitoring | A, D, E |
| EKF rejects data | Timestamps wrong, latency > 250 ms | Hardware timestamps, measured delay, fast-path budget | B, F |
| Lost at startup | Unknown initial position | Takeoff at known point, or global retrieval confirmed over several frames | D, E |
| Jetson overheats / throttles | Sustained load | 25 W mode, cooling, temperature monitoring, soak test | G |
| Companion crash or link loss | Software/hardware fault | FC independent failsafe (land/RTL) | F, G |
| Disk full | Logging | NVMe, size limits, disk-space check | G |
| Night / darkness | Daylight camera can't see | Not supported until Stage 2 is validated; mission planning prevents it | — |

---

## 8. Development phases

> **Deliberate deviation (20 Nov 2026, operator decision):** the complete system (modules A–H) is built now and tested in replay and simulation (ArduPilot SITL only), camera-agnostic. Hardware (camera, IMU, rangefinder, GPS) plugs in via profiles and config with recalibration only. Phase gates still apply to any real flight, bench test or flight-data claim. Pending operator checks and calibration stay on the list. Results from simulation, synthetic or public data are labelled as such. Plan: `docs/integration_plan.md`.

**Rule:** follow phases in order. Don't start a phase until the previous one passes its verification tests. Record results in the Knowledge Base at each milestone.

### Phase 1 — Jetson and camera bring-up ✅ COMPLETE
Verified: platform, software, driver, modes, frame rate, drops, timestamps, FOV geometry, extended run. Deferred: capture-to-processing latency (→ Phase 3), ≥ 30 min soak under load (→ Phase 10).

### Phase 2 — Camera calibration ⏸ DEFERRED (20 Nov 2026)
**Status:** deferred. Done: lens identified; CSI CAM0; dark-frame check; focus at 3 m and aperture F4 (taped). The 35 mm development lens will not be fully calibrated now, because the camera may be swapped.
**Gate:** full calibration of the camera actually used (the flight camera) is **required before Phase 5 (VIO)**. Phases 3 and 4 may run on a nominal profile.
**Nominal profile:** `calib/profiles/imx477_35mm_nominal_f3m_F4/`, approval "calculated, nominal, uncalibrated". Its intrinsics are from 35 mm / 0.0031 mm, principal point at image centre, zero distortion.
**Rule while uncalibrated:** results using a nominal profile are labelled "uncalibrated". No metric accuracy claims from them.

_Original Phase 2 task list follows (now required before Phase 5, for the flight camera):_
**Meaning (updated 20 Nov 2026):** calibrate the **active camera in its development configuration** (IMX477 + Arducam 35 mm F1.6, mode 2). The pass criteria below apply to that configuration. The result is a **bench-verified** profile (Module H). It does not approve navigation use.
**Footprint check (task 2.2):** recorded as *failed at 100–120 m AGL* (about 17–20 m footprint). Final suitability for navigation is decided by the operating envelope (Step 0) and the camera profile.
**Entry tasks (in order):**
1. Step 0: operating envelope answered and recorded; working altitude band computed for 2.8, 4, 6, 12 and 35 mm lenses.
2. Record the CSI connector label (task 2.3).
3. Dark-frame check, lens capped, mode 2, several exposure and gain settings: report hot and stuck pixels (task 2.11).
4. Remaining lens details: mount, image format, focus and aperture rings, lock screws, spacer ring.
5. Lens preparation: clean; set and lock the aperture; choose and lock a bench focus distance suited to a 35 mm lens (tasks 2.4–2.6).
6. Calibration target sized for a ~10° field of view (task 2.7).
**Tooling (camera-agnostic):** capture script (fixed exposure and gain; saves frames, timestamps, sequence numbers, exposure, gain); ChArUco calibration comparing the standard and rational distortion models; held-out validation; straight-line check; corner-coverage map; versioned YAML output; envelope script that produces the profile. Check the installed OpenCV build first. No installs without approval and a JetPack 7.2.1 compatibility check.
**Calibration:** capture mode 2 images covering many positions, angles, distances and corners (task 2.8); compute focal length, principal point and distortion; report reprojection error (2.9); validate on images not used for calibration (2.10); record mounting position and orientation (2.12); save the versioned profile (2.13). A narrow field of view makes distortion hard to estimate, so report the uncertainty honestly.
**Pass:** reprojection error low and consistent on held-out images; undistorted straight lines are straight; focal-length uncertainty stated; profile saved with full metadata.
**Exit:** bench-verified profile for the development configuration. This does not unlock feature tracking or navigation use.

### Phase 3 — Computer vision pipeline ▶️ CURRENT (on nominal profile)
**Tasks:** read mode 2 frames into the application (verify OpenCV's GStreamer support first); grayscale conversion; feature detection, tracking and matching; outlier rejection; live visualisation; **measure capture-to-processing latency** from frame timestamps; set up NVMe storage and logging (encoded or reduced grayscale); record power supply details.
**Pass:** stable tracking on recorded and live scenes; latency measured and recorded; logging runs without frame drops.

### Phase 4 — Visual odometry (short phase)
**Scope:** prove the camera pipeline end to end. No custom VO is developed; OpenVINS comes in Phase 5.
**Tasks:** record-and-replay datasets; feature tracking on live and replayed data; simple relative motion (rotation and translation) to show scale ambiguity; detect tracking failure; measure a drift baseline on known paths.
**Pass:** record/replay works and gives identical results on the same data; drift baseline recorded on known paths; tracking failures always flagged.

### Phase 5 — Visual-inertial odometry
**Tasks:** choose the IMU source (dedicated IMU rigidly mounted with the camera, or FC IMU via MAVLink) by measured rate, latency and timestamp quality; camera–IMU time sync (correct end-of-frame stamps for exposure and readout); IMU noise calibration; camera–IMU extrinsics + time offset; evaluate VIO frameworks (OpenVINS first) for Ubuntu 24.04 compatibility and Orin Nano load; output metric pose, velocity, covariance and health; pose history buffer.
**Pass:** Module C criteria.

### Phase 6 — Flight controller link and data rig
**Tasks:** confirm FC (Cube Orange+), carrier board, connectors, firmware version; identify the correct TELEM/UART port and voltage levels **from official CubePilot/ArduPilot docs only**; flight-grade Jetson power supply; **receive-only** telemetry; MAVLink time sync and offset measurement; fit GPS module (ground truth) and downward rangefinder; compass calibration; assemble the complete data-recording rig (camera + IMU + FC logs + GPS + rangefinder, all time-aligned).
**Pass:** all streams logged with consistent timestamps; Jetson ↔ FC offset measured and stable; nothing is sent to the FC yet.

### Gate before Phase 7: flight camera selection (required)

Phase 7 records real flights with the flight camera. It may not start until all of these hold:
1. The production camera and lens are chosen, and their envelope is computed from their calibration (Module H). The envelope covers the operating envelope from Step 0: the VPS band includes the planned cruise altitudes, and the blur limit allows the planned speeds at the flight exposure cap.
2. Full recalibration of the production camera: intrinsics, camera–IMU (Phase 5 method), mounting. Boresight is planned for Phase 8.
3. The profile is **bench-verified**, with its evidence attached.
4. Vibration-isolated mount installed and checked.
5. Mission altitudes and speeds are checked against the approved envelope of the flight camera profile.
6. Independent recovery and safety pilot arranged (Section 10).

A failed item blocks Phase 7.

---

### Phase 7 — Recording flights (logging only)
**Tasks:** with a safety pilot, normal GPS flight modes, and the pipeline **not connected to control**: record flights over the target area at planned cruise heights; verify vibration isolation and image sharpness from footage; evaluate rolling-shutter effects (global-shutter decision point); run VIO offline on these recordings.
**Pass:** sharp, well-exposed, time-synchronised datasets with GPS truth; VIO drift on flight data measured.

### Phase 8 — Map package and offline VPS
**Tasks:** Module A end to end for the test area; boresight calibration from recorded flights; Module D offline on recorded frames; build the correct-vs-wrong-place test set; tune verification thresholds; route match-rate scoring; choose the matcher.
**Pass:** Module D criteria (zero false accepts, ≥ 50% acceptance on route, median fix error target met).

### Phase 9 — Particle filter fusion (offline replay)
**Tasks:** Module E on replayed flights; tune noise, gating, injection; test with fixes removed (25/50/75%) to check coasting; add online heading-bias and scale correction; health states from Module G.
**Pass:** Module E criteria on all recorded flights; uncertainty consistent with true error.

### Phase 10 — Real-time onboard integration
**Tasks:** controlled install of CUDA/TensorRT after verifying compatibility with JetPack 7.2.1 (respecting the configuration lock); export matcher to ONNX and build TensorRT engines on the Jetson; run all modules live; measure every stage of the latency budget; memory budget; **≥ 30 min soak under full load** (temperature, throttling, drops).
**Pass:** fast path within budget; no throttling or drops over 30 min; live output matches offline replay on the same data.

### Phase 11 — Flight controller output (simulation, then bench)
**Tasks:** ArduPilot SITL with GPS_INPUT from replayed data; verify frames, units, timestamps, accuracy fields; EKF3 source sets and switching; failsafe behaviour for DEGRADED / LOST / companion down; then bench test on the real FC **with propellers removed**.
**Pass:** Module F criteria; every failsafe path triggers correctly in SITL and on the bench.

### Phase 12 — Navigation validation (shadow flights)
**Tasks:** fly on real GPS while the pipeline runs live and logs its output (not used for control); compare to GPS truth across lighting, terrain, heights and wind; vibration, camera disconnect, power interruption and overheating tests; define final health thresholds.
**Pass:** consistent accuracy across many flights; health states match reality; thresholds recorded in the Knowledge Base.

### Phase 13 — Controlled UAV testing
**Tasks:** simulation first; then short-range flights in an appropriate area with an independent safety pilot: switch to pipeline output via RC switch with GPS as backup, then back; then GPS-off missions of increasing distance. Autonomous GPS-denied flight only after the full navigation and recovery system has been independently validated.
**Pass:** smooth switching with no jumps; target reached within the accuracy goal; failsafes proven in the air.

### Track B — Offline VPS / filter prototyping (optional, parallel)
Offline VPS and particle-filter prototyping on the **UAV-VisLoc** dataset, on the laptop only (not the Jetson). It never changes the phase order and never counts as a phase pass: Phases 8 and 9 are still verified on our own recorded flights. UAV-VisLoc has non-commercial terms, so it is used for prototyping only and never in a delivered map package.

### Later stages
- **Stage 2 — Thermal (night):** cross-modal matching with preprocessing (e.g. band-pass/edge representations) and possibly fine-tuning; strict verification; per-frame then sequential validation. Treat as research until measured.
- **Stage 3 — Scanning lidar + DEM terrain matching:** independent absolute source for hills, fog, night and featureless areas; weak over flat terrain. Check payload and power budget.

---

## 9. Data logging specification

Store on NVMe under `~/vnav/logs/` (stills under `~/vnav/stills/`), one folder per run with a run ID, config snapshot and calibration-file versions.

| Category | Contents |
|---|---|
| Camera | Encoded or reduced grayscale frames; timestamps (raw and corrected); sequence numbers; exposure, gain; frame rate; drops |
| IMU / sensors | Raw IMU with timestamps; rangefinder; baro; heading; FC attitude |
| VIO | Pose, velocity, covariance, feature count, health flags, processing time |
| VPS | Per attempt: frame ID, search crop, inliers, inlier ratio, homography residuals, result lat/long, covariance, accepted/rejected + reason, processing time |
| Particle filter | Mean, covariance, Neff, multimodality, gate decisions, injections, resamples |
| Health | State transitions with reasons |
| MAVLink | Everything sent and received, with timestamps |
| FC | DataFlash logs (EKF innovations, GPS, source switches) |
| System | CPU, GPU, memory, temperatures, power mode, throttling, disk space |
| Ground truth | GPS (and RTK if available) |

Rules: never fill the system disk; check free space before each run; record everything needed to replay a run offline.

---

## 10. Safety, legal and configuration rules

**Hardware safety**
- Don't connect the flight controller during camera calibration.
- Never connect or disconnect camera ribbon cables while powered.
- Don't power the Jetson from an unsuitable FC BEC; verify voltage, current and polarity before powering anything.
- No propellers during FC integration and bench testing.
- Never invent pinouts or device paths — use official documentation only.

**Flight safety**
- Never disable FC safety checks to make a test pass.
- Never fly autonomous missions on unvalidated visual navigation.
- Always keep an independent, tested recovery strategy and a safety pilot.
- The FC must never accept invalid or stale estimates as valid.

**Legal (India)**
- Altitude per mission is set by the operator within the company's approvals and the approved camera envelope.
- Follow current DGCA Drone Rules and check the Digital Sky airspace map before each flight.
- Register the drone and hold the required remote pilot certification.
- BVLOS and long-range GPS-denied missions require specific permissions. Test within line of sight.
- Confirm satellite imagery licences permit offline onboard use.

**Configuration lock**
- nvidia-l4t-* and arducam-nvidia-l4t-kernel stay on hold. No `apt upgrade`, firmware flashing, Jetson-IO changes or unholding unless it's a planned, documented procedure that re-verifies the camera afterwards.
- Install CUDA/TensorRT and other packages only when a phase needs them, after verifying compatibility.

---

## 11. Open items and decisions

| # | Item | Decide by |
|---|---|---|
| 1 | Development lens (Arducam 35 mm) recorded; footprint failed at 100–120 m AGL. Production lens chosen against the operating envelope | Development: Phase 2. Production: pre-Phase 7 gate |
| 2 | CSI connector (CAM0/CAM1) | Phase 2 entry |
| 3 | Image quality fixes (clean lens, aperture, lighting) | Phase 2 entry |
| 4 | Storage device and power supply | Phase 3 |
| 5 | IMU source (dedicated vs FC) | Phase 5 |
| 6 | VIO framework (OpenVINS first) | Phase 5 |
| 7 | Use ROS 2 or not (compatibility with Ubuntu 24.04) | Phase 5 |
| 8 | Rangefinder model and range | Phase 6 |
| 9 | Final FC and carrier board | Phase 6 |
| 10 | Keep IMX477 or move to global shutter | Phase 7 |
| 11 | Imagery and DEM source + licence | Phase 8 |
| 12 | Matcher (SuperPoint+LightGlue vs LoFTR) | Phase 8 |
| 13 | Final health thresholds | Phase 12 |
| 14 | Aircraft type and max speed (envelope script output); production camera envelope | Aircraft: before Phase 7. Envelope: Phase 2 Step 7 and pre-Phase 7 gate |
| 15 | Production camera and lens (datasheet-verified candidates) | Pre-Phase 7 gate |

---

## 12. Reference projects and sources

| Reference | What to take from it |
|---|---|
| **ngps_flight** (snktshrma, ArduPilot community) | Integration skeleton: VPS (SuperPoint + LightGlue) + VIO + filter → ArduPilot. Swap its UKF for a particle filter |
| **GeoAnchor** (YusufGUNEL) | Particle filter design, verification logic, wrong-place test, boresight and compass calibration, route match-rate law |
| **LightGlue** (cvg) and **LightGlue-ONNX** (fabio-sim) | Matcher and TensorRT export |
| **OpenVINS** (rpng) | Lightweight VIO candidate |
| **GISNav** | PX4/ROS 2 simulation reference for map-based navigation |
| **WildNav** (TIERS) | Simple offline satellite-matching baseline |
| **FoundLoc** | VIO + foundation-model place recognition without a known start |
| **ArduPilot docs: GPS / Non-GPS Transitions** | EKF3 source sets and switching |
| **UAV-VisLoc dataset** | Real UAV frames with satellite maps for offline testing (non-commercial terms) |

*End of Master Guide v1.0*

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

## MoP v2.0 decisions (23 Nov 2026, operator)

- **C1 Phase 2 pass:** reprojection error below 0.5 px on calibration images AND on held-out images (at least 10 held-out views, straight lines improved). Code: `src/vnav_calib.py` (`passes_bench_criteria`), tests updated.
- **C2 Lens focal lengths:** the MoP values are right. They come from the vendor horizontal FOV: 1.3 mm (110 deg) gives f_px 448.1; 2.2 mm (83 deg) gives f_px 723.4 at 1280 px. The 1.3 mm and 2.2 mm profiles are rebuilt from FOV and note their source. 2.8, 3.6 and 6 mm keep f_mm / 0.003 (agrees with the MoP table).
- **C3 Map resolution:** every profile carries VPS bands for both 0.5 m/px and 1.0 m/px. The map package's real resolution decides at runtime.
- **C4 Simulation paths:** both are kept. The MoP 11.2 Gazebo test uses MAVProxy and iris_runway. The closed loop uses pymavlink.
- **C5 Source switching:** RC switch (RCx_OPTION 90 = EKF_SOURCE_SET, confirmed in source) is configured in SITL during the failsafe and switching tests.
- **C6 Camera SKU:** documentation only. B0223 is the Jetson version; B0224 is not supported on the Jetson.

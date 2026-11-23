# Integration plan: end-to-end system, camera-agnostic, tested in replay and SITL (20 Nov 2026)

**Status:** plan and install proposal only. Nothing is installed. Waiting for your "approved" (Step 1).

## 0. Deliberate deviation from the phase order (recorded)

The Master Guide asks for each phase to pass before the next starts. This plan changes that on purpose:
the whole chain (modules A–H) is built now and tested in replay and simulation. Real hardware, calibration and
operator checks still happen in their own phases and are not skipped.

- Pending operator checks and the calibration of the real camera **stay on the list** (status.md, §5M). They do not block building.
- **Phase 3 stays "pass pending operator batch".** Phase 4 started earlier. Phases 5–13 are built in software only.
- Anything built this way is labelled **SIMULATION, REPLAY, SYNTHETIC or PUBLIC-DATA** and is never presented as a flight result.

## 1. Safety gates (do not change)

1. **Nothing is sent to a real flight controller.** FC work is ArduPilot SITL only. A bench test with propellers
   off needs a separate, explicit approval later.
2. **No flight use** of any part of the system until the Master Guide validation phases (7, 8, 9, 11, 12) pass.
3. Simulation, synthetic and public-data results are labelled as such in every log and report.
4. Every module's output carries a health state. The FC is never given a fix it could not justify (Master Guide 4).

## 2. End-to-end data flow

```
                       OFFLINE (laptop or Jetson, before flight)
 licensed or synthetic imagery + DEM  ──►  [A] map package  (tiles, descriptors, features, metadata, matchability)
                                                     │
 ONLINE (per frame / per sample)                     ▼
 [camera profile] ─► frames (gray, CLOCK_MONOTONIC) ─► [C] VIO ──► pose, velocity, covariance, pose buffer
                                                     │                       │
                                                     │                       ▼
                                                     │          [E] particle filter  ◄── [D] VPS fixes
                                                     │          (predict on VIO, delayed-fix shift via pose buffer,
                                                     │           gate, update, resample, inject, coast)
 [IMU] ─────────────────────────────────────────────►│                       │
 [rangefinder / baro / DEM] ─► AGL ─► [H] envelope check + scale       ▼
                                                     │          [G] health: GOOD / DEGRADED / LOST
                                                     │                       │
                                                     ▼                       ▼
                                              [F] MAVLink GPS_INPUT (5–10 Hz, honest accuracy fields) ──► ArduPilot SITL EKF3
                                                     │
                                                     └── log everything (Master Guide section 9), profile id and calibration version in every run
```

## 3. Modules: purpose, interface, test now, real data later

Coordinate frames: WGS84 for map, GPS_INPUT and missions; local ENU about the takeoff point for filter and VIO
(one conversion library, `src/vnav_geo.py`, already built and tested). Timestamps: CLOCK_MONOTONIC, the time the
measurement was taken, never the arrival time.

| Module | Purpose | Input → Output (message) | Test now | Replaces with real data |
|---|---|---|---|---|
| **H. Camera profile and envelope** | Camera-agnostic config; altitude and speed limits | profile.yaml → `Profile` (intrinsics, config, envelope) | unit tests; nominal profile; synthetic calibration profile | recalibrated profile for the production camera |
| **A. Map package** | Tiles, global descriptors, SuperPoint-class features, DEM, metadata, route matchability | imagery + DEM → `MapPackage` (tile grid, projection, scale, licence, checksum) | synthetic map from our own images (labelled SYNTHETIC); public imagery if licence allows | licensed imagery of the operating area, DEM, route check |
| **C. VIO interface** | Relative motion, metric scale, covariance, health, pose buffer | frames + IMU → `VioSample` (t, pose, vel, cov, flag) | tracker-based odometry on replay and synthetic motion (interim); OpenVINS if feasible | OpenVINS (or chosen VIO) on the real IMU and camera; calibration |
| **D. VPS** | Absolute position from map match, verified | frame + prior → `VpsFix` (t_capture, lat, lon, cov, inliers, reason) | correct-place vs wrong-place test on synthetic map; zero false accepts required | real matcher on licensed map; thresholds on real pairs |
| **E. Particle filter** | Fuse VIO motion with VPS fixes; coast; recover | `VioSample`, `VpsFix` → `Estimate` (mean, cov, Neff, multimodal flag) | fix-removal tests (25/50/75 %), delayed-fix shift, injection | same code, real data; tuning |
| **G. Health monitor** | GOOD / DEGRADED / LOST, reasons, stale-data checks | `Estimate`, envelope, stream ages → `Health` | state machine tests; fault injection | tuned thresholds on flight data (Phase 12) |
| **F. FC interface** | GPS_INPUT with honest accuracy; no-fix when LOST | `Estimate`+`Health` → MAVLink GPS_INPUT | SITL EKF3 tests; stream-stop tests | bench (props off, later approval), then flight phases |

**Interfaces are plain Python dataclasses with explicit fields and units** (no hidden state). Every message has:
`t_capture_monotonic_ns`, `frame` ("ENU" or "WGS84"), `profile_id`, `calibration_version`, `source` ("replay", "synthetic", "sitl", "real").

## 4. What each test uses (now)

| Test source | Used for | Label |
|---|---|---|
| Synthetic renders (ChArUco, texture, known motion) | VIO accuracy, calibration, tracker | SYNTHETIC |
| Our own recorded clips (static page, 20 Nov) | replay determinism, tracker, logging | REPLAY (static) |
| Synthetic map built from our own recorded page imagery | VPS and map builder, zero false accepts | SYNTHETIC |
| Public VIO datasets (see §6) | interim VIO accuracy on real motion | PUBLIC-DATA (licence to confirm) |
| ArduPilot SITL (simulated quadcopter) | GPS_INPUT, EKF3 source switching, failsafes | SIMULATION |

## 5. Proposed install list (ONE approval)

All items are **user-space** (no apt, no sudo, no change to nvidia-l4t-*, no change to the Arducam driver,
no change to `/boot`). Each item is proposed for either the Jetson (J) or the laptop (L).

| # | Item | Why | Size (estimate, unverified) | Method | Ubuntu 24.04 / JetPack 7.2.1 | Where | Touches system or config lock? |
|---|---|---|---|---|---|---|---|
| 1 | **pymavlink** (pip, into a venv `~/vnav/.venv` with `--system-site-packages`) | MAVLink messages for GPS_INPUT, SITL link | < 20 MB | `python3 -m venv --system-site-packages ~/vnav/.venv` then pip (no sudo) | Python 3.12 on this Jetson. Pure Python; compatibility expected, **to confirm on install** | J and L | No. User venv only |
| 2 | **MAVProxy** (same venv) | SITL launch tooling (`sim_vehicle.py`) | < 50 MB | pip into the venv | Same as 1 | L (preferred) | No |
| 3 | **ArduPilot source** (shallow clone to `~/ardupilot`) and **SITL build** | EKF3 test bed. Only ArduPilot SITL; no flight code | several GB with submodules (unverified) | `git clone --depth 1`, then waf build in `~/ardupilot` | Ubuntu 24.04 build deps are needed. The official prereqs script uses **apt** (system change). **Do not run it on the Jetson without a separate approval.** | **L (recommended)** | Build deps via apt on the laptop only. Jetson: no |
| 4 | **OpenVINS** (source build in `~/openvins`, no ROS 2) | Production-grade VIO (Module C) | < 500 MB source; build deps: Eigen, OpenCV, Boost (apt on laptop) | cmake build in `~` | Ubuntu 24.04 and ROS 2 Jazzy status **open** (phase5 note). A non-ROS build is to be confirmed | **L** | Build deps via apt on the laptop only |
| 5 | **Matcher libraries** (PyTorch CPU, LightGlue, SuperPoint weights) | Module D matcher | PyTorch CPU ~ 0.7 GB; weights < 100 MB | venv on the laptop | PyTorch on Jetson needs NVIDIA wheels (CUDA). **Not on Jetson now** (Phase 10 controlled install) | **L** | No (laptop) |
| 6 | **Public test datasets** (see §6) | Real motion for VIO and VPS | 1–5 GB each | download to `~/vnav/data/public/` (not the system disk without a size check) | n/a | L (stored on the Jetson only if the size fits our guard) | No |

**Already present, needs nothing new:** Python 3.12, NumPy 1.26.4, SciPy 1.11.4, OpenCV 4.8.0 with GStreamer,
PyYAML 6.0.1, PIL 10.2.0, PyGObject (GStreamer bindings). Module A (tiles, mercator), Module E (particle filter) and
Module G (state machine) need **no install**.

**Why some items go on the laptop:** SITL and OpenVINS builds need apt build dependencies, and PyTorch GPU work
belongs in Phase 10. The Jetson keeps the configuration lock and the 8 GB memory budget.

**Confirmed not affected by this list:** none of the items touches `nvidia-l4t-*`, the Arducam driver, `/boot`,
Jetson-IO or the apt configuration on the Jetson. Items 3 and 4 need apt only on the laptop.

**Approval needed for:** items 1 and 2 on the Jetson (user venv, pip only). Items 3, 4 and 5 are laptop work
and need no Jetson action. If you want any of 1–2 on the Jetson now, say so.

## 6. Test data: sources and licences

| Dataset / source | What it gives | Licence (status) | Company R&D use |
|---|---|---|---|
| **EuRoC MAV** (ETH Zurich) | Stereo + IMU, MAV indoor/outdoor, ground truth | **Open. Licence not confirmed from search** (dataset DOI 10.3929/ethz-b-000690084, ETH Research Collection). Read the rights field before use | Likely fine for R&D, to confirm |
| **TUM VI benchmark** (TUM CVG) | Visual-inertial, hardware-synchronised, 20 Hz images, 200 Hz IMU, ground truth in some sequences | **Licence not confirmed from search.** Read the dataset page licence before use | To confirm |
| **UAV-VisLoc** (aerial frames with satellite maps) | Real UAV frames + satellite maps for VPS testing | **Non-commercial terms** (already flagged in the Master Guide and status.md). Use for laptop prototyping only, never in a delivered map package or product | **Not usable for company products.** Research only if the company's use is non-commercial. Ask before use |
| **Copernicus Sentinel-2** (ESA) | Free satellite imagery, 10 m per pixel | Free and open under the Copernicus licence. Attribution required. **10 m is too coarse for VPS** (needs 0.5–1 m/px, Module D) | Usable for route-scale tests and for the licence trail. Not for the matcher |
| **EOX Sentinel-2 Cloudless** | Sentinel-2 mosaic | Terms changed: non-commercial CC BY-NC-SA 4.0; commercial needs an EOX licence. **Check the current version before use** | Commercial use needs a licence |
| **Own recorded imagery** (our lab and flights) | Real camera data, our calibration | Our own | Yes |
| **Synthetic maps and motion** (built here) | VPS, VIO, E, G, F tests | Ours | Yes, labelled SYNTHETIC |

**Licensed imagery for the operating area (production):** not chosen. This is a procurement and legal step (Master Guide
section 10: "use satellite imagery only under a licence that permits offline onboard use"). The plan builds the
pipeline now with synthetic maps, and the real map package is a later step with a licence decision.

## 7. Module build order and what "done" means

For each module: code, unit tests, one replay or simulation test, a short result note, commit. A module is **done**
when its tests pass and its test result is in `status.md`. Real-data accuracy comes later.

1. **H** profile and envelope (already largely built; tests exist).
2. **A** map package builder on synthetic imagery (tiles, mercator projection, descriptors, matchability score, metadata).
3. **D** VPS on the synthetic map: correct-place vs wrong-place test. **Zero false accepts** is the requirement.
4. **C** VIO interface. Interim tracker-based odometry first, behind the interface. OpenVINS later if the laptop build works.
5. **E** particle filter with the delayed-fix shift, gating, injection and coasting. Fix-removal tests 25/50/75 %.
6. **G** health monitor and envelope rules.
7. **F** MAVLink GPS_INPUT: message fields, rates, honest accuracy. SITL EKF3 source config and failsafe tests.
8. **End-to-end demo:** replay or simulated flight → full chain → SITL EKF3 follows the estimate. Then remove fixes and stop the stream to show the failsafes. Log everything (Master Guide section 9).

## 8. Known gaps in the plan (to close before the end-to-end demo)

- ArduPilot's official pages for GPS_INPUT and EKF3 external-navigation parameters were **not confirmed** in search.
  Parameter names must be checked on the installed SITL version before use (Master Guide 6, Module F).
- OpenVINS on Ubuntu 24.04 without ROS 2 is **open** (see phase5 note).
- The licence fields of EuRoC and TUM VI are **open** until read on the primary pages.
- The VIO and VPS accuracy on real motion are unknown until public or own flight data is tested.

## 9. Decision requested

Reply **"approved"** to proceed with: items 1 and 2 on the Jetson (user venv, pip only), and items 3–5 on the laptop
(each step shown to you before it runs). Reply with changes if you want a different list.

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

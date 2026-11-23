# Procurement list (research only, 20 Nov 2026). No purchases, no installs.

**How to read this list.** Each value is labelled:
- **verified**: from an official or vendor page shown in search results (named in the row).
- **partial**: from a forum, reseller or third-party page. Check before buying.
- **open**: not found. Must be checked on the datasheet or vendor page before any purchase.

Search results can't be opened in full here, so datasheet tables were not read directly. Treat every number as a starting point. Prices are vendor listing prices seen in search results, in USD unless stated. **India availability: not found for any item.**

## Blocking map (which phase each item blocks)

| Item | Long-lead? | Blocks |
|---|---|---|
| Production camera + lens, with JetPack 7.2.1 driver proof | **Yes** (driver risk) | Phase 2 calibration of the flight camera, Phase 5 VIO, Phase 7 flights |
| IMU source decision (dedicated IMU vs FC IMU) | Medium (shipping + wiring) | Phase 5 gate |
| NVMe SSD | Low | Repeat of the logging pass (Phase 3). Does not block Phase 4 |
| Rangefinder (downward) | Medium | Phase 6 (AGL). Scale for VPS/VIO in Phase 7 |
| GPS module for ground truth | Low | Phase 6 ground truth and backup |
| Cube Orange+ carrier board (already in hardware list) | Medium | Phase 6 |

## a) Production camera and lens

**Requirement recap (Master Guide 2.3.3, Module H).** The VPS footprint must be at least 200 m wide. With the
IMX477 in mode 2 the active width is 5.95 mm, so the footprint is W = 0.99 × h at focal length 6 mm. A 6 mm lens
therefore gives 200 m at about 202 m AGL. The VPS upper limit at 1 m/px is 1,935 m for 6 mm (f_px = 6/0.0031). This
matches the envelope you gave (about 200 m to about 1.9 km). A global-shutter sensor needs its own width
calculation.

| Candidate | Sensor / shutter | Resolution, rate | Lens / FOV | Jetson driver (JetPack 7.2.1?) | Price | Status |
|---|---|---|---|---|---|---|
| **A. Arducam AR0234 M12 global shutter (color), MIPI CSI** | AR0234 sensor, **global shutter** | Resolution and rate: **open** | M12 mount: lens **open** (must be chosen for ~6 mm) | Arducam lists it for Orin Nano / Orin NX on **JetPack 6.0** (partial). **JetPack 7.2.1: open** | $109.99 (verified, Arducam listing) | Best-documented global-shutter CSI option found. Needs the JP 7.2.1 check and a lens |
| **B. Arducam xISP AR0234 (onboard ISP)** | AR0234, **global shutter**, external ISP | Open | M12 mount | Tested on **JetPack 6.1 (L4T 36.4)** (partial). Works **only on CAM1 on Orin Nano** (verified, listing text) | $139.99 (verified) | Our IMX477 is on CAM0, so this would need the ribbon moved to CAM1. A port change is a physical operator step |
| **C. Leopard Imaging LI-IMX296-MIPI-M12 (mono), MIPI CSI** | Sony IMX296, **global shutter** | 1440 × 1080, **up to 60 fps** (verified, FRAMOS sensor page) | M12 lens included (partial, listing) | **No official NVIDIA support.** Community driver tested on JetPack 6.2.2 (partial, unofficial). **JetPack 7.2.1: open** | $279 (verified, Leopard listing) | Highest risk on drivers. Monochrome suits VO well |
| D. Vision Components MIPI CSI-2 driver (IMX264 / IMX296 modules) | Global shutter sensors | Open | Open | Driver lists **L4T 36.2** on Orin Nano (JetPack 6, **experimental**) (partial) | Open | Driver option, not a camera. Ask vendor for JP 7 status |
| E. Current IMX477 (reference, our camera) | Rolling shutter | 4056 × 3040 full, mode 2 1920 × 1080 @ 60 fps (verified in our Knowledge Base) | 6 mm CS lenses exist (Arducam B0280 kit: F1.2, listed 65° H) (partial) | Working on JetPack 7.2.1 (verified in our Knowledge Base) | Open (we already own it) | Reference only |

**Lens for 6 mm.** Arducam sells **CS-mount** 6 mm lenses (listing: F1.2, back focal length 7.53 mm). Its M12 lens
is 3.9 mm (listing). **No 6 mm M12 lens was found.** Mount choice depends on the camera: A and B use M12, so they
need an M12 6 mm lens, which is **open**. The listed 65° horizontal FOV is inconsistent with the 5.95 mm mode-2
width (about 53°). Confirm the FOV on the lens datasheet.

**Top pick (camera): open.** The global-shutter options each have a driver risk for JetPack 7.2.1 that must be
checked before purchase. Recommended next step: ask Arducam and Leopard in writing whether their drivers support
JetPack 7.2.1 / L4T R39.2.1, and request the M12 6 mm lens datasheet. Do not buy before that reply.

## b) IMU for VIO

Target (Master Guide Phase 5): IMU at a high rate with a timestamp path we can measure. Rates here are datasheet
values where verified; otherwise open.

| Option | Rate | Noise | Interface | Timestamp / sync | Jetson support | Status |
|---|---|---|---|---|---|---|
| **1. TDK ICM-42688-P** (6-axis) | Gyro up to 8 kHz, accel up to 32 kHz (partial: third-party overview) | Open | I3C, I²C, SPI; 2 kB FIFO (partial) | FSYNC pin and FIFO timestamp (partial: driver docs and TDK forum; datasheet section **not read**) | No Jetson driver confirmed. SPI/I²C is standard. **Open** | Good candidate on paper. Verify the FSYNC timing and the TDK datasheet v1.9 (TDK product page) |
| **2. Bosch BMI088** (6-axis) | Output rates 12.5 Hz to 2 kHz, 2 kHz with 230 Hz bandwidth confirmed by Bosch engineer (partial) | Gyro 0.014 °/s/√Hz typical (verified: Bosch product page). Accel 175 vs 230 µg/√Hz in two sources (conflict: check datasheet revision) | I²C and SPI, selected by PS pin (verified: Bosch datasheet snippet) | Hardware sync pin: **open** | No Jetson driver confirmed. **Open** | Good noise figure for gyro. Check accel figure and sync options |
| **3. Industrial tactical IMU with sync pin** | Open | Open | Open | Open | Open | **Not researched yet.** Add a third candidate after the first two are checked |

**Verifying the Cube Orange+ IMU path instead (no purchase needed):**
1. Set the MAVLink stream rate for raw IMU messages on the installed ArduPilot firmware. Parameter names are in the
   `SRn_*` stream group. Confirm the exact names in the ArduPilot parameter docs for that firmware.
2. Measure the achieved message rate on the ground link (bench, props removed).
3. Measure timestamp quality with TIMESYNC: offset, jitter and drift over 10 minutes.
4. Compare the required rate with the VIO framework needs once OpenVINS is checked (see `docs/phase5_decision_note.md`).
Forum reports (partial) suggest about 40 Hz. That is the figure to beat, not a measurement.

## c) NVMe SSD

| Item | Status | Source |
|---|---|---|
| M.2 **Key-M, 2280**, PCIe **3.0 x4** (the storage slot) | verified (NVIDIA Orin Nano developer kit hardware spec page) | [NVIDIA hardware layout](https://developer.nvidia.com/embedded/learn/jetson-orin-nano-devkit-user-guide/hardware_spec.html) |
| M.2 Key-E 2230 (PCIe x2) is used by the wireless module | verified (NVIDIA hardware layout) | same |
| Carrier board pin and electrical details | open. NVIDIA's carrier board specification PDF was not read | NVIDIA Jetson download center |

| Drive | Spec | Status | Price |
|---|---|---|---|
| **Samsung 980 PRO** (M.2 2280) | PCIe **Gen4** x4, NVMe 1.3c. Sequential read up to 7,000 MB/s and write up to 5,000 MB/s on the 1 TB model (verified: Samsung datasheet Rev 2.1) | Works in a Gen3 x4 slot, at Gen3 speed (partial, standard PCIe behaviour). Our logging needs only 15.5 MB/s, so the speed limit does not matter. Check the driver on JP 7.2.1 | Open |
| **WD SN770** (M.2 2280) | **Open**: no official spec found | Open | Open |

**Top pick (NVMe): Samsung 980 PRO, 1 TB.** Verified datasheet and well known. Second candidate: open (WD SN770
not verified). Check the NVIDIA forum for JetPack 7.2.1 compatibility reports on the chosen drive.

## d) Rangefinder (downward) and GPS (ground truth)

**Rangefinders (ArduPilot landing page and Benewake docs, partial to verified):**

| Option | ArduPilot support | Parameters (from ArduPilot wiki, partial: check firmware) | Range, rate, price | Status |
|---|---|---|---|---|
| **1. Benewake TFmini Plus** | Verified: ArduPilot has a dedicated page (`common-benewake-tfmini-lidar`) | UART: `RNGFND1_TYPE = 20` with `SERIALn_PROTOCOL = 9`. I²C: `RNGFND1_TYPE = 25` | Range, rate, price: **open** | Good option, with I²C and UART modes |
| **2. Benewake TF-Luna** | Verified: ArduPilot page covers TF-Luna under the TF02 family | `RNGFND1_TYPE = 27` (wiki) vs `20` (Benewake guide). **Conflict. Check the installed firmware** | Range, rate, price: **open** | Similar class. The parameter conflict must be resolved |

Note: our Phase 6 requirement is a downward rangefinder with its range covering the takeoff and landing altitudes.
Choose the range after the operating-envelope limits are known.

**GPS modules (ground truth and backup):**

| Option | ArduPilot support | Chipset | Status |
|---|---|---|---|
| **1. CubePilot HERE 4** | ArduPilot integration is mentioned by a reseller (partial). The ArduPilot docs page was **not found**. Verify on docs.cubepilot.org | u-blox NEO-F9P (reseller, partial). An M10 variant was raised in discussion: **not confirmed** | Open price. CAN (DroneCAN). Only one CAN port works in current firmware (partial, manual) |
| **2. CubePilot HERE 3 / 3+** | ArduPilot docs list it as a DroneCAN RTK GPS/IMU/compass (partial, search snippet) | u-blox M8P (manual, partial). Not M10 | Open price. Known from our Cube Orange+ setup discussion (forum reports of no-fix issues, partial) |

Note: a GPS with a u-blox M10 would be a separate candidate. None was confirmed in ArduPilot's docs in this search,
so it is not listed as a top pick.

**Top picks (rangefinder and GPS): open.** Rangefinder: TFmini Plus (verified ArduPilot page, I²C and UART) for
the first build, with range and price to be checked. GPS: HERE 4 if its ArduPilot docs page confirms support.
Otherwise HERE 3+.

## Open items to close before any purchase

1. Camera: driver support for JetPack 7.2.1 from Arducam and Leopard (written reply). M12 6 mm lens datasheet with
   FOV and distortion. Sensor datasheets (resolution, frame rate, pixel size) for AR0234 and IMX296.
2. IMU: datasheet read for ICM-42688-P FSYNC timing and BMI088 accel noise (revision check). Third candidate.
3. NVMe: WD SN770 datasheet or a replacement second candidate. NVIDIA carrier board specification PDF for the slot
   pinout (read-only, for the record).
4. Rangefinder: TF-Luna type number on the installed firmware. TFmini Plus range and rate on the datasheet.
5. GPS: ArduPilot docs page for HERE 4 and M10 modules.
6. India availability and prices for all of the above (none found in this search).


**NVMe now urgent (20 Nov 2026).** The system disk is at about 70% and the venv, SITL build and datasets need several GB. NVMe moves from "low lead time" to **urgent**. Buy first; it blocks logging beyond short tests.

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

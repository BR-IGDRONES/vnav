# Next phase plan (written 27 Nov 2026, planning only)

Status: **proposal.** Nothing in this file has been run. No hardware is connected for it, no package is installed for it, and nothing is sent to a flight controller. Every step that touches hardware needs the operator to act and confirm first.

Labels used: SIM (simulation), SYNTH (synthetic data), REAL (flight or bench data, needs the operator), VERIFIED / OPEN as in `docs/knowledge_base.md`.

## 0. Where the project stands (27 Nov 2026)
- Simulation chain works end to end (SIM): nominal route, landing, failsafe; soak 30 of 30 nominal complete, 0 EKF failsafes; consolidated code; see `docs/results_summary.md`.
- OpenVINS built and measured on its own simulator (feature points) and on synthetic images with a simulated IMU. Not in the pipeline (`docs/openvins_install_record.md`).
- Camera: OV9281 (Arducam B0223) streams GREY 1280×800 at about 80 fps. **Uncalibrated.** Lens focal length pending. Exposure units not verified.
- Open safety items: S-2 (18 m EKF step when fixes resume), S-1b (dataflash stops at 352.5 s), filter too wide at high removal.

## 1. Test-site day (first real data)

Goal: get real imagery and GPS to test the map and VPS code. No autonomous flight.

1. **Own orthomosaic (ground-based, no flight yet).** Operator flies a mapping grid over the test site (DGCA rules, visual line of sight, safety pilot). Plan: 80–100 m AGL, 70–80 % forward and 60–70 % side overlap, per-image GPS in EXIF or a log. Process on a PC (OpenDroneMap, Docker route), not on the Jetson (see `docs/imagery_sources_india.md`). Output: GeoTIFF with its CRS and metres per pixel, plus source, date and checksum in the map metadata.
   - Needs first: the camera calibration (see §5) or at least a recorded lens/focal value, so the orthomosaic geometry is right.
2. **Downward test flight with per-frame GPS.** A short manual flight over the same site, camera recording with a timestamp per frame and a GPS log at the same clock. Purpose: real footage to check the VPS and the timing, not navigation. Recording only.
   - Needs first: a logging path that does not drop frames (NVMe is not installed; the system-disk logger passed 180 s with 2 frames missing, `docs/status.md` §5H). Keep clips short until NVMe is in.
3. **Real-footage VPS.** Run `scripts/footage_vps.py` on the downward flight against the orthomosaic. Output: fixes.csv and summary.json, error versus the logged GPS per frame. This is the first real test of the matcher, and it is labelled REAL, offline.

Pass to move on: VPS fixes on real footage, with error stated against the logged GPS, median and p95, and the failure rate. No pass criterion is set here; the Master Guide criteria apply.

## 2. OpenVINS: IMU decision (Phase 5)

Question: which IMU feeds OpenVINS on the aircraft, and at what rate and timing?

Options (both OPEN until measured):
- **(a) Cube Orange+ IMU over MAVLink.** Forum figures for the raw sensor stream are about 40 Hz (SR2) and near 50 Hz (PX4), unverified. Likely too low for typical VIO (`docs/phase5_decision_note.md`). Timing over MAVLink is also not hardware-synchronised with the camera.
- **(b) Dedicated IMU read directly on the Jetson.** Rate and timestamp source to be checked before any purchase. Preferred if (a) is below the needed rate.

Bench test (before any decision), with **propellers off** and the flight controller receive-only:
1. Read the Cube Orange+ IMU stream over MAVLink (no commands sent, no parameters changed). Record the message rate and timestamps. Pass: rate and jitter measured and reported.
2. Measure the dedicated IMU, if chosen, with the same clock method.
3. Record the IMU noise (Allan variance or equivalent) for the chosen IMU. This goes into the OpenVINS IMU file (`docs/openvins_install_record.md` §3d).

Safety: no flight controller parameter changes, no arming, no motor outputs. Any MAVLink connection needs the operator to connect the hardware and approve the step.

## 3. Shadow-flight hardware
Shadow flight = the system runs on the aircraft's real data but does not control it. Hardware needed (from `docs/status.md` §2.1 and `docs/procurement.md`):

| Item | Why | Status |
|---|---|---|
| NVMe SSD (M.2 Key-M 2280, PCIe 3.0 ×4 carrier slot) | Raw logging at 15.5 MB/s needs it; the system disk is not enough for long runs | Slot type verified (NVIDIA hardware spec); drive and carrier not bought |
| Vibration-isolated camera mount | Motion blur and rolling-shutter-like effects; OV9281 is global shutter, so less critical than the IMX477 | Not designed |
| Flight-grade Jetson power | Never power the Jetson from an unsuitable FC BEC; verify voltage, current and polarity first | Power supply label not yet recorded (operator, item 9 of the checklist) |
| FC UART link to the Jetson | GPS_INPUT and telemetry; the Cube Orange+ needs a carrier board to expose ports | Carrier board to be confirmed |
| Downward rangefinder | Height above ground for scale; TF-Luna model number conflicts between sources (check the installed firmware) | Open |

Shadow-flight pass: the system runs for a full flight on real data, its outputs logged next to the autopilot's, with no effect on the aircraft. Labels: REAL, shadow.

## 4. Automatic calibration (camera-agnostic)
Main path: online estimation of intrinsics, distortion, camera-IMU extrinsics and time offset, with a convergence check before any value is trusted, and a boresight and scale check against VPS. Chart calibration (`docs/calibration_ov9281.md`) is the fallback.

Steps:
1. Build the online estimator on synthetic data first (SYNTH), with known truth, and check it recovers the injected values.
2. Test on the bench with the chart (REAL): compare the online result with the chart result on the same camera.
3. Only then fly-test, on the test-site day, with the safety pilot.

Pass: the online result matches the chart result within the stated tolerance on the bench, and it converges within a fixed number of frames on synthetic data. Tolerances to be set when the chart results exist (no numbers are invented here).

## 5. Exposure-unit measurement and lens
- **Exposure units (OV9281):** mains-flicker sweep on the camera (method in `docs/exposure_units.md`). Operator sets up the lights; code only reads and logs. Result goes into the knowledge base only after the operator approves.
- **Lens focal length:** pending the operator's lens answer. Calibration measures it; the datasheet value is not assumed (`docs/knowledge_base.md`).

## 6. Still-open items (one line each, with the plan)
- **S-2, 18 m step on fix re-acquisition:** run the step test on a dedicated run with an injected step at a set time; check the EKF and the commanded position.
- **S-1b, dataflash stops at 352.5 s:** add a logging-health check (writes per second) to the runner; check the SD write path during long runs.
- **Filter width (too wide at 50 and 75 % removal):** re-fit on real flight data (Phase 7–9). No tuning before then.
- **Image VIO in simulation:** replace the VIO error model with image-based VIO behind the same interface; full-rate rendering, solo runs only.
- **Lens focal length:** pending the operator's answer; calibration measures it.

## 7. Safety rules carried into every step
- Nothing is sent to a real flight controller without a separate, approved bench procedure (props off).
- No configuration-lock changes (apt upgrades, nvidia-l4t, Arducam packages, kernel, `/boot`).
- No new packages without showing the operator first.
- At least 8 GB free on the system disk before long recordings.
- Results are labelled SIM, SYNTH, REAL or shadow. Knowledge base changes only after "approved".
- Autonomous flight with unvalidated visual navigation is not recommended. A safety pilot and an independent recovery strategy are required for all test flights.

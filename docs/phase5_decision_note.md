# Phase 5 decision note: VIO framework and IMU source (research only, 20 Nov 2026)

**Status:** research note. No installs, no configuration changes, no hardware. Every claim is labelled
**verified** (official source read), **partial** (forum or third-party source only), or **open** (not found).
The decision is not final until measured on the real camera and FC (Phase 5 pass criteria).

## 1. Platform: JetPack 7.2.1 / Ubuntu 24.04 / ROS 2

| Item | Status | Source |
|---|---|---|
| JetPack 7.2 brings Ubuntu 24.04 and kernel 6.8 to Orin, Jetson Linux 39.2 | partial (NVIDIA archive page, third-party summary) | [NVIDIA JetPack 7.2 notes](https://developer.nvidia.com/embedded/jetpack/downloads/archive-7.2.md) |
| JetPack 7.2.1 has no SD card image for Orin Nano Developer Kit; use the unified ISO | partial (NVIDIA release notes) | [NVIDIA JetPack 7.2.1 notes](https://developer.nvidia.com/embedded/jetpack/downloads/archive-7.2.1.md) |
| ROS 2 Jazzy recommended for JetPack 7.2.1 / Jetson Linux 39.2.1 on Ubuntu 24.04 | partial (NVIDIA forum reply) | [NVIDIA forum: ROS 2 Jazzy with JetPack 7.2.1](https://forums.developer.nvidia.com/t/is-ros2-jazzy-the-correct-version-to-use-with-jetpack-7-2-1-ubuntu-24-04/382439) |
| Isaac ROS 4.6 lists Orin with JetPack 7.2; packages target ROS 2 Jazzy; its compatibility matrix names R39.2.1 for the board but R39.2.0 in one check | partial (third-party guide) | [Isaac ROS 4.6 on Orin](https://openelab.io/blogs/learn/isaac-ros-4-6-jetson-orin-jetpack-7-2) |
| Orin Nano-specific ROS 2 steps | open (the guide's setup tab is written for AGX Orin) | — |

**Note on ROS 2:** the Master Guide says ROS 2 only if it gives a practical benefit. A standalone OpenVINS build
(without ROS) is preferable if the upstream project supports it. Check before deciding (see §2).

## 2. VIO framework: OpenVINS

| Item | Status | Source |
|---|---|---|
| OpenVINS (`ov_msckf`) runs under ROS 2 with launch files (example: `subscribe.launch.py`) | verified (official tutorial) | [OpenVINS ROS 2 tutorial](https://docs.ros.org/en/api/ov_core/html/gs-tutorial.html) |
| Installation via Docker, with per-version Dockerfiles | partial (official docs; exact Ubuntu 24.04 variant not found) | [OpenVINS Docker guide](https://docs.ros.org/en/api/ov_core/html/dev-docker.html) |
| **Rolling-shutter support** | partial: ModalAI's build describes per-camera rolling-shutter states. Upstream `rpng/open_vins` support **not confirmed** | [ModalAI OpenVINS docs](https://docs.modalai.com/open-vins/) |
| Ubuntu 24.04 / ROS 2 Jazzy compatibility of OpenVINS | **open**. Only an anecdotal ROS 2 Iron report found | [OpenVINS ROS index](https://index.ros.org/p/ov_msckf/) |
| Integration with ArduPilot discussed in community | partial (forum thread) | [ArduPilot forum: OpenVINS with ArduPilot](https://discuss.ardupilot.org/t/integrating-openvins-with-ardupilot/143456) |

**Actions before any install (needs your approval):**
1. Read the upstream `open_vins` README and its Dockerfiles for Ubuntu 24.04 and ROS 2 Jazzy.
2. Search the upstream repository for rolling-shutter configuration options (line delay, per-camera). If absent,
   measure the rolling-shutter error in Phase 7 recordings (Master Guide 2.3.2).
3. Decide whether a non-ROS build is available. If not, ROS 2 Jazzy in a container is the fallback.

## 3. IMU source: Cube Orange+ over MAVLink vs dedicated IMU on the Jetson

The Master Guide needs well-timed IMU data at a rate suitable for VIO. Rates and timestamps must be measured,
not assumed.

| Item | Status | Source |
|---|---|---|
| Cube Orange+ IMU streamed via MAVLink reached about 40 Hz with `SR2` raw sensors set | partial (one user report; exact post not confirmed, the thread appeared in search results) | [ArduPilot forum: stream rate](https://discuss.ardupilot.org/t/message-rate-is-not-increasing-through-request-data-stream/102809) |
| ArduPilot caps stream rates at about 80% of the main loop (400 Hz loop, so about 320 Hz) | partial (forum claim; exact post not confirmed, thread listed in search results) | [ArduPilot forum: IMU over 50 Hz](https://discuss.ardupilot.org/t/increase-imu-stream-rate-over-50-hz/48438) |
| On PX4, HIGHRES_IMU / RAW_IMU stayed near 50 Hz even when requested at 200 Hz | partial (PX4 user report; different firmware) | [PX4 forum: IMU above 50 Hz](https://discuss.px4.io/t/unable-to-increase-imu-message-rate-beyond-50-hz-on-pixhawk-6c-with-px4/44551) |
| Stream group and rate parameters (`SRn_RAW_SENS`, `SRn_*`) control raw sensor messages | partial (forum thread; exact post not confirmed). **Confirm the exact parameter names on the installed ArduPilot version** | [Blue Robotics forum: SCALED_IMU2 / RAW_IMU](https://discuss.bluerobotics.com/t/scaled-imu2-and-raw-imu-acceleration-readings-on-bluerov2-r4/19355/10) |
| IMU timestamp quality over MAVLink (time_boot_ms of the FC, not Jetson clock) | open. Needs measurement with TIMESYNC (Phase 6) | — |

**Assessment (provisional):** the FC IMU over MAVLink appears to be limited to tens of hertz in practice, which is
below what a VIO front end typically wants for high-rate propagation. It also adds a link delay and a clock
offset that must be measured. A **dedicated IMU** rigidly mounted with the camera, read directly on the Jetson,
gives a known rate and timestamp path, with the cost of wiring, mounting and camera–IMU calibration.

**Decision rule (to apply in Phase 5, with measurements):**
- Measure the achieved IMU rate, the jitter of the timestamps and the latency for both sources on the bench.
- Choose the dedicated IMU if the FC path does not reach the rate and jitter needed by the VIO framework.
- Do not choose either source on the basis of forum numbers alone.

**Dedicated IMU candidates:** **open**. Parts and their specifications (rate, interface, noise, timestamp
options, voltage) must be checked on the manufacturer datasheets before any purchase. No part is recommended
in this note.

## 4. Wiring and safety (for Phase 6)

- The Cube Orange+ telemetry port, its voltage levels and pinout must be taken from official CubePilot / ArduPilot
  documentation only. Nothing in this note is a pinout.
- A dedicated IMU on the Jetson needs a bus (I²C or SPI) on the carrier board. Its pins, voltage and device path
  must be verified from NVIDIA's carrier-board documentation before wiring. Nothing is wired without approval.

## 5. Open items and next steps

1. Read the upstream OpenVINS README and Dockerfiles for Ubuntu 24.04 and ROS 2 Jazzy (no install).
2. Confirm rolling-shutter support upstream.
3. Confirm the ArduPilot stream parameters and the achieved IMU rate on the installed firmware (Phase 6, bench, props off).
4. Shortlist dedicated IMU parts from datasheets, with rate, interface and timestamp options.
5. Measure both sources on the bench and decide (Phase 5 gate).

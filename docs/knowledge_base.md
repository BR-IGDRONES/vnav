# Visual Navigation System – Knowledge Base

**Project:** GPS-denied visual navigation for UAV
**Last updated:** 26 November 2026 (OV9281 navigation camera added; IMX477 now bench camera)
**Covers:** Jetson + camera platform (verified in Phase 1)

---

## 1. Quick reference

| Item | Value |
|---|---|
| Companion computer | Jetson Orin Nano Super Developer Kit, 8 GB |
| Software | JetPack 7.2.1 · L4T R39.2.1 · Ubuntu 24.04.5 · kernel 6.8.12-tegra |
| Power mode | 25W |
| Navigation camera | **Arducam OV9281 (B0223, Jetson version)**, global shutter mono 1280×800, `/dev/video0`, V4L2 path (§11). Uncalibrated |
| Bench camera | Arducam IMX477 HQ (12.3 MP, rolling shutter, CS mount). **Not detected in the current boot configuration** (§2.2, §4.1) |
| Working mode | **Mode 2: 1920×1080 @ 60 fps** |
| Frame delivery | 60.00 fps, 0 dropped frames, 16.666 ms interval |
| Peak temperature (camera load) | 52.3 °C |
| Flight controller | **CubePilot Cube Orange+** (primary) · CUAV X7+ (alternative) · ArduPilot |

---

## 2. Hardware

### 2.1 Jetson

| Property | Value |
|---|---|
| Board | Jetson Orin Nano Engineering Reference Developer Kit Super |
| Module | P3767-0005 (Orin Nano 8 GB, developer-kit module) |
| Carrier board | P3768-0000 |
| Memory | 8 GB |
| AI performance | Up to 67 TOPS |
| Active power mode | 25W (nvpmodel ID 1) |

### 2.2 Camera

| Property | Value |
|---|---|
| Product | Arducam for Raspberry Pi HQ Camera, with C-CS adapter and tripod mount |
| Sensor | Sony IMX477 |
| Resolution | 12.3 MP (4056 × 3040 native; 4032 × 3040 via driver) |
| Pixel size | 1.55 µm × 1.55 µm |
| Optical format | 1/2.3" (7.9 mm diagonal) |
| Shutter | Rolling shutter |
| Output | RAW10 Bayer, RGGB (`RG10`) |
| Interface | MIPI CSI-2, 22-pin ribbon |
| Lens mount | CS (C-mount via C-CS adapter) |
| Analog gain | 1× – 22.25× |
| Exposure | 13 µs – 684 ms |
| Kernel name | `imx477 10-001a` (I²C bus 10, address 0x1A) |

### 2.3 Flight controllers available

| Flight controller | Processor | IMUs | IMU vibration isolation | IMU heating | Barometer | Firmware | Class |
|---|---|---|---|---|---|---|---|
| **CubePilot Cube Orange+** | STM32H757, 1 MB RAM | 3 (triple redundant) | Yes, 2 of 3 IMUs mechanically isolated | Yes, temperature-controlled | 2 (redundant) | ArduPilot, PX4 | Professional autopilot (needs carrier board) |
| **CUAV X7+** | STM32H743, 480 MHz, 2 MB flash, 1 MB RAM | 3 | Yes, internal shock absorption | Yes | Redundant | ArduPilot, PX4 | Professional autopilot (modular core + baseboard) |
| Zerodrag Strix H7 | STM32H743 | 2 × ICM42688P | Not specified by vendor | Not specified by vendor | DPS310 | Betaflight, INAV, ArduPilot (vendor-stated) | FPV-class, 30.5 × 30.5 mm |
| DakeFPV H743 | STM32H743 | To be verified | To be verified | To be verified | To be verified | ArduPilot support to be verified | FPV-class |

### 2.4 Flight controller selection

| Role | Controller | Reason |
|---|---|---|
| **Primary** | **CubePilot Cube Orange+** | Triple IMUs with vibration isolation and temperature control give the cleanest, most stable inertial data for the ArduPilot EKF when fusing external (visual) navigation. Redundant barometers and power. Widely used with companion computers |
| Alternative | CUAV X7+ | Same class: triple IMUs, shock absorption, IMU heating, ArduPilot support |
| Bench / development use | Zerodrag Strix H7, DakeFPV H743 | Lighter FPV-class boards; no IMU isolation or heating specified. Suitable for early MAVLink link tests, not preferred for GPS-denied navigation |

Final confirmation in Phase 6: carrier board and connectors on hand, free UART for the Jetson link, ArduPilot firmware version, and power arrangement.

### 2.5 Other system hardware

| Item | Value |
|---|---|
| IMU for VIO | To be selected in Phase 5 (dedicated IMU on the Jetson, or flight-controller IMU via MAVLink, evaluated on rate and timing) |

---

## 3. Software stack

| Component | Version |
|---|---|
| JetPack | 7.2.1 |
| Jetson Linux (L4T) | R39.2.1 (GCID 46758480) |
| Ubuntu | 24.04.5 LTS (noble) |
| Kernel | 6.8.12-1021-tegra (OOT modules) |
| Camera driver | `arducam-nvidia-l4t-kernel` 6.8.12-tegra-39.2.1-20260929103746 (installed 25 Nov 2026; held 26 Nov 2026). Earlier IMX477 package 6.8.12-tegra-39.2.1-20260824170248 is no longer the installed version |
| Camera stack | libargus (`nvarguscamerasrc`), V4L2, GStreamer |
| Tools | v4l-utils 1.26.1 |
| CUDA toolkit | 13.2.2-1 (`cuda-toolkit-13-2`), installed; verified by dpkg, 27 Nov 2026 (`docs/cuda_tensorrt_dryrun.md` §1). Install date and method not recorded in this project |
| cuDNN | 9.20.0.46-1 (`libcudnn9-cuda-13`, `libcudnn9-dev-cuda-13`), installed; verified by dpkg, 27 Nov 2026 |
| TensorRT | 10.16.2.10-1+cuda13.2 (`libnvinfer-dev`, `libnvinfer-bin`, `libnvinfer-plugin-dev`), installed; verified by dpkg, 27 Nov 2026. `nvidia-tensorrt-dev` 7.2.1-b49 also installed |
| Installed scope | BSP plus CUDA 13.2.2, cuDNN 9.20.0 and TensorRT 10.16.2 (operator-approved KB correction, 27 Nov 2026). These GPU packages are NOT on hold: a plain upgrade would move them to the 7.2.2 set (see §4.2) |

---

### 3.1 Third-party software: OpenVINS (27 Nov 2026, not part of the pipeline)

| Item | Value |
|---|---|
| Source | Upstream master, commit 6948812 (detached in `~/OpenVINS`, outside the repository) |
| Build | ROS off (`-DENABLE_ROS=OFF`), ArUco off (`-DENABLE_ARUCO_TAGS=OFF`), system Ceres 2.2 (`libceres-dev` 2.2.0) |
| Verified | Built `run_simulation` and `ov_eval` `error_singlerun`; both run |
| Status | Not integrated into the pipeline |

## 4. System configuration

### 4.1 Boot configuration (`/boot/extlinux/extlinux.conf`)

| Setting | Value |
|---|---|
| Default entry | `JetsonIO` |
| Header config | CSI Camera ARDUCAM Dual (`Custom Header Config: <CSI Camera ARDUCAM Dual>`) |
| Device tree | `/boot/arducam/dts/dtb/tegra234-p3768-0000+p3767-0005-nv-super.dtb` |
| Overlay | `/boot/arducam/dts/tegra234-p3767-camera-p3768-arducam-dual.dtbo` |

This is the current, approved configuration for the OV9281 (operator, 26 Nov 2026). It changed on 25 Nov 2026 17:40 during the Arducam driver install; the stock backup had default `primary`. The IMX477 overlay (`…imx477-dual.dtbo`) is still present in `/boot/arducam/dts/`, but the IMX477 is not detected in this configuration (bench camera, not detected).

### 4.2 Configuration lock

All `nvidia-l4t-*` packages and `arducam-nvidia-l4t-kernel` are on hold (68 packages in total, held 26 Nov 2026 by the operator's approved command `sudo apt-mark hold arducam-nvidia-l4t-kernel`). This keeps the camera driver matched to the kernel.

```bash
apt-mark showhold                  # list held packages
sudo apt-mark unhold <package>     # release (planned upgrades only)
```

---

### 4.3 User-manager linger (approved 27 Nov 2026)

| Item | Value |
|---|---|
| Command (run by the operator, approved) | `sudo loginctl enable-linger jetson` |
| Verified | `loginctl show-user jetson` reports `Linger=yes`; `/var/lib/systemd/linger/jetson` exists |
| Effect | The systemd user manager keeps running after logout, so transient user units survive a session end. No other system setting changed |

## 5. Camera capabilities

### 5.1 Sensor modes

| Mode | Resolution | Max fps | Aspect | Field of view | Use |
|---|---|---|---|---|---|
| 0 | 4032 × 3040 (12.3 MP) | 21 | 4:3 | Full sensor | Still images, full-coverage capture |
| 1 | 3840 × 2160 (4K) | 30 | 16:9 | Centre crop | High-detail video |
| 2 | 1920 × 1080 (Full HD) | 60 | 16:9 | Same as mode 1, 2× reduced | **Visual odometry (working mode)** |

### 5.2 Field-of-view geometry

| Mode | Sensor area used | Active size |
|---|---|---|
| 0 | Full 4032 × 3040 | 6.25 × 4.71 mm |
| 1 | Centred 3840 × 2160 (96 px off each side, 440 rows off top and bottom) | 5.95 × 3.35 mm |
| 2 | Same area as mode 1, 1920 × 1080 output, 3.1 µm effective pixel | 5.95 × 3.35 mm |

Field of view: `FOV = 2 × atan(sensor_size / (2 × focal_length))`. Calibrated values will be added in Phase 2.

### 5.3 Control ranges

| Parameter | Argus | V4L2 control |
|---|---|---|
| Exposure | 13 000 – 683 709 000 ns | `exposure` 13 – 683 710 µs |
| Gain | 1.00 – 22.25× | `gain` 16 – 357 (value ÷ 16 = gain) |
| Frame rate | per mode | `frame_rate` 2 – 60 fps (× 10⁶) |
| Sensor mode | `sensor-mode=0/1/2` | `sensor_mode` 0–2 |

### 5.4 Frame data

| Mode | Raw frame size | Raw data rate |
|---|---|---|
| 0 | ≈ 24.5 MB | ≈ 515 MB/s |
| 1 | ≈ 16.6 MB | ≈ 498 MB/s |
| 2 | 4 147 200 bytes | ≈ 249 MB/s |

### 5.5 Frame timestamps

| Property | Value |
|---|---|
| Clock | `CLOCK_MONOTONIC` |
| Reference point | End of frame |
| Sequence counter | Hardware counter, +1 per frame |
| Interval stability (mode 2) | 16.666 – 16.667 ms |

---

## 6. Verified performance

| Measurement | Path | Result |
|---|---|---|
| Frame rate, 30 s | Argus | 1800 frames, 60.04 fps, 0 dropped |
| Frame sequence and timing, 60 s | V4L2 raw | 3600 frames, 0 missing, interval 16.666 ms (min 16.666 / max 16.667), 60.00 fps |
| Extended run, ≈ 8.4 min | Argus | 30 105 frames, 60.00 fps, 0 dropped, no errors |
| Peak temperatures (extended run) | – | CPU 52.3 °C · GPU 51.3 °C · SOC 52.0 °C · Tj 52.3 °C |
| Indoor auto-exposure, mode 2 | Argus | 16.7 ms exposure, ≈ 22× gain |

---

## 7. Working configuration

| Setting | Value |
|---|---|
| Sensor mode | 2 (1920 × 1080 @ 60 fps), always set explicitly |
| Exposure limit | ≤ 16 ms: `exposuretimerange='"13000 16000000"'` |
| Processing format | Grayscale for VO |
| Power mode | 25W for all performance work |
| Calibration rule | Calibrate in mode 2 with focus and aperture locked. Recalibrate after any change to mode, lens, focus or aperture |
| Logging | Encoded or reduced grayscale video; raw recording is too large for continuous use |

---

## 8. Design considerations

| Topic | Detail |
|---|---|
| Rolling shutter | Rows are exposed sequentially. Keep exposure short and isolate vibration |
| Vertical coverage | Modes 1–2 use about 71% of sensor height compared with mode 0 |
| Low light | Mode 2 reaches maximum gain indoors. Use good lighting for bench work |
| VIO timing | Timestamps mark the end of the frame. Correct for exposure time and readout during camera-IMU calibration |
| Software updates | Driver is tied to L4T R39.2.1. Upgrade only as a planned procedure |

---

## 9. Commands

**System info**
```bash
tr -d '\0' < /proc/device-tree/model; echo
cat /etc/nv_tegra_release
lsb_release -a; uname -r; sudo nvpmodel -q
```

**Camera modes and controls**
```bash
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video0 --list-formats-ext
v4l2-ctl -d /dev/video0 --list-ctrls
v4l2-ctl -d /dev/video0 -C exposure,gain
```

**Still image (mode 2)**
```bash
gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 sensor-mode=2 num-buffers=60 ! \
  "video/x-raw(memory:NVMM),width=1920,height=1080,framerate=60/1" ! \
  nvvidconv ! "video/x-raw,format=I420" ! jpegenc quality=95 ! \
  multifilesink location=still_%03d.jpg max-files=1
```

**Frame-rate check (mode 2)**
```bash
gst-launch-1.0 -v nvarguscamerasrc sensor-id=0 sensor-mode=2 num-buffers=1800 \
  exposuretimerange='"13000 16000000"' ! \
  "video/x-raw(memory:NVMM),width=1920,height=1080,framerate=60/1" ! \
  fpsdisplaysink text-overlay=false video-sink=fakesink sync=false 2>&1 \
  | grep "last-message" | tail -3
```

**Frame sequence and timestamp check (mode 2, raw)**
```bash
v4l2-ctl -d /dev/video0 --set-fmt-video=width=1920,height=1080,pixelformat=RG10 \
  --set-ctrl bypass_mode=0 --stream-mmap --stream-count=3600 --verbose \
  > v4l2_ts_mode2.txt 2>&1
awk '/seq:/ && /ts:/ {
  for(i=1;i<=NF;i++){ if($i=="seq:") s=$(i+1); if($i=="ts:") t=$(i+1) }
  n++
  if(n>1){ d=(t-pt)*1000; ds=s-ps; if(ds!=1) miss+=ds-1; sum+=d
           if(d>max) max=d; if(min==""||d<min) min=d; if(d>25) late++ }
  pt=t; ps=s }
  END{ printf "frames=%d missing_seq=%d mean_dt=%.3f ms min=%.3f max=%.3f over_25ms=%d fps=%.2f\n",
       n, miss, sum/(n-1), min, max, late, 1000/(sum/(n-1)) }' v4l2_ts_mode2.txt
```

**Thermal logging**
```bash
sudo tegrastats --interval 1000 --logfile <file> &
sudo tegrastats --stop
```

**Restart camera service**
```bash
sudo systemctl restart nvargus-daemon
```

---

## 10. Data on the Jetson

| Path | Contents |
|---|---|
| `~/vnav/logs/` | Run logs (one folder per run). Phase 1 raw logs not retained; results in §6 remain verified |
| `~/vnav/stills/` | Reference and check images. Phase 1 stills not retained; recreate as needed |

---

## 11. OV9281 navigation camera (verified 26 Nov 2026, MoP Phase 1 steps 1.13-1.17)

Evidence: `docs/ov9281_bringup.md`, `logs/ov9281_bringup/`, `stills/ov9281_grey_1280x800.png`.

| Property | Value |
|---|---|
| Product | Arducam OV9281, Jetson version (B0223), global shutter mono |
| Device | `/dev/video0`, V4L2 name `arducam-csi2 10-000c` (I²C bus 10, address 0x0c) |
| Media entity | linked to nvcsi and vi-output (`/dev/media0`) |
| Formats | GREY (8-bit) 1280×800, 1280×720, 640×400; Y10 and Y16 at the same sizes |
| Controls | exposure (1-65523, default 681), analogue_gain (100-1500, default 100), frame_rate (5-240, control default 50), trigger_mode (off), horizontal_flip, vertical_flip, frame_timeout |
| Delivered rate (GREY 1280×800) | 79.91 fps, interval 12.513-12.514 ms (the frame_rate control reads 50 and is not the delivered rate) |
| Frame loss | 0 missing sequence numbers in 60 s (4800 frames) and 30 min (144,000 frames) |
| Timestamps | `ts-monotonic`, `ts-src-eof` (CLOCK_MONOTONIC flag, end of frame) |
| Timestamp base | Driver timestamps run a constant ≈23.69 s ahead of CLOCK_MONOTONIC and CLOCK_BOOTTIME (spread ≈0.03 ms). Absolute capture latency therefore cannot be read from them. Frame-to-frame jitter (30-min run, tracking run): p99 ≈3 ms |
| CSI connector | **CAM0** (operator, 26 Nov 2026); matches the driver on I²C bus 10 |
| Lens | Not confirmed. Field of view (83° or 110°) and IR-cut filter **pending**; focal length to be measured by calibration. Image shows strong barrel distortion at the edges |
| Calibration | Not calibrated. Profile `OV9281_hw_lens_pending` (hardware-detected, uncalibrated). `calib/ACTIVE_PROFILE` is unchanged |
| Temperature (30 min run) | CPU median 48.0 °C (max 48.7), Tj max 48.7 °C, board power median 4.9 W |
| Driver | `arducam-nvidia-l4t-kernel` 6.8.12-tegra-39.2.1-20260929103746, held |

**Use in software:** `src/vnav_v4l2.py` (direct V4L2 with kernel timestamps), selected by `capture.backend: v4l2` in the profile (`src/vnav_capture.py: open_capture`). The IMX477 keeps the Argus path.

**Exposure and gain read-back (27 Nov 2026, software):** read at capture start: exposure control 681, analogue gain 100 (driver defaults). Control ids: exposure `0x00980911`, analogue gain `0x009e0903`. **Units NOT verified**: do not use the exposure setting for flight until the mains-flicker measurement is done (`docs/exposure_units.md`).

## 12. IMX477 bench camera (status 26 Nov 2026)

| Item | Status |
|---|---|
| Role | Bench camera only. Not the navigation camera |
| Connection | **Not connected** (operator, 26 Nov 2026) |
| Detection | **Not detected** in the current boot configuration (no device at I²C 10-001a; `nvarguscamerasrc sensor-id=0` returns "No cameras available") |
| Earlier results | §5 and §6 (mode 2 verified) were measured before the configuration change on 25 Nov 2026 and are not re-verified in the current configuration |

# OV9281 bring-up record (MoP v2.0 Phase 1, steps 1.9-1.17), 26 Nov 2026

Evidence folder: `logs/ov9281_bringup/`. Driver and boot changes were made by the operator before this session; nothing was installed, removed or changed in this session.

## Configuration (step 1.12-1.13)
- Kernel: 6.8.12-1021-tegra (unchanged).
- Holds: 67 packages held. `arducam-nvidia-l4t-kernel` is installed and **not held** (version 6.8.12-tegra-39.2.1-20260929103746; Knowledge Base §3 records 6.8.12-tegra-39.2.1-20260824170248). Hold command proposed, not run: `sudo apt-mark hold arducam-nvidia-l4t-kernel`.
- `/boot/extlinux/extlinux.conf` (modified 25 Nov 2026 17:40): default `JetsonIO` (stock backup: `primary`); the JetsonIO entry's overlay is `tegra234-p3767-camera-p3768-arducam-dual.dtbo` (Knowledge Base §4.1 records `…imx477-dual.dtbo`). Record copy: `backup/extlinux.conf.20261126_record`. Not reverted.

## Detection (1.13)
- `/dev/video0`, V4L2 name `arducam-csi2 10-000c`, I²C bus 10, address 0x0c. Media entity `arducam-csi2 10-000c`, linked to nvcsi and vi-output.
- The IMX477 is **not detected**: no I²C device at 10-001a, no sensor entity other than the OV9281, and `nvarguscamerasrc sensor-id=0` returns `No cameras available`.
- `dmesg` is not readable without root (`Operation not permitted`); driver messages therefore not checked.

## Formats and controls (1.14)
- GREY 1280×800, 1280×720, 640×400; Y10 and Y16 at the same sizes.
- Controls: exposure 1-65523 (default 681), analogue_gain 100-1500 (100), frame_rate 5-240 (default 50), trigger_mode (off), horizontal/vertical flip, frame_timeout.
- Note: frame_rate reads 50 but the delivered rate is 79.91 fps (see timing).

## Image (1.15)
- One GREY 1280×800 frame, `stills/ov9281_grey_1280x800.png`. Sharp, steady scene (ceiling, ducting). Strong barrel distortion at the edges (wide-angle lens; the field of view is NOT yet confirmed).

## Timing (1.16)
- 60 s run, 4800 frames: `logs/v4l2_ts_ov9281_60s.txt`. Missing sequence numbers 0; interval 12.513-12.514 ms (median 12.514); 79.91 fps; span 60.05 s; no errors. The first 3000-frame attempt (37.5 s) is in `logs/v4l2_ts_ov9281.txt`.
- Timestamp type: `ts-monotonic, ts-src-eof` (CLOCK_MONOTONIC flag, end of frame).
- Absolute offset: the driver's timestamps are about 23.69 s ahead of CLOCK_MONOTONIC and CLOCK_BOOTTIME (constant to ~0.03 ms). So absolute capture latency cannot be read from them. Only the jitter is a latency measure.

## Capture path (code)
- `src/vnav_v4l2.py`: direct V4L2 mmap reader; returns the kernel buffer timestamp. Struct sizes and ioctl numbers checked (`tests/test_capture_backend.py`).
- A GStreamer `v4l2src` path was tested first and rejected: its buffer PTS jitter was ±0.4 ms, not the kernel value.
- `src/vnav_capture.py`: `open_capture(profile)` selects `capture.backend` (`v4l2` or `argus`). IMX477 keeps the Argus path.
- Profile: `calib/profiles/OV9281_hw_lens_pending/` ("hardware-detected, uncalibrated"; lens and intrinsics pending). `calib/ACTIVE_PROFILE` NOT changed.

## Tracking run (30 s, headless, half scale)
- Scene: ceiling (the page was NOT in view).
- Frames 2383, missing 0 (PTS max gap 12.5 ms), loop 79.4 fps, track rate 39.7 Hz (every second frame), flags GOOD 91.5 %, LOW_TEXTURE 4.1 %, LOST 0.1 %, inlier median 1.0, residual median 0.22 px.
- Processing: p50 10.5 ms, p99 24.2 ms (detect p50 14.5 ms).
- Kernel timestamp jitter about the median (1192 frames logged): min -0.36 ms, p50 0, p99 2.99 ms, max 4.67 ms.
- Run folder: `logs/20261126_102219_track/` (copy of console output: `logs/ov9281_bringup/ov9281_track_30s.out`). Its `summary.json` has a raw `kernel_to_recv_ms` field that is the base offset, not latency; the code now reports offset and jitter (`kernel_ts_base`).

## Long test (1.17), 30 min, unit `vnav-ov9281-long`
- 144,000 frames, 1801.9 s span, missing sequence numbers 0, interval 12.513-12.514 ms, 79.91 fps, 0 intervals over 25 ms, 0 error lines in the V4L2 log.
- Temperatures (tegrastats, 1775 samples): CPU median 48.0 °C (max 48.7), GPU median 47.0 (max 47.7), Tj median 48.1 (max 48.7). Board power median 4.9 W (max 5.5 W). RAM 2131-2229 MB of 7547.
- dmesg tail: empty output (the kernel log is not readable without root, so driver messages were not checked).
- Evidence: `logs/ov9281_bringup/long_30min/` (status.txt, v4l2_long.txt, tegrastats.txt).

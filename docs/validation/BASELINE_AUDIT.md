# Baseline audit

Status: **PASS (audit only)**

Date: 2026-11-30 Asia/Kolkata. Repository `v2`, base `79015ce`; pre-existing modification `src/vnav_logging.py` preserved. Ubuntu 24.04.5, kernel 6.8.12-1021-tegra, Python 3.12.3. System OpenCV 4.8.0 at `/usr/lib/python3.12/dist-packages/cv2`; GStreamer YES 1.24.2. `/dev/video0` maps to `arducam-csi2 10-000c`, OV9281, GREY 1280x800. Free disk 406 GB; 68 apt holds.

Evidence: session commands; `docs/ov9281_bringup.md`; `docs/knowledge_base.md` §11. Current V4L2 stream attempt reports Signal lost / no input source / invalid frames. The driver is bound and I2C device enumerates; current sensor image delivery is not established. No driver reset, power change, or controller access performed.

Camera qualification update: a later short appsink test verified 120 distinct live frames with valid timestamps (median interval 12.512 ms). The 30-minute camera-only service is currently active and incomplete; it must not be represented as complete in this audit. Its current partial data is in `logs/validation/20261130_camera_soak/`.

Preparation changes in this update: calibration capture defaults to the OV9281 profile and protects non-empty session folders; a static Gazebo camera scene is now a non-flight regression fixture. Focused tests passed 21/21. Existing in-progress soak was not inspected or disturbed in this task, per instruction.

Continuation results: local Gazebo Transport subscriber received a complete checkerboard frame (640x480 RGB, 921,600 bytes; 60 colors; variation present at all four borders). The original camera soak was still active and held `/dev/video0` at the last requested check; image quality remains pending. Focused tests: 24 passed.

Final soak follow-up: original 1800-second run exited naturally with summary clean_shutdown=true; independently parsed log verifies 143,827 rows / 1799.828 s / 79.911 fps, contiguous logged frame IDs, 12.514 ms PTS intervals and zero >25 ms gaps. Sequence numbers were absent, limiting sensor-drop proof. Current separate image sample is in `logs/validation/20261130_image_quality_final/`.

Offline timing comparison added: per-frame analysis metrics benchmark 13.489 ms median (p95 13.591 ms), above an 80 fps period. The live sample's sensor sequence was continuous while PTS had 28 >25 ms intervals, so timing anomaly is not evidence of dropped frames. Calibration operator requirements added to `docs/calibration_ov9281.md` §8.

Software QA update: calibration session loading gained explicit malformed/missing/corrupt image checks and script-level diagnostics. Sample PNG export/hash consistency passed 5/5; synthetic calibration dataset validated 30/30. No calibration profile values were altered.

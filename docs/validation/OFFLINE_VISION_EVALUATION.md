# Offline vision evaluation

Status: **PARTIAL**. Repository includes synthetic calibration frames, SITL replay artifacts, and historical closed-loop MP4/JSONL. No new VPS accuracy result produced. The synthetic calibration set is decodable and internally reports 30/30 views, but timestamps in its index are synthetic zeros and it is not a real camera/IMU sequence. SITL data are synthetic/simulated and cannot establish field accuracy. Existing Gazebo/VPS records report clipped camera renders and NO_MATCH; see `docs/gazebo_feasibility.md` §16. No operational navigation tuning performed.

Rechecked inventory: real camera stills are present, but no real calibration-target set or synchronized camera/IMU dataset was identified. Synthetic calibration images decode successfully but have synthetic timestamps and are not evidence of hardware VIO/VPS quality. No operational navigation optimization performed.

Calibration tooling preparation was validated on a temporary copy of the synthetic dataset; no real-camera/offline VPS accuracy claim is made. Dataset reported 30/30 usable synthetic views; results and limitations are recorded in `CALIBRATION_VALIDATION.md`. Regression tests cover profile selection and overwrite refusal.

Additional reproducibility checks: the synthetic calibration dataset's 30 indexed PNGs decode consistently at 960x540; index marks the data synthetic and its receive monotonic timestamps are zero, so they are not hardware timing. Local Gazebo checker-texture image was received and decoded at exact 640x480 RGB geometry through Gazebo Transport; this tests renderer/export integrity, not VPS matching.

Daylight image-quality tool produced per-frame real OV9281 metrics and sample PNGs at `logs/validation/20261130_image_quality_final/`. This is hardware image observation, not a controlled calibration or operational VPS dataset. The synthetic dataset remains separately labelled.

Offline non-flight benchmark on the five saved OV9281 sample PNGs reproduced per-frame metric work (mean/std, saturation fractions, centre Laplacian, SHA-256) for 200 iterations: median 13.489 ms, p95 13.591 ms, p99 13.788 ms, max 13.954 ms. This is processing-only time, excludes V4L2 and image-file I/O, and exceeds one nominal 80 fps frame period. Evidence: `logs/validation/20261130_offline_image_bench/metrics.json`. It supports processing overhead as a contributor to slower receive cadence, not a dropped-frame claim.

Offline integrity final check: all five sample PNGs decode at 1280x800 and match SHA-256 in their source per-frame records; 240/240 source frame hashes are unique. `vnav_calib.load_calibration_session` now validates metadata, relative paths, image decoding/shape/dtype, optional timestamps and frames_kept count before calibration. It loaded 30/30 synthetic calibration images (960x540, profile SYNTHETIC_test). Synthetic set remains explicitly non-hardware evidence.

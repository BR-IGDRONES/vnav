# Camera 30-minute test

Status: **PASS for duration, timestamp continuity, frame-log continuity, and clean shutdown; BLOCKED for sensor-sequence-drop qualification**, because the original 30-minute log has no V4L2 sequence field. The detailed completion evidence below supersedes earlier in-progress checkpoints.

Timestamp: 2026-11-30 14:39–14:40 Asia/Kolkata. Device discovery: `/dev/video0`, tegra-video, arducam-csi2 10-000c, GREY 1280x800; I2C driver bound. `v4l2-ctl --all` reported `Camera 1: no power`. Non-destructive 10-buffer test: `timeout 8s gst-launch-1.0 -e v4l2src device=/dev/video0 num-buffers=10 ! 'video/x-raw,format=GRAY8,width=1280,height=800' ! fakesink`; result: `Signal lost`, `No input source was detected - video frames invalid`, EOS after 0.422 s. No valid frame count, continuity, image quality, sustained behavior, or thermal result can be measured now.

Interpretation: this is stronger than an idle-state label because streaming was attempted and the driver explicitly reported no valid input. It does not isolate power rail vs cable/connector vs sensor/driver; that requires physical inspection. Historical 26 Nov long test is documented in `docs/ov9281_bringup.md` but is not current evidence.


Recheck: 2026-11-30 14:42 Asia/Kolkata. Same driver state; second bounded 10-buffer attempt again returned `Signal lost` / invalid frames. Raw outputs: `logs/validation/20261130_camera_recheck/v4l2.txt` and `stream.txt`. Readiness remains BLOCKED.

## Preview discrepancy follow-up (30 Nov 2026, Asia/Kolkata)
The exact preview pipeline was run for 12 s with `-v` and an external timeout. It negotiated GRAY8 1280x800 progressive caps at 120/1 fps and selected `GstGLDisplayGBM`; it also emitted `Signal lost` / `No input source ... frames invalid`. Thus successful preview startup and caps negotiation alone do not prove live imagery. A second run with `identity silent=false` and `num-buffers=10` did deliver ten 1,024,000-byte buffers (offsets through 10) and EOS, so the sensor state is intermittent or time-dependent rather than conclusively physically dead.

A direct appsink diagnostic then received 120/120 buffers in 1.813 s; all 120 frame hashes differed, 120/120 PTS values were valid, PTS span 1488.942 ms, median interval 12.512 ms, and sampled means ranged 20.95–198.51 grey with standard deviation 12.74–78.66. This confirms valid, changing OV9281 images during that short interval. It does not prove 30-minute reliability or stable exposure/quality.

A 30-minute camera-only V4L2 soak was started in named user unit `vnav-camera-soak-20261130` at 14:51:22 IST. Evidence is being written under `logs/validation/20261130_camera_soak/` (`frames.jsonl`, `run.log`, final `summary.json`). At report preparation the unit was active and writing frames; this run is IN PROGRESS, not PASS. Temperature telemetry was unavailable from the readable `/sys/class/thermal` files at check time. The legacy 30-minute script was not used because it invokes broad process cleanup and privileged tegrastats.

## Monitoring update (30 Nov 2026, 14:58 IST)
The service remains ACTIVE (PID 73042); do not start a second soak. Independent parse of `frames.jsonl` at this checkpoint: 35,061 recorded frame rows; sensor timestamp span 438.728 s; receive timestamp span 438.738 s; measured effective delivery 79.913 fps. All 35,060 inter-frame PTS deltas were positive; median, p99 and maximum were each 12.514 ms; 0 intervals exceeded 25 ms and 0 exceeded 50 ms. These are partial-run figures only (about 7 min 19 s), not the required 30 min. The file records only frame number and timestamps, not pixels, so it cannot support image-quality metrics. `run.log` is empty and `summary.json` does not yet exist; no clean-shutdown result is available. No thermal telemetry is recorded by this soak script.

## Latest checkpoint (30 Nov 2026, 15:02 IST)
Service remains ACTIVE; it has not exited and there is still no final summary. Independent parse: 52,469 rows; PTS span 656.565 s; receive span 656.580 s; measured receive rate 79.913 fps. Across 52,468 adjacent PTS deltas: median 12.514 ms, max 12.514 ms, zero nonpositive intervals, zero intervals >25 ms. This is approximately 10 min 57 s, so status remains IN PROGRESS, not PASS. The log schema contains no frame pixels, exposure samples, error markers, or thermal readings; interruption evidence is limited to continuous timestamp rows so far. Clean shutdown is not yet observable.

Continuation check (15:09 IST): original unit remains ACTIVE (PID 73042) and still owns `/dev/video0`; 88,053 timestamp rows, no summary. No new soak started. Full-run pass criteria remain pending; image-quality capture was not started because the device is occupied.

## Duration-profile workflow
New reusable camera-only command: `scripts/ov9281_soak.py --profile DEVELOPMENT` (300 s default). Profiles are QUICK=120 s, DEVELOPMENT=300 s, QUALIFICATION=1800 s. Development runs support routine software checks only; only a complete 1800 s qualification run can report `qualification_pass=true`. Output is a new directory under `logs/ov9281_soaks/` with metadata, per-frame V4L2 sequence/PTS/receive timestamps, and a summary. This does not record pixels or temperatures.

Original run inspection at 15:17:22 IST: still ACTIVE (PID 73042), owns `/dev/video0`, 124,595 frame rows, no summary or process exit. Do not overwrite or restart it. Its acceptance remains IN PROGRESS; no completed 30-minute result is asserted.

## Final evidence validation (30 Nov 2026)
Original unit completed naturally; it was not stopped early. `summary.json`: elapsed 1800.026 s, 143,827 frames, 79.9027 fps, 0 errors, `clean_shutdown=true`, PTS median/p99/max 12.514 ms. Independent parse of `frames.jsonl`: 143,827 rows, receive span 1799.828 s, calculated rate 79.911 fps, sensor PTS span 1799.785 s, all 143,826 intervals positive and exactly 12.514 ms, zero intervals >25 ms, logged frame counter contiguous. `run.log` contains the JSON summary and process exited 0; current `/dev/video0` has no owner. This passes duration and timestamp/frame-log checks. **Full sensor-sequence-drop qualification is BLOCKED/NOT PROVEN** because this original log schema contains no V4L2 `sequence` field. This run recorded timestamps only, not pixels or thermal measurements.

Post-run analysis note: the quality sample timing contained PTS intervals >25 ms with continuous sensor sequence deltas (+1 every frame); no dropped sensor sequences were observed in the sample. Offline image metrics took 13.489 ms median per frame (p95 13.591 ms), slightly longer than one 80 fps frame period. Thus consumer processing can lower receive cadence; PTS irregularities remain unexplained and are distinct from confirmed frame drops. See `IMAGE_QUALITY_REPORT.md` and `OFFLINE_VISION_EVALUATION.md`.

Final report review confirms original soak evidence remains untouched. The separate quality sample's startup anomalies and scene highlights are described in `IMAGE_QUALITY_REPORT.md`; no image-quality acceptance is inferred from the timestamp-only soak.

1 Dec short verification capture: 240 valid frames at `logs/validation/20261201_image_quality/`; capture/shutdown tool reports camera released. This is not a repeat soak. Image-quality limitations and measurements are detailed in `IMAGE_QUALITY_REPORT.md`.

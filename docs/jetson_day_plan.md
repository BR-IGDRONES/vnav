# Jetson bench day plan (VNAV v2)

Read with `docs/jetson_handoff.md` (the test plan), `docs/jetson_install_guide.md` (the installer) and `tools/jetson_bench/README.md`
(the bench scripts, written on the VPS and UNTESTED until run on the Jetson Orin Nano). Nothing in this plan has been run on hardware.

## 0. Approvals needed before the day (these are STOP items: do not start without the owner's yes)
| Item | Why it needs approval | Owner decision |
|---|---|---|
| NVMe installation and any partitioning or filesystem change | changes the unit's storage | owner |
| apt installs of system packages (OpenCV with GStreamer, TensorRT and cuDNN are JetPack's; anything extra is a system package) | system package change | owner |
| NVIDIA package holds (`apt-mark hold`) and any change to nvidia-*, cuda, tensorrt, cudnn packages | the installer never changes them; a hold is a policy decision | owner |
| TensorRT licence and the ALIKED and XFeat weight licences (licences.md sections 5 and 9) | nothing from the bench is product evidence until the licence answers are recorded | owner |
| TELEM2 wiring to the flight controller and the signing key provisioning | touches the flight controller | owner |
| Any propeller-off or tethered flight, and any flight | flight | owner, in writing |
Nothing in this plan changes a camera setting, a flight parameter or the flight controller unless the owner has approved that step.

## 1. Before the bench (read-only)
1. Record the platform: `deploy/install.sh dry-run --prefix /opt/vnav` (read-only; output kept).
2. Record the apt holds: `apt-mark showhold` (read-only; output kept). Do not change them.
3. Record JetPack, kernel and TensorRT versions (`/etc/nv_tegra_release`, `dpkg -l | grep -i tensorrt`).

## 2. Bench order (each step writes its own JSON; keep all of it with the day's notes)
| Step | Command (from `tools/jetson_bench`) | What it decides |
|---|---|---|
| 1. Licence | read the TensorRT licence from the installed package docs; record the answer | whether anything below counts as evidence |
| 2. Camera check (OV9281 navigation camera) | `python3 -I scripts/ov9281_capture_check.py --profile OV9281_hw_lens_pending --seconds 60` (save stdout/stderr under the day's evidence directory) | OV9281 V4L2 GREY 1280×800 stream, valid frames and timestamp continuity. This profile is hardware-detected but uncalibrated. Do not use `camera_check.py --gst`: that option builds an IMX477 Argus sensor-mode-2 pipeline. |
| 3. Frame recording | record 5 minutes of frames with the field recorder (`services/field_recorder`) on the bench, with the quality check | the frames for steps 6 and the frozen check; the quality report must pass before the frames are used |
| 4. Build engines | `sh build_engines.sh MODEL_DIR ENGINE_DIR` (copy the ONNX graphs and their .data files from the VPS model directory) | which graphs build in FP16. A failed build removes that matcher from the choice |
| 5. Graph timing | `trt_graph_timing.py --engine-dir ENGINE_DIR --out trt_timing.json` | per-graph median and p95 for ALIKED, XFeat, LightGlue, LighterGlue, DINOv2. Enters the matcher decision table |
| 6. End-to-end latency | `e2e_latency.py --engine-dir ... --frames FRAMES --window WIN.png --out e2e.json` on the frames from step 3 | whether the VPS fix path fits 100 ms typical and 150 ms p99 (architecture section 15) |
| 7. Soak with thermal log | `soak_thermal.py --minutes 30 --out soak.jsonl`, with `trt_graph_timing.py --n 100000` in a second shell (stopped by its own timer) | whether the GPU throttles within 30 min and whether the per-call time drifts |
| 8. TELEM2 signing (needs approval, item 0) | link on TELEM2 only; a signed command is accepted; an unsigned command is rejected; a wrong key is a `KEY_MISMATCH` no-go; a second client is `UNEXPECTED_CLIENT`; channel 0 is `CHANNEL_ZERO` | the flight link is correct and secured (`docs/jetson_handoff.md` 3.4) |
| 9. BIT on hardware | run the pre-flight BIT with the camera, the IMU and the FC link; expect GO with DECLARED platform values labelled | the GO on the real vehicle, and each named no-go by injection on the bench (`docs/jetson_handoff.md` 3.5) |
| 10. CAMERA_FROZEN on the real sensor | (a) still camera on a static target for 30 min: zero flags (false alarms); (b) cover the lens while still: flagged within 2 s; (c) hand-carry at 5 m/s: flagged within 1 s | the frozen thresholds (SR-41) and the real sensor noise floor; the thresholds are set from the measured noise, not kept from the simulator |
| 11. Soak | the full pipeline on the bench FC (no motors) for 30 min: no service restart, recording complete, disk within budget | the 30-minute soak (`docs/jetson_handoff.md` 3.7) |

### Active daylight camera profile
`calib/ACTIVE_PROFILE` selects `OV9281_hw_lens_pending` (V4L2, `/dev/video0`, 1280×800 GREY). It has no measured intrinsics and is not calibrated. No-argument `track_view.py`, `record_clip.py`, `log_run.py`, and `ov9281_image_quality.py` resolve the active profile through the profile loader and backend dispatcher. OV9281-specific capture, sharpness, calibration-capture, and soak commands explicitly select the same pending profile. Synthetic replay tools use their named synthetic profile and do not inherit the hardware camera selection. Keep explicit `--profile` in calibration evidence commands so provenance is visible.

## 3. What the results decide (owner decisions after the day)
- Step 2 fails: the camera path is not ready; no VPS or VIO result from the bench counts.
- Step 5 or 6 misses the budget: the matcher choice and the window size are revisited (the VPS window is sized by `map_window_half_m`).
- Step 7 shows throttling: the power mode and the enclosure are revisited before any flight.
- Step 8 fails in any row: no flight; TELEM2 and the key are fixed first.
- Step 9 fails any row: no flight.
- Step 10 flags during a still camera on a static target: the thresholds (or the rule) are wrong for the real sensor; no flight until fixed.
- Step 11 fails: no flight.
- All steps pass: the owner decides on the tethered flight (item 0) and then on the release candidate `v2.0-rc1`.

## 4. What is not on the bench (say so in the notes)
- The calibrated camera profiles (OV9281 and AR0234). The profiles are calculated until calibration (`docs/calibration_ov9281.md`).
- The LoFTR engine (not exported) and the image-VIO and OpenVINS work (real-data algorithms: open).
- Any flight, any map package for the planned route, and any real-world georeference check (SR-38 needs a GNSS receiver).

## 5. Records
Keep every JSON the steps write, the licence answer, the apt-hold and platform records, and the frame-recording quality report, with the
date and the operator's name in the day's notes.

## 6. Camera backend distinction (clarification, 30 Nov 2026)
- Navigation camera: OV9281, `/dev/video0`, `capture.backend: v4l2`; use the OV9281 capture check and profile in Step 2.
- Separate bench camera: IMX477, Argus `nvarguscamerasrc`, sensor mode 2 at 1920×1080/60; `tools/jetson_bench/camera_check.py --gst` applies only when that sensor is physically installed and detected.
- A V4L2 format listing or `v4l2-ctl --all` is discovery, not proof that the sensor is powered or delivering valid frames. Require successful streaming and inspect V4L2/GStreamer errors before recording readiness.

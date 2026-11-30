# Separate OV9281 image-quality and thermal validation plan

Status: **NOT RUN**. This is a plan for distinct measurements; the current timestamp-only soak cannot satisfy it.

## Image quality (camera-only; no FC)
1. Confirm live input first with at least 120 changing V4L2 frames and valid monotonic timestamps. Do not treat negotiated caps or preview startup as evidence.
2. Record short, lossless grayscale samples from the OV9281 V4L2 profile to a dated evidence directory. Keep the already-running `20261130_camera_soak` undisturbed; conduct this only after it ends.
3. Include static textured scene at fixed focus/exposure, then separately dark and bright/saturated targets. Record exposure/gain readback without changing controls.
4. Compute and save per-frame decode validity, mean/std and saturated-pixel fraction, blur/sharpness metric (labelled scene-dependent), frame hash changes, and timestamp gaps. Save representative frames and the exact command/config.
5. Report scene-specific measurements; no single sharpness score certifies operational suitability. Do not use these images as calibrated navigation evidence.

## Thermal/load
1. Run separately from camera timing acceptance, with permission to read an available telemetry source. Prefer unprivileged `/sys/class/thermal` and existing `tegrastats` access; do not use sudo or alter power settings as part of this plan.
2. Log timestamped CPU/GPU/Tj zones, RAM, clocks/throttle flags and board power where exposed, at a fixed sampling interval during a 30-minute capture/processing load.
3. If no readable temperature/power source exists, mark unavailable; do not infer from ambient or historical data. Keep raw telemetry and summary together.
4. This is board thermal observation, not proof of enclosure or flight thermal margins.

Existing references: `docs/jetson_handoff.md` §§3.1, 3.3 and `docs/jetson_day_plan.md` steps 7 and 10. The current camera soak logs timestamps only and does not include pixel data or thermal telemetry.

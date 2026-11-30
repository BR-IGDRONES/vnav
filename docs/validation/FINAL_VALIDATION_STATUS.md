# Final validation status

Status: **PARTIAL; not flight ready**. The 30-minute OV9281 timestamp soak completed: 143,827 records, about 79.91 FPS, zero logged timestamp intervals over 25 ms, and clean shutdown. Sensor sequence continuity was not recorded by that soak. A separate default-profile sample verified 120/120 changing 1280×800 GREY frames and clean release. Controlled image-quality acceptance and real calibration remain BLOCKED; the local standalone Gazebo probe passes, while VPS-specific clipped-render reproduction remains BLOCKED. The 34-test affected regression suite passes. Flight-controller/actuator work and autonomous flight are outside scope.

No claim is made for autonomous GPS-denied flight at any altitude.


Latest camera recheck (14:42 Asia/Kolkata): BLOCKED again; V4L2/GStreamer reports no input and invalid frames. Evidence: `logs/validation/20261130_camera_recheck/`. Local Gazebo CLI 10.7.0 and repository world assets are present, correcting the earlier report that implied no local Gazebo assets; exact defect reproduction is still blocked by missing VPS-specific runtime/map/frame inputs.


Preview follow-up: pipeline startup/caps did not suffice, but identity observed ten buffers and the appsink check verified 120 changing valid frames. Prior “camera blocked” statement is superseded for short capture readiness. The long reliability run is still in progress; do not call it passed until its completion summary is reviewed.

Camera soak monitoring at 14:58 IST: service still active, partial data only. At this checkpoint 35,061 frames / 438.738 s receive span = 79.913 measured fps; PTS interval median/p99/max 12.514 ms; zero nonpositive intervals and zero >25 ms intervals. No final summary, quality pixels, thermal series, or shutdown evidence; full soak status remains IN PROGRESS, not PASS.

Calibration inventory: only the printable ChArUco board preview plus 30 synthetic calibration views exist under `calib/` and `logs/calib/`; no real OV9281 calibration captures found. Calibration remains BLOCKED pending live camera plus physical target capture with coverage.

Latest soak checkpoint 15:02 IST: unit active; 52,469 rows, 656.580 s receive span, 79.913 measured fps; PTS median/max 12.514 ms, no nonpositive intervals and no >25 ms intervals. No final summary or shutdown evidence; still IN PROGRESS.

Independent tasks update: calibration capture profile/overwrite safeguards implemented; synthetic calibration workflow rerun on temporary copy; standalone static Gazebo camera probe loaded and initialized OGRE2 but no pixel subscription was available. Focused tests: 21 passed. The 30-minute camera soak was intentionally not checked/interfered with during this task; its acceptance remains pending. No new camera or thermal measurement asserted.

Latest continuation: original 30-minute unit still active at 15:09 IST (PID 73042), owns camera node; 88,053 timestamp records and no final summary. Do not start image-quality capture concurrently. Standalone local Gazebo checkerboard probe now delivered complete 640x480 RGB frames via C++ Gazebo Transport; pixel variation reaches all four borders. This validates only the probe scene, not the specific VPS crop defect. Focused regression suite after changes: 24 passed.

Camera soak tooling now has fixed QUICK (120 s), DEVELOPMENT (300 s) and QUALIFICATION (1800 s) profiles. Routine development default is 300 s; qualification remains a distinct 30-minute test. The original `vnav-camera-soak-20261130.service` remained active at its last check (15:17 IST, PID 73042, 124,595 rows, no summary), so its final result is still IN PROGRESS.

Original 30-minute service completed naturally. Summary and independent log parse agree on ~1800 s and ~79.9 fps; all logged PTS intervals were 12.514 ms, zero >25 ms, frame counter contiguous, summary reports no errors and clean shutdown. Sensor sequence numbers were not logged, so missed-sensor-sequence criterion remains unproven. Separate image-quality sample: 240 valid changing frames, exposure/gain readback 681/100, saturation fraction median 16.54%/max 47.41%, 28 PTS intervals >25 ms during per-frame analysis, thus no full image-quality PASS. No thermal data. Real calibration remains blocked; local standalone Gazebo render passed dimensions/payload/boundary checks, VPS-specific clipping remains blocked.

Affected regression suite final result: 28 passed in 5.10 s; script compilation passed. The camera was released after the 240-frame image-quality capture. Package holds remain at 68; prior uncommitted source modification preserved.

Affected regression suite final result: 28 passed in 5.10 s; script compilation passed. The camera was released after the 240-frame image-quality capture. Package holds remain at 68; prior uncommitted source modification preserved.

Image timing diagnosis: saved-frame metric workload median 13.489 ms (p95 13.591 ms) per image, excluding I/O, slightly exceeds the 12.5 ms nominal frame period. In the 240-frame hardware sample, all sensor sequence deltas were +1 despite 28 PTS intervals >25 ms; receive intervals >25 ms occurred 4 times. This separates processing/consumer delay and timestamp anomalies from confirmed dropped frames. Exposure/focus remain NOT ACCEPTED because fixed-scene calibrated evidence is absent; startup frames 0–1 were strong brightness/saturation outliers, while subsequent frames had steadier but highlight-heavy metrics.

Current affected regression run: 28 passed in 5.11 s; Python byte-compilation and diff whitespace checks passed. No soak or camera capture was repeated in this continuation.

Final sprint additions: calibration input loader now rejects corrupt/incomplete session data with explicit errors; 30/30 synthetic dataset images load through this validator (software-only). All five sampled hardware PNG exports match indexed hashes (5/5), with 240/240 distinct source frames. Startup brightness outliers and scene highlights documented; controlled focus/exposure acceptance remains unverified. Regression: 33 passed in 5.10 s.

Final three-workstream audit: no genuine OV9281 calibration-target images; ChArUco detection 0/5 on saved scene samples; physical board scale unmeasured. Saved scene metrics show first-two-frame startup outliers and later bright-window highlights; controlled focus/exposure acceptance remains unverified. Existing local raw Gazebo-labelled project frames are from SITL synthetic/VIO-model runs, not the VPS clipped failure. Remote reproduction inputs are still unavailable. No new soak or rendering run was performed.

1 Dec camera-only sample: 240/240 valid, 240 unique hashes, zero sequence gaps, exposure/gain readback 681/100; PTS median 12.514 ms with 28 intervals >25 ms. PTS rate 70.477 fps and receive/processing rate 68.672 fps in analysis-heavy sample. Startup frames 0–1 were dark/bright outliers; post-startup mean and saturation narrowed, but scene contained a bright window and was uncontrolled. No focus/exposure acceptance. Calibration remains blocked: physical target print/scale, lens identity/focus, and genuine ChArUco views are absent. At that point the ACTIVE_PROFILE still selected IMX477; a subsequent approved correction is documented below.


## Active OV9281 profile correction (30 Nov 2026)
Previous `calib/ACTIVE_PROFILE`: `imx477_35mm_nominal_f3m_F4`. Backup preserved at `calib/ACTIVE_PROFILE.before_OV9281_20261130`; new value: `OV9281_hw_lens_pending`. The active profile selects V4L2 `/dev/video0`, GREY 1280x800 and has null intrinsics/distortion. It remains uncalibrated. A no-argument short quality capture at `logs/validation/20261130_active_profile_verify_ov9281/` confirmed 120/120 valid changing frames, zero sequence gaps, median PTS interval 12.514 ms, 13 intervals >25 ms, and clean device release. This does not qualify image quality or calibration. Camera-specific defaults either resolve the active profile or explicitly select this same pending OV9281 profile; the IMX477 profile remains available for explicit bench use. Package holds remained 68.


## Final camera/render qualification checkpoint (30 Nov 2026)

| Workstream | Status | Evidence / remaining dependency |
|---|---|---|
| Camera capture reliability | BLOCKED for full sequence-gap qualification; duration/timestamp/shutdown checks passed | `docs/validation/CAMERA_30MIN_TEST.md`; original 30-minute logger omitted V4L2 sequence values. |
| Controlled image quality | BLOCKED | `docs/validation/IMAGE_QUALITY_REPORT.md`; samples exist but no controlled target, repeatable illumination, or focus acceptance setup. |
| Real camera calibration | BLOCKED | `docs/validation/CALIBRATION_VALIDATION.md`; only PDF/preview of board exists, without physical ruler verification or real target frames. Lens identity/FOV/focus measurements also missing. |
| Offline image-processing integrity | PASS for existing decode/hash and synthetic data checks | `docs/validation/OFFLINE_VISION_EVALUATION.md`; synthetic results remain software-only. |
| Standalone Gazebo rendering | PASS | `logs/validation/gazebo_render_probe/checker_frame.png`, `.raw`, `server_repro.log`; static non-flight scene, 640×480 RGB with boundary texture. |
| VPS clipped-render reproduction | BLOCKED | `/srv/victim` is absent; missing original raw clipped frame, matching high-resolution world/map package, plugin/runtime setup, and tied logs. |
| Regression testing | PASS | 34 affected tests passed in 4.40 s; see `REGRESSION_TEST_RESULTS.md`. Package holds: 68. |
| Independent safety-review handoff | BLOCKED / preparation only | `FLIGHT_CONTROLLER_SAFETY_HANDOFF.md`; no controller accessed. Separate authorized review remains required. |

No aircraft-control integration or autonomous-flight readiness is established by these camera and rendering checks.

Expedited final check (30 Nov 2026, 16:43 IST): active profile still OV9281 pending; `/dev/video0` free; no camera process left active; apt holds remain 68. No fresh capture, soak, regression run, or Gazebo run was started because the existing evidence covers those checks and no controlled target setup or VPS reproduction package is available. All prior evidence paths above remain preserved.

# Regression test results

Status: **PASS**. On 2026-11-30, `VNAV_PLATFORM=jetson /opt/vnav/current/venv/bin/python -m pytest tests -q`: 557 passed, 4 skipped (531.65 s). Focused OpenCV/shutdown tests previously: 6 passed. Includes GStreamer YES platform check and camera shutdown/release test. `git diff --check` passes. The pre-existing fix `src/vnav_logging.py` remains uncommitted and unchanged in this continuation.

Latest affected checks rerun 30 Nov: camera workflow documentation, V4L2 backend, and OV9281 profiles: **7 passed**. No code change made in this continuation; full suite previously recorded at 557 passed, 4 skipped.

Latest focused run after calibration/render-probe changes: `VNAV_PLATFORM=jetson /opt/vnav/current/venv/bin/python -m pytest tests/test_calib_capture_safety.py tests/test_gazebo_render_probe.py tests/test_jetson_camera_workflow_docs.py tests/test_capture_backend.py tests/test_ov9281_profiles.py tests/test_calib.py -q`: **21 passed in 3.81 s**. Gazebo CLI help confirms `--headless-rendering` is available. Full suite count remains the previously run 557 passed, 4 skipped; not rerun in this update.

Focused suite after probe and calibration safeguards: **24 passed in 4.07 s** (`tests/test_calib_capture_safety.py`, `tests/test_gazebo_render_probe.py`, `tests/test_synthetic_calibration_dataset_integrity.py`, camera workflow docs, capture backend, OV9281 profiles, calibration tests). Full suite result remains 557 passed / 4 skipped from the earlier full run.

New soak-profile logic is covered by `tests/test_camera_soak_profiles.py`, including separate qualification eligibility, fixed durations, gap/duration/release failures. Results are recorded after the focused run below.

Camera image-quality tool added/updated and compiled; focused regression run follows this change. The original camera soak is completed, but its old log lacks sensor sequence numbers; new duration-profile tool logs sequence values.

Final affected tests: **28 passed in 5.10 s** across duration profiles, calibration-capture safeguards, Gazebo fixture, synthetic image integrity, camera workflow documentation, V4L2 backend, OV9281 profiles and calibration pipeline. `py_compile` passed for the soak/image-quality/calibration scripts. No camera process owned `/dev/video0` after capture. Package holds remain 68.

Final affected tests: **28 passed in 5.10 s** across duration profiles, calibration-capture safeguards, Gazebo fixture, synthetic image integrity, camera workflow documentation, V4L2 backend, OV9281 profiles and calibration pipeline. `py_compile` passed for the soak/image-quality/calibration scripts. No camera process owned `/dev/video0` after capture. Package holds remain 68.

Re-run for the current report/calibration-instruction update: **28 passed in 5.11 s**. Python byte-compilation of the camera soak, image-quality, camera-soak core, and calibration capture scripts passed; `git diff --check` passed. No camera capture or soak was repeated.

Final sprint regression: **33 passed in 5.10 s** across calibration-session validation, calibration, camera profiles/workflow, soak profiles, Gazebo render fixture, capture backend, and synthetic dataset integrity. Also verified five exported hardware sample PNGs against indexed hashes and validated all 30 synthetic session images through the new calibration loader. `git diff --check` passes.

No source changes were made in this final three-workstream audit, so the latest relevant regression result remains 33 passed in 5.10 s from the calibration-data validator/image integrity/Gazebo fixture suites. Report-only updates did not require another regression run. Package holds remain 68.

No software source changed in the 1 Dec image sample; the previously verified 33-test affected suite remains the current regression result. No full or focused suite was rerun unnecessarily. New measured camera evidence is stored separately and has no changes to test code.


Active profile correction regression on 30 Nov: `tests/test_profile.py`, `tests/test_calib.py`, `tests/test_health_mavlink_vio.py`, `tests/test_ov9281_profiles.py`, `tests/test_jetson_camera_workflow_docs.py`, and `tests/test_calib_capture_safety.py`: **34 passed in 4.40 s** on the final run. The first run exposed an IMX477-resolution assumption in a static-mask unit fixture; it was corrected to select the IMX477 fixture explicitly, and the affected suite then passed. The profile test now asserts the global default is OV9281 V4L2, 1280x800 GREY, with null `fx_px`; workflow checks confirm capture scripts use the profile-selected backend and synthetic replays stay on a synthetic profile. Python byte-compilation of all seven touched camera/replay entry points passed. `git diff --check` passed and package holds remained 68.

Expedited checkpoint (30 Nov 2026): no code or configuration was changed in this validation pass, so the applicable latest regression remains the previously executed 34-pass focused suite above; it was not repeated. Read-only checks confirmed 68 package holds and no process owning `/dev/video0`.

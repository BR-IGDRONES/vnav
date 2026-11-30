# OV9281 calibration procedure: FALLBACK (manual, bench, chart-based)

**This is the fallback manual procedure.** The main path, decided 26 Nov 2026, is camera-agnostic automatic calibration: online estimation of intrinsics, distortion, camera-IMU extrinsics and time offset, plus boresight and scale from VPS, with a convergence check before any value is trusted. That is a separate goal, not built yet (it comes after the fixes). Use this page when the automatic path is not available, or to check it against a known board.

# OV9281 calibration procedure (MoP v2.0, Phase 2 for the navigation camera)

Status: NOT RUN. Written for the operator, 26 Nov 2026.
Profile: `calib/profiles/OV9281_hw_lens_pending/` (hardware-detected, uncalibrated).
`calib/ACTIVE_PROFILE` selects `OV9281_hw_lens_pending` for the connected daylight camera. This profile remains explicitly uncalibrated; switching the active pointer does not add or imply intrinsic calibration.

Pass criterion (MoP, operator decision C1, 23 Nov 2026): reprojection error below 0.5 px on the calibration images and on at least 10 held-out views, and straight lines measured as straighter after undistortion.

## 0. Known limits (read first)

- **Lens:** the M12 lens is not confirmed (83 or 110 degrees). The focal length is unknown and is what the calibration measures. Do not use any field-of-view figure from this page as a value.
- **Focus:** the MoP says to focus at infinity and lock the ring. A wide lens focused at infinity is sharp only from some distance outward. The board must sit where it is sharp, so check sharpness first (section 2).
- **Board size:** the printed A3 board (7 x 5 squares of 50 mm, pattern 350 x 250 mm) is small for a wide lens at a distance where it is sharp. Square size in pixels = f_px x 0.05 m / distance. Below about 15 px per square, corner accuracy drops. If the board is not sharp at 1.5-2 m, print a larger board (100 mm squares) before continuing. That board file is not made yet.

| Lens (unconfirmed) | f_px | 1 m | 1.5 m | 2 m | 3 m |
|---|---|---|---|---|---|
| 110 deg | 448 | 22 px | 15 px | 11 px | 7 px |
| 83 deg | 723 | 36 px | 24 px | 18 px | 12 px |

Square size in pixels for the A3 board (50 mm squares). Board width in the image at 1 m: 110 deg gives 166 px (13 % of 1280); 83 deg gives 268 px (21 %).

## 1. Prepare (no camera needed)

1. Check the board is printed at 100 % and measured: the 100 mm line and one 50 mm square with a ruler (`calib/board/PRINTING.md`). Mount it flat on rigid backing.
2. Check the profile loads:

```
cd ~/vnav && ~/vnav/.venv/bin/python -I -c "import sys; sys.path.insert(0,'src'); from vnav_profile import load_profile; p=load_profile('OV9281_hw_lens_pending'); print(p['profile_id'], p['capture']['backend'], p['capture']['device'])"
```

Expected output: `OV9281_hw_lens_pending v4l2 /dev/video0`

3. Mount the M12 lens and remove the cap. Confirm the camera is on CAM0 (operator-confirmed). The OV9281 uses the V4L2 path, not Argus.

## 2. Focus at infinity and lock (operator, physical)

Point the camera at a distant, detailed scene (tens of metres). Run the sharpness reading below, turn the M12 focus ring slowly, and watch the number. The best focus is the maximum. Save the script as `/home/jetson/vnav/scripts/ov9281_sharpness.py` first (the file is not created by this document):

```
cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/ov9281_sharpness.py
```

What the script does: opens the camera through the profile path, reads 20 frames after a warm-up, and prints the variance of the Laplacian over the centre crop (higher is sharper). Tighten the lock ring at the best position and mark it with tape. Record the number and the scene in the session notes.

Note: `scripts/focus_check.py` is Argus-only and cannot read this camera (triage item B-2). The script above replaces it until B-2 is fixed.

## 3. Choose the board distance

Hold the board at 1.0, 1.5 and 2.0 m. For each distance, run the sharpness script and check by eye that the corners are sharp. Use the nearest distance at which the board is sharp and the squares are at least about 15 px (110 deg) or 24 px (83 deg). Record the distance.

## 4. Capture (about 40-60 views, board covering the frame)

```
cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/calib_capture.py --profile OV9281_hw_lens_pending --session ov9281_YYYYMMDD --frames 60 --every 2
```

Replace YYYYMMDD with today's date. Capture explicitly selects the OV9281 profile to make the dataset provenance unambiguous. The script refuses to overwrite a non-empty session directory. Expected output: `logs/calib/<session>/view_000.png` onwards, and `index.json` with `frames_kept` 60.

Between views, move the board so that the whole frame is covered: corners near all four edges and the centre. Use tilts of about 20-45 degrees and 2-3 distances within the range chosen in step 3. Keep the board still for each view.

Exposure: `calib_capture.py` does not yet set the OV9281 exposure control (its units are not verified; triage item B-1). Use the camera's current values (exposure 681 and analogue gain 100 at read-out). Record them. Do not change exposure during a session.

## 5. Calibrate and check

```
cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/calib_run.py logs/calib/ov9281_YYYYMMDD --profile-id OV9281_hw_lens_pending
```

Outputs go to `logs/calib/<session>/calib/`: standard and rational YAML, `coverage.png` and `report.json`.

Check in `report.json`: fit RMS, held-out RMS, and the number of held-out views (at least 10 held out).

Pass: fit RMS below 0.5 px AND held-out RMS below 0.5 px with at least 10 held-out views, and undistorted straight lines straighter.

If it fails, record the numbers and do not promote the profile. Do not change the pass criterion.

## 6. Promote the profile (only after a pass and the operator's approval)

The calibration writes only into the session folder. Copying a validated result into `calib/profiles/` is a separate step; use a new profile id (for example `OV9281_<lens>_bench_calibrated`) and keep the pending profile and all existing profiles. The active pointer remains the pending profile until real calibration passes review.

## 7. Record

Knowledge Base entry (after approval): lens model, field of view as measured, focal length with its uncertainty, distortion, reprojection RMS (fit and held-out), board distance, number of views, date and session path. Until then the profile stays "uncalibrated".

## 8. Physical measurements still required (operator checklist)
- Identify and record the actual M12 lens model; measure its field of view/intrinsics rather than choosing the 83° or 110° example.
- Print `calib/board/charuco_7x5_50mm_A3.pdf` at 100%; ruler-check the 100 mm line and 50 mm square (each within 0.5 mm); mount it flat on rigid backing and record the measured dimensions.
- Confirm focus is locked and the board is sharp at each chosen distance; record camera-to-board distance. Keep the board evenly lit with no glare or shadow across the pattern.
- After the existing camera soak has released `/dev/video0`, capture 40–60 views using `--profile OV9281_hw_lens_pending` into a new, empty session. Cover centre and all frame edges, use varied 20–45° tilts and 2–3 distances, and record profile, lens, focus, board measurement, exposure/gain readback, timestamp and session path.
- Require at least 10 held-out views and apply the unchanged MoP criteria: fit and held-out RMS each <0.5 px and straight-line residual improves. Do not copy output into a camera profile or change `ACTIVE_PROFILE` as part of capture/validation.

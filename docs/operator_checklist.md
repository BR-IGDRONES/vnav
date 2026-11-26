# Operator checklist (one list, in the order to do it; 26 Nov 2026)

Everything here needs you (physical, network, or a decision). Each item says what to do, the exact command, and what to report back.

## A. Camera (OV9281) at the bench, with nothing else running

1. **Lens answer.** Read the lens barrel or box: field of view (83 or 110 degrees) and IR-cut filter (yes or no). Report it. The profile keeps the focal length pending until the calibration measures it.
2. **Focus at infinity and lock.** Point the camera at a distant, detailed scene and run:
   `cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/ov9281_sharpness.py`
   Turn the M12 focus ring slowly and keep the position with the highest number. Tighten the lock ring; mark it with tape. Report the best number.
3. **Board check.** Print `calib/board/charuco_7x5_50mm_A3.pdf` at 100 % (no fit to page). Measure the 100 mm line and one 50 mm square with a ruler. Mount flat on rigid backing. Report the measured values.
4. **Board distance.** Hold the board at 1.0, 1.5 and 2.0 m, running the sharpness command each time. Report the distance at which the board is sharp and the squares are at least 15 px (110 deg) or 24 px (83 deg). If none is sharp at 2 m, tell me: a larger board is needed.
5. **Calibration capture** (about 40-60 views, covering the frame):
   `cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/calib_capture.py --session ov9281_YYYYMMDD --frames 60 --every 2`
   Report the session folder and `frames_kept`.
6. **Calibration run:**
   `cd ~/vnav && ~/vnav/.venv/bin/python -I scripts/calib_run.py logs/calib/ov9281_YYYYMMDD --profile-id OV9281_hw_lens_pending`
   Report fit RMS, held-out RMS and the number of held-out views. The pass is below 0.5 px on both, with at least 10 held-out views. Do not promote the profile yet.
7. **Camera window.** From the desktop terminal (not SSH):
   `cd ~/vnav && SECONDS_RUN=90 demo/run_camera_demo.sh`
   Check the window shows the grey image, tracks, the health flag, fps, processing latency and capture jitter. Report what you see, and whether the image is sharp.

## B. Demo, with the laptop on the same network

8. **Laptop IP.** Find the laptop's IP address on the network (`ip addr` on the laptop). Start the ground station (Mission Planner or QGroundControl) listening on UDP 14550.
9. **Nominal flight with telemetry:**
   `cd ~/vnav && demo/run_sitl_demo.sh <laptop-IP>`
   Check the telemetry shows the climb, the route and the landing. Takes about 7 minutes; the report takes about 4.5 minutes more. Report whether the telemetry arrived.
10. **Failsafe demo** (optional, about 9 minutes): `cd ~/vnav && demo/run_failsafe_demo.sh <laptop-IP>`. Check the ground station shows the EKF failsafe and the LAND.

## C. Physical tests (from the earlier checklist, still open)

11. **Wall slow and wall fast** (page removed from view; plain wall in view; check the first frame before starting): `python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "wall slow"` and then `--label "wall fast"`. Move slowly, then quickly.
12. **Polythene slow and fast** (polythene in view; page out of view): `--label "poly slow"` then `--label "poly fast"`.
13. **Paper defocus:** white paper 2-5 cm in front of the lens; do not touch the focus ring; `--label "paper defocus"`. Expect LOST almost always.
14. **Page show fixed:** page in view; `--show --label "page show fixed"`. Expect about 29 Hz and 0-1 missing frames (the old camera path; the OV9281 runs at 80 fps now, so this is for the IMX477 only if reconnected).
15. **Slide test (known path):** tape 1.00 m on the floor parallel to the page; `python3 -I scripts/record_clip.py --seconds 5`, sliding the camera exactly 1.00 m in about 4 s. Report the start time.
16. **Power supply label:** read the adapter label `OUTPUT … V … A` and send it as printed.
17. **IMX477:** tell me if it is reconnected (today it is not connected; nothing was changed for it).

## D. Decisions (no hardware)

18. **Land or AltHold** for test flights with a safety pilot. FS_EKF_ACTION stays 1 (Land) until you decide otherwise.
19. **Linger for unattended runs.** Overnight runs survive a session end only if the user manager keeps running after logout. The current setting is Linger=no. To enable it: `sudo loginctl enable-linger jetson`. Not run. Your decision.
20. **Gazebo closed loop** (45-minute time box): yes or no, and when.
21. **Merge `dev` and tag `demo-v2`:** only after the regression is reviewed (proposed, not done).

## Report back, in one message
Items 1-7 (camera results and the numbers), 8-10 (telemetry seen, yes or no), 11-17 (the physical results), 18-21 (decisions).

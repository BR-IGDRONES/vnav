# Results summary (simulation only, 24 Nov 2026)

**Labels for every number here:** SITL (ArduCopter 4.7.3, built-in physics), synthetic world, calculated OV9281 2.8 mm profile,
**VIO ERROR MODEL (not image-based VIO)** for all flight runs. VPS is image-based. Nothing was sent to a real flight controller.
Full list: `docs/test_register.md`. Each run has `report.md` and `sitl_replay.mp4` in its folder.

| Test | Result | Key numbers | Report |
|---|---|---|---|
| Nominal route with landing | PASS (route and landing), 2-sigma FAIL | filter median 3.9 m, p95 7.1 m; EKF median 5.9 m; 2-sigma coverage 0.56 | logs/closed_loop/nominal_landed/report.md |
| Fix removal 25 % | completed; 2-sigma FAIL | 156 of 292 VPS accepted; filter median 4.3 m; coverage 0.57 | logs/closed_loop/fail_drop25/report.md |
| Fix removal 50 % | completed; 2-sigma FAIL | 107 of 293 accepted; filter median 4.7 m; coverage 0.59 | logs/closed_loop/fail_drop50/report.md |
| Fix removal 75 % | completed; 2-sigma FAIL | 55 of 302 accepted; filter median 6.5 m; coverage 0.45 | logs/closed_loop/fail_drop75/report.md |
| Forced LOST 30 s | EKF3 failsafe fired (LAND 8 s after LOST) | EKF error max 42 m; landed 296 s; coverage 0.35 | logs/closed_loop/fail_lost30/report.md |
| GPS_INPUT stream stop | EKF3 failsafe fired (LAND 8 s after stop) | EKF error median 26 m, max 63 m; landed 301 s; coverage 0.21 | logs/closed_loop/fail_streamstop/report.md |
| Gazebo smoke test (MoP 11.2) | PASS | holds 5.0 m for 45 s; arming checks on; RAM 3.5 of 7.5 GB; SoC 48-49 C | logs/gazebo/smoke_rec3/report.md |
| MAVProxy mode GUIDED by name | PASS (fixed) | cause: pymavlink default vehicle type | logs/mavproxy_fixed_mode.log |

## What this says, plainly
- The chain works end to end in simulation: the vehicle flies the 1.8 km route, lands and disarms, and ArduPilot's EKF failsafe acts when fixes stop.
- The uncertainty the filter reports is too small. The 2-sigma band covers the truth 21-59 % of the time, against a MoP target of 90 %. This is the main open problem for the filter.
- Forced LOST and stream stop both trigger the EKF failsafe (LAND) within 8 s. The route is not completed in those runs.
- Frame-to-send latency is under 250 ms in all runs except one spike of 759 ms during the forced-LOST run (open, not yet explained).

## Not yet done
- Source switching with RC option 90 (MoP 11.4 / decision C5).
- Honest simulation: map and view differences, boresight, AGL error, timestamp jitter, look-alike map through the filter (Part 4).
- Image-based VIO climb test (Part 5).

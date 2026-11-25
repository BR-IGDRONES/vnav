# Results summary (simulation only, 24-25 Nov 2026)

> **FILTER UNCERTAINTY: NOT A PASS.** Coverage of the 95 % ellipse is below the 90 % target in every run so far (MoP 9.2).
> The accuracy fields sent to ArduPilot come from this uncertainty, so EKF3 currently trusts the position too much.
> Status and open decisions: docs/status.md section 5V.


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


## Filter coverage, corrected metric (25 Nov 2026)

The old metric (error <= 2 x sqrt(trace)) is not a 2-D coverage. The honest metric is NEES = d^T P^-1 d, with coverage on
the 95 % ellipse (NEES <= 5.991, chi-square, 2 dof). Older runs log only sqrt(trace), so their coverage is an isotropic approximation.

| Run | Covariance | Old metric % | 95 % ellipse coverage % | Median NEES |
|---|---|---|---|---|
| nominal_landed (original filter) | isotropic approx | 58.2 | 47.1 | 6.6 |
| tune_nominal (original filter) | isotropic approx | 44.2 | 19.7 | 12.5 |
| m_h1.0_s1.5 (fixed filter prior 2 % / 1.5 deg, short route) | full 2x2 | 60.9 | 62.8 | 4.7 |

Remaining cases (fixed filter; injected heading 0.5, 1.0, 2.0 deg and scale 0.5, 1.5, 3 %; full-length nominal and fix removal
25/50/75 %) are filled in when they finish. See docs/test_register.md.

**Reading the coverage numbers (correction, 25 Nov 2026):** a low percentage means the filter is over-confident (errors larger than its reported spread), not too wide. The scale 0.5 % row is over-confident as well.

## VPS fix-error correlation and how the filter handles it (26 Nov 2026)

Measured from logged VPS fixes (`scripts/vps_error_correlation.py`, truth at capture time; not used inside the filter):

| run | fixes | total sd E / N (m) | lag-1 rho E / N | bias sd E / N (m) | uncorrelated sd E / N (m) |
|---|---|---|---|---|---|
| v5_h0.5_s1.5 | 109 | 0.506 / 0.45 | 0.948 / 0.969 | 0.493 / 0.443 | 0.116 / 0.079 |
| tune_nominal | 204 | 0.833 / 0.929 | 0.959 / 0.983 | 0.815 / 0.921 | 0.169 / 0.12 |
| m_h1.0_s1.5 | 110 | 0.685 / 0.592 | 0.976 / 0.962 | 0.677 / 0.58 | 0.107 / 0.116 |

Consecutive VPS fixes are 95-98 % correlated: the fix error is bias-dominated (slowly varying, from the shared tilt and map offset). The uncorrelated part is about 0.1 m per axis.

How the filter handles it: the posterior is floored at the BIAS part of the fix error (0.5 m per axis), not the total (0.9 m). Averaging fixes as if independent would over-shrink the spread; the floor stops that. Tuning (one short case each): floor 0.4 m and 0.5 m gave the same coverage (100 %) and similar NEES, so the floor is not the main source of width; the 2 % scale prior was (1 % gives mean NEES 1.54). The floor is one fixed setting for all v7 cases.

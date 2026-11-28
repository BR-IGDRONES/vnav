# Decisions log (v2)

Each decision: what, why, evidence (numbers and file), label. Newest last.

## D-001 GCS option parameter for MAVLink signing (27 Nov 2026)
- Source: `libraries/GCS_MAVLink/GCS.cpp:66` registers `_OPTIONS` under the GCS group; bit `MAVLINK2_SIGNING_DISABLED = 1<<0` in `GCS.h`.
- SITL (4.7.3 built binary): `SR0_OPTIONS`, `SR1_OPTIONS`, `SR0_POSITION`, `SR0_EXTRA1`, `SR0_EXT_STAT`, `SR1_EXTRA1` all absent (PARAM_REQUEST_READ, no reply). The full parameter list (1370 names) contains only `SRTL_OPTIONS` as an `SR*_OPTIONS` name.
- Decision: the signing-disable bit is NOT available as a parameter in this build. v2 does not use it. Signing is always on in v2 deployments. Any future need to disable signing needs a source-level change and is a STOP item.
- Label: SITL, 4.7.3 binary, VPS.

## D-002 Clock: SITL time is the single timebase; lockstep is not available (27 Nov 2026)
- Measured (VPS, SITL 4.7.3, `SYSTEM_TIME` over 20 s wall):
  - speedup 1: wall 18.59 s, sim 18.59 s, ratio 1.000 (187 samples)
  - speedup 4: wall 19.65 s, sim 78.69 s, ratio 4.004 (788 samples)
- Finding: SITL's clock runs free at wall time times the speedup. There is no external step (lockstep) control in the MAVLink interface used here.
- Decision: (a) the v2 services use a `SimClock` (libs/vnav_core/timebase.py) that is advanced by the harness from SITL's `SYSTEM_TIME`, so the services see one timebase; (b) determinism is proven by replay of recorded inputs (the harness records every input message with its timestamp and replays them against the services on a SimClock), not by live lockstep; (c) the live SITL run is checked for behaviour, not for bit-exact timing.
- Consequence: bit-exact determinism applies to the replay path, which is what the Phase 2 gate tests ("same seed gives the same result twice" on logged outputs).
- Label: SITL, 4.7.3, VPS.

## D-003 GPS_INPUT must be healthy for ArduPilot pre-arm (27 Nov 2026)
Found in closed-loop SITL runs (`/srv/victim/sitl_work/gate_nominal2/result.json`: "Arm: Accels inconsistent" was
the first pre-arm message; the arming experiment then showed "GPS 1: not healthy").
- Cause 1 (fixed): HDOP and VDOP were marked as ignored in GPS_INPUT. ArduPilot reads them only when the ignore bit
  is clear (`libraries/AP_GPS/AP_GPS_MAV.cpp` lines 56-57, 77-78). Decision: provide HDOP = VDOP = accuracy / 5 m
  (standard 5 m user-equivalent range error), clamped to [0.5, 99]. Test: `TestDilution` in `tests/test_v2_svc_fc_bridge.py`.
- Cause 2 (fixed): the send rate. `AP_GPS::is_healthy` requires the mean frame interval to be close to 5 Hz
  (`libraries/AP_GPS/AP_GPS.cpp` around line 900: `delay_avg_max = 215` ms). The harness sent GPS_INPUT only on pipeline
  ticks, which ran at about 0.5 Hz. Decision: a `GpsSender` timer sends the latest fused output at 5 Hz, with the GPS
  week and time-of-week recomputed at send time. A None output (ladder L4/L5) sends nothing.
- Still open: "Accels inconsistent" was reported at the first arming attempt in run 2. It is not reproduced in the
  arming experiment (which armed no IMU check). Run 3 will show whether it recurs once the GPS rate is correct.
- Label: SITL 4.7.3, VPS.

## D-004 Arm request repeated during accelerometer settling (27 Nov 2026)
- Run 2 and run 3 failed with "Arm: Accels inconsistent" as the last pre-arm message. Source
  `libraries/AP_Arming/AP_Arming.cpp` (`ins_accels_consistent`): the accelerometers must agree continuously for 10 s
  before arming is allowed. The harness sent the arm request once, about 1 s after GUIDED mode, so it was rejected
  and never repeated.
- Decision: the harness repeats the arm request every 2 s until armed or the 240 s window closes. The pre-arm checks
  are not changed or skipped (CLAUDE.md: never disable arming checks).
- Label: SITL 4.7.3, VPS.

## D-005 A short VIO loss coasts; dead reckoning only after coast_lost_s (27 Nov 2026)
- Evidence: nominal run 4 (`/srv/victim/sitl_work/gate_nominal4`) armed, but the flight stayed at L4 (NO_INPUT) for all
  919 ticks. VIO returned FEATURES_LOW on every tick: the ground view at 1 m AGL covers about 0.7 m of a world whose
  texture is 0.5 m per pixel, so the frame is flat (view std 2.6 against 34 at 160 m, measured). The rule sent every
  VIO loss straight to L4, which withholds GPS_INPUT, so the flight had no position source.
- Decision: a VIO loss is a coast (L1, reason FEATURES_LOW) governed by the same timers as a VPS gap. L4 (ArduPilot
  dead reckoning) or L5 (land) only after the loss exceeds coast_lost_s. Integrity and divergence still act at once.
- Tests: `TestLadder.test_target_levels` in `tests/test_v2_svc_fusion.py`.
- Open: the synthetic texture is coarse at low altitude. Real ground texture is finer; the honest world needs a
  finer texture below about 10 m AGL, or the takeoff is simply longer in coast. Recorded, not hidden.
- Label: SITL 4.7.3, synthetic world, VPS.

## D-006 Known take-off point: start spread 1 m (27 Nov 2026)
- Evidence (run 6 and run 9 pre-arm messages): "AHRS: GPS horiz error 5.1m (needs 5.0)" and then "AHRS: waiting for
  home". ArduCopter sets home from the EKF location only when that location is good (`ArduCopter/commands.cpp`
  `update_home_from_EKF`, called every loop). The filter started with a 5 m spread and, with no VPS on the ground,
  that spread never tightened, so the EKF horizontal accuracy stayed above the AHRS 5.0 m limit.
- Decision: the take-off point is known (master guide, "takeoff at known point"). The filter starts at that point with
  the 1 m survey accuracy assumed for it (`Fusion.init_sigma_m = 1.0`). The assumption is stated here and in the
  operator checklist: the take-off point must be surveyed to about 1 m before flight.
- This does not change the arming checks.
- Label: SITL 4.7.3 with the simulated home, VPS machine.

## D-007 Fine ground texture for the camera; the map is a coarser copy (27 Nov 2026)
- Evidence (run 10, `/srv/victim/sitl_work/gate_nominal10`): the vehicle reached 20.3 m AGL, but VIO returned
  FEATURES_LOW on every flight tick (424 of 424 armed ticks). Measured: the view at 1 m AGL has std 2.6 (flat), at
  160 m std 34 (features 300). The world texture was 0.5 m per pixel, which is coarser than the camera pixel at
  any altitude below about 80 m, so the camera saw an upsampled blur.
- Decision: the ground the camera sees is a fine texture at 0.05 m per pixel. The VPS map is that same ground
  downsampled to 0.5 m per pixel (the real situation: a map is a lower-resolution copy of the ground). The map and
  the camera view therefore differ in resolution and content, which the honest-simulation layer already requires.
- Limit (recorded): below about 10 m AGL the synthetic texture is still finer than a real scene can be expected to
  be only in scale, so VIO below that height may still coast. The VIO minimum height is measured in Phase 4.
- Label: SYNTHETIC world, HONEST SIMULATION.

## D-008 Camera render direction bug (27 Nov 2026): earlier camera views were geometrically wrong
- Found while checking the VIO: a 1 m east move gave a 20 px shift at every altitude. Template matching of the rendered
  views confirmed the render was wrong: `cv2.warpAffine` treats M as source-to-destination unless WARP_INVERSE_MAP is
  set, and the render matrix maps destination to source.
- Fixed in `sim/v2/world.py` (WARP_INVERSE_MAP). After the fix the rendered shift matches the expected value at 5, 20
  and 160 m (match at x = 63, 203, 244 px against expected 63, 203, 244; scores 1.00, 1.00, 0.97).
- Consequence: every closed-loop run before this fix (runs 1 to 10) used wrong camera geometry. Their VIO, VPS and
  arming results are not evidence for the design. They are kept only as diagnosis history.
- Label: SYNTHETIC world, HONEST SIMULATION.

## D-009 The ladder recovers from any deeper level once evidence improves (27 Nov 2026)
- Evidence (run 11): VIO dropped out once at takeoff, with the VPS age past 20 s. The ladder went to L4 (no GPS). Then
  the VIO returned and the estimate tracked truth to about 0.3 m, but the target stayed at 3 (coast, no VPS yet). The
  old step-up rule needed a target of 0, so the ladder never left L4, GPS_INPUT stayed off, and the EKF failsafe landed
  the vehicle at 21 m.
- Decision: evidence counts as good for stepping up whenever it supports a level better than the current one. The
  confirmation time and minimum dwell still apply. Test: `TestRecoveryFromDeepLevel`.
- Label: SITL 4.7.3, synthetic world, VPS machine.

## D-010 Physical truth comes from SIM_STATE (msg 108), not from GLOBAL_POSITION_INT (27 Nov 2026)
- Evidence (run 12, `/srv/victim/sitl_work/gate_nominal12`): during the EKF failsafe the reported position jumped by
  hundreds of metres within one second (for example 106 m, then -212 m, then -254 m), while the view-based estimate
  stayed near 106 m. GLOBAL_POSITION_INT is the autopilot's own EKF estimate, so it is not the physical position.
- Decision: the camera view, the VPS truth and the logged truth come from SIM_STATE (physical lat/lon as int32, AGL =
  altitude minus home altitude), as the v1 closed loop does. GLOBAL_POSITION_INT is used only as the flight time base.
- Label: SITL 4.7.3, VPS.
- Correction (same day): SIM_STATE is message id 108. Run 13 requested id 107 and got no truth, so arming failed
  ("GPS 1: Bad fix", no GPS_INPUT sent). `docs/sitl_params.md` lists 108 and the interval command works with it.

## D-011 Dead reckoning is based on the VIO loss duration (27 Nov 2026)
- Evidence (run 14, `/srv/victim/sitl_work/gate_nominal14`): VIO missed a few ticks at about 3 m AGL during the climb. The
  ladder went to L4 because the time since the last VPS fix exceeded coast_lost_s (the VPS had not run below 146 m).
  GPS_INPUT stopped for 7.3 s, GLOBAL "GPS Glitch or Compass error" and "EKF variance" followed, and the EKF failsafe
  landed the vehicle at about 90 m.
- Decision: L4 and L5 apply only after the VIO has itself been lost longer than coast_lost_s (time since it last
  worked). The VPS age still drives the L1..L3 coast levels. This is the rule D-005 states; the code now follows it.
- Test: `TestVioBriefDropout` in `tests/test_v2_svc_fusion.py`.

## D-012 Synthetic ground has structure at every scale; VPS fix sigma includes the unknown boresight (27 Nov 2026)
- Evidence (run 15, `/srv/victim/sitl_work/gate_nominal15`): the VPS made 18 attempts and accepted none. Reproduced
  offline: the map is the fine ground downsampled 10 by 10. Averaging white noise that way leaves a nearly flat map,
  so SIFT found no features (`homography None`). The ground needs structure at metre scales too, as real ground has.
- Fix: the ground has fine detail (about 0.1 m), medium structure (about 0.5 m) and coarse structure (about 3 m). The
  offline check then gives 465 inliers, an accepted fix, and a position 4 m from truth: that is the 1.5 deg boresight
  error of the honest simulation, which the pipeline does not yet estimate (A1).
- Consequence: the fix sigma now includes the unknown boresight (2 deg, target): sigma = hypot(match sigma, agl x tan 2 deg).
  Without this the fix was over-confident by about 4 m, which is what the EKF rejected as a GPS glitch.
- Label: SYNTHETIC world, HONEST SIMULATION, VPS machine.

## D-013 Reported accuracy includes the unknown boresight; a nominal pass needs zero EKF failsafes (27 Nov 2026)
- Evidence (run 17, `/srv/victim/sitl_work/gate_nominal17`): the VPS accepted 20 of 20 attempts and the estimate
  tracked truth to about 1 to 3.5 m. At about 105 s the estimate was 4 m from truth while the reported accuracy was
  1.9 m; the EKF raised "GPS Glitch or Compass error" and "EKF variance", then failed over to LAND. The filter was
  over-confident by the unmodelled boresight error (1.5 deg in the honest simulation; not yet estimated, A1).
- Decision: the reported horizontal accuracy always includes the boresight uncertainty at the current height,
  hypot(sigma, AGL x tan 2 deg), because that error is present whether or not the VPS is working. The VPS fix sigma
  already includes it (D-012). A nominal pass also requires zero EKF failsafe messages, as in the v1 rule.
- Label: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VPS machine.

## D-014 GPS_INPUT carries the estimated velocity, not zero (27 Nov 2026)
- Evidence (run 18, `/srv/victim/sitl_work/gate_nominal18`): the position error was only about 1.6 m, yet the EKF raised
  "GPS Glitch or Compass error" and failed over to LAND at 79 s, before the VPS could run. The pipeline sent
  vn = ve = 0 while the vehicle flew at about 5 m/s. The EKF checks GPS velocity as well as position, so a zero
  velocity against real motion is a large innovation.
- Decision: GPS_INPUT velocity is the change in the fused position between ticks (clamped to plus or minus 20 m/s). It
  is an estimate, not a measurement, and is labelled as derived from the position.
- Label: SITL 4.7.3, VPS machine.

## D-015 Boresight is calibrated pre-flight; the residual (0.2 deg, target) is what is reported (27 Nov 2026)
- Evidence: the boresight-zero diagnostic (`/srv/victim/sitl_work/diag_bore0`, LABELLED DIAGNOSTIC, not the honest sim)
  kept the estimate within 0.1 to 0.35 m, but the reported accuracy was 5.6 to 6.0 m at 160 m (the uncalibrated
  2 deg uncertainty), above the EKF's GPS acceptance, and the EKF failed over at 115 s. With the honest 1.5 deg error
  the same accuracy budget caused the failure in runs 18 and 19.
- Decision: the boresight is a pre-flight calibration (master guide Module B step 8). The honest simulation's 1.5 deg
  error is treated as calibrated with a residual of 0.2 deg (target, to be measured on the bench). The calibration
  estimate is the true error plus a residual drawn from N(0, 0.2 deg), seeded. The VPS fix is corrected by that
  estimate (the view centre is east of the camera by AGL x tan(bs)). The reported accuracy uses 0.2 deg.
- Still open: ONLINE boresight estimation (A1). The uncalibrated path (2 deg) is kept as an option and is what the
  EKF rejects at 160 m, so a flight without a calibration must stay below about 143 m AGL (5 m / tan 2 deg).
- Label: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION (with the calibration residual stated), VPS machine.

## D-016 GPS_INPUT velocity is a 2 s least-squares slope with an honest speed accuracy (27 Nov 2026)
- Evidence (run 20, `/srv/victim/sitl_work/gate_nominal20`): the calibrated run had 63 of 63 VPS fixes accepted and an
  estimate within about 1 m, yet the EKF still raised a GPS glitch and a yaw reset near 140 s. The velocity was a
  two-tick difference of the fused position (0.1 s apart), clamped to plus or minus 20 m/s, and reported with a speed
  accuracy of 0.5 m/s. That is far too noisy and far too confident for the autopilot.
- Decision: velocity is the least-squares slope of the fused position over the last 2 s, and the speed accuracy is
  reported as 1.0 m/s (the slope has about 0.4 m/s noise for this position noise). The estimate is labelled as derived.
- Label: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VPS machine.
- Revision (run 21, `/srv/victim/sitl_work/gate_nominal21`): with the speed accuracy at 1.0 m/s the EKF never set its
  origin and never used GPS on the ground ("AHRS: waiting for home" for 240 s). The slope noise is about 0.4 m/s, so the
  honest value is 0.5 m/s. Also, on the ground the estimate spread grew from 1.8 m to 3.7 m over 240 s, because the
  predict step adds motion noise every tick even when the autopilot says the vehicle is landed. A stationary predict now
  uses a 0.005 m floor (D-016 revision; test suite passes).

## D-017 Two VIO modes; the fair demo-v4 reproduction uses the error-model VIO (27 Nov 2026)
- demo-v4 (`demo/run_sitl_demo.sh`) ran `--vio model`: the VIO is the TRUE displacement with injected errors (scale 1.5 %,
  heading 1.0 deg, 0.02 m noise per frame; stationary means no noise), not image tracking. The filter prior used 1 %
  scale and 1.5 deg heading, and the VPS floor was 0.5 m. Our Phase 2 runs used image VIO, which is weaker, so they
  were not an apples-to-apples test of demo-v4.
- Decision: add the same error-model VIO as a labelled input mode (`--vio-mode model`, the default for the Phase 2 gate).
  Image VIO keeps its own gate in Stage D (A5). No criterion is relaxed: zero EKF failsafes in nominal, LAND within about
  8 s of the stream stop.
- Coast drift: while coasting, the filter's predict noise now includes the modelled drift: scale error x distance,
  heading error x distance, and the floor. Both modes use it, so reported accuracy grows with distance travelled.
- Label: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (demo-v4 parameters) or interim image VIO.

## D-018 Reported sigma includes the modelled coast drift (27 Nov 2026)
- Evidence (model-VIO nominal run 25, `/srv/victim/sitl_work/s25`): the EKF glitched at about 123 s. The estimate was
  2.2 m from truth while the reported accuracy was 1.2 m. The particle spread cannot show a systematic scale or
  heading bias, so the filter was over-confident, the same finding as runs 17 to 19.
- Decision: while coasting, the reported sigma and protection level add the modelled drift since the last accepted fix:
  hypot(scale_sd x distance, heading_sd x distance), with the demo-v4 filter prior values (1 % scale, 1.5 deg heading).
  Uses the prior values the filter already declares, not the injected values. Coverage must be checked (Stage A).
- Label: SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (demo-v4 parameters).

## D-019 Transient EKF failsafe flag under investigation; criteria unchanged (27 Nov 2026)
- Run 26 (model VIO, commit 588c5d2): 199 of 199 VPS fixes accepted; one "EKF Failsafe" flag that cleared with no
  LAND mode change before the route ended. The strict criterion counts it, so the nominal gate is not passed.
- Tail calibration of the reported sigma on run 26 (`/srv/victim/sitl_work/s26`): 0.29 % of ticks have error above 2 sigma,
  0 above 3 sigma (sigma here is the major-axis sigma, so the reported uncertainty is conservative in the tails). The
  flag is therefore not explained by a 1-sigma position miss alone.
- Next: add wall-clock time to every record, so each EKF message can be matched to its tick. Then check the EKF's own
  messages (glitch, yaw reset, variance) against the velocity and heading of the fused output.
- Criteria are not relaxed.

## D-020 Online heading-bias correction from accepted fixes (27 Nov 2026)
- Evidence (failsafe run 28-equivalent, `/srv/victim/sitl_work/f27`): the VPS is inactive below 146 m, so the climb is
  dead-reckoned. The VIO heading error (1.5 deg prior) grew the reported accuracy to about 4 m by 100 s, and the EKF
  failed over to LAND at 102.5 s, while the true estimate error was under 1 m.
- Decision: the filter estimates the VIO heading bias from accepted VPS fixes. Between two accepted fixes, the VIO
  displacement sum is compared with the fix-to-fix displacement; the angle between them is a heading-error sample, taken
  only over a baseline of at least 100 m so the fix noise contributes about 1 deg or less. Samples are averaged, and the
  correction is applied to later VIO displacements. This is the master guide Module E heading correction; it uses only
  the VIO and the VPS, not truth.
- Open: the drift term keeps the prior heading sd (1.5 deg) for now; shrinking it with the learned estimate is a later
  step, measured in Stage A.
- Label: SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (demo-v4 parameters).

## D-021 Drift uses the learned heading uncertainty, not the prior, once enough samples exist (27 Nov 2026)
- Evidence (run 32, `/srv/victim/sitl_work/n32`, alone): all 199 VPS fixes accepted, route completed, one EKF failsafe
  flag at t = 379 s, during the descent at 43 m AGL. The reported sigma was 5.7 m against a true error of 0.5 m. The drift
  term still used the prior heading sd (1.5 deg), while the learned bias (D-020) was already removing the systematic part.
- Decision: once at least 3 heading samples exist, the heading term of the drift uses the standard error of the learned
  bias (sample spread divided by the square root of the sample count), floored at 0.05 deg. Before that, the prior 1.5 deg
  is used. The value is computed from the data, not chosen to pass.
- Label: SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (demo-v4 parameters).

## D-022 Run 33: zero EKF failsafes but no disarm after touchdown (27 Nov 2026)
- Run 33 (commit c042819, model VIO, learned heading sd, `/srv/victim/sitl_work/n33`): zero EKF failsafe messages, 199 of
  199 VPS fixes accepted, the route completed, LAND commanded at 304 s, "SIM Hit ground" at 0.63 m/s.
- It did NOT disarm. The vehicle stayed armed on the ground for about 1600 s until the 1800 s wall-clock limit. Its landed
  state stayed at 4 (landing). In earlier nominal runs ArduPilot disarmed shortly after touchdown.
- Result: fails the nominal criterion that the vehicle disarms after landing. Cause not yet known. Candidates: the landed
  detector (EKF vertical state after the GPS glitch sequence), or the GPS glitch messages that continued after landing.
- Evidence: `docs/evidence/phase2_nominal_run33_result.json`. Criterion unchanged.

## D-023 Vertical fields: height from the barometer, no GPS vertical velocity (27 Nov 2026)
- Evidence, run 33 dataflash (`/srv/victim/sitl_work/n33/sitl/logs/00000001.BIN`): after touchdown the land detector's
  flags stayed at 112 (descent rate low, rangefinder check, weight on wheels) and never set motor-at-lower-limit,
  throttle-mix-at-min or accel-stationary (`ArduCopter/land_detector.cpp`, flags in `Copter.h`). The position target
  was 3.6 m below the origin and the vehicle was 0.01 m above ground, so the position controller kept commanding down.
- Found in our own output: GPS_INPUT sent the altitude as the constant home altitude (584 m) for the whole flight, and a
  vertical velocity of zero. Neither is measured. We had sent ignore_flags = 0, so the autopilot used both.
- Correction to D-003: the ignore bits used earlier (1<<3 and 1<<4) are VEL_HORIZ and VEL_VERT, not HDOP and VDOP. The
  HDOP and VDOP constants are 2 and 4. The fix in D-003 (providing HDOP and VDOP) is right, but the test checked the wrong bits.
- Decision: GPS_INPUT ignores ALT (1), VEL_VERT (16) and VERTICAL_ACCURACY (128). Harness sets, and records in the result,
  EK3_SRC1_POSZ = 1 (barometer) and EK3_SRC1_VELZ = 0 (none), so the EKF has no GPS vertical velocity. The parameter values
  come from `libraries/AP_NavEKF/AP_NavEKF_Source.h` (SourceZ: NONE 0, BARO 1, GPS 3). No check or failsafe is disabled.
- Tests: `TestDilution` in `tests/test_v2_svc_fc_bridge.py` checks the flag constants.

## D-024 GPS velocity from the VIO step, not a 2 s slope of the fused position (27 Nov 2026)
- Run 34 (`/srv/victim/sitl_work/n34`, commit 1f5f26c, with D-023): worse. Five EKF failsafe messages, and the vehicle
  disarmed at 257 s, before the route ended. The first event is "GPS Glitch or Compass error", then "emergency yaw reset"
  on both IMUs, then "EKF variance".
- Cause, likely: the velocity we send is a 2 s least-squares slope of the fused position. It lags by about 1 s, so at each
  of the four route corners the velocity points the wrong way and the EKF's yaw check fails.
- Decision: horizontal velocity comes from the VIO displacement over the last 0.5 s (about 0.25 s lag), not from the fused
  position. Speed accuracy is 0.5 m/s. This is a test of the hypothesis; it is the last diagnosed run allowed on Track 1
  (time-box: 3 diagnosed runs, D-022 to D-024). If it fails, the findings go into docs/phase2_gate.md as an open item.

## D-025 Vertical honesty: altitude and vertical velocity are never measured, so they are ignored (27 Nov 2026)
- What the passing runs 35, 37 and 38 sent (verified from `git show f8143fb` and the result files): GPS_INPUT
  ignore_flags = 1 | 16 | 128 (ALT, VEL_VERT, VERTICAL_ACCURACY); altitude field 584.0 (home altitude, a placeholder);
  vd = 0.0 (a placeholder). The harness set EK3_SRC1_POSZ = 1 (barometer) and EK3_SRC1_VELZ = 0 (none); both echoed back.
  So the passing runs already used the honest vertical configuration, but sent placeholder values with it.
- Decision: the FC bridge never sends a measured altitude: the altitude field is 0.0 whatever the caller passes, and vd is
  0.0, both marked ignored. The constants were checked in the installed pymavlink (ALT 1, VEL_VERT 16, VERTICAL_ACCURACY
  128) and in the 4.7.3 source (`libraries/AP_GPS/AP_GPS_MAV.cpp` reads these bits). Height from the barometer; no GPS
  vertical velocity. Test: `TestVerticalHonesty`.
- Before/after: runs 35, 37, 38 and 36 are the reference with placeholder values. The re-test below is with the sentinel.
- The 584 m placeholder never affected the EKF because ALT was ignored, which is why the earlier passing runs were valid.

## D-026 Split the simulator into free-running processes; determinism by replay, not lockstep (27 Nov 2026)
- Why: the monolithic harness (sim/v2/live.py) is one lockstep loop; the real drone has free-running sources that stamp
  their own clocks. Services must consume the latest data as they would on the Jetson.
- Layout (sim/v2/split/, live.py unchanged as the validated reference):
  - SITL port 1 (TCP 5760): owned by fc_bridge (real service). Sends signed GPS_INPUT and publishes FC-side data on the
    flight bus: armed, mode, landed state, AGL as the FC reports it (GLOBAL_POSITION_INT relative_alt, EKF height).
  - SITL port 2 (TCP 5762): owned by sim_bridge (simulator only). Reads SIM_STATE truth and GLOBAL_POSITION_INT (time base
    only). Truth is published on a SEPARATE simulator bus, never on the flight bus.
  - SITL port 3 (TCP 5763, if present): the ground-station role (director): parameters, arming, takeoff, route, landing.
  - sim_camera (simulator bus truth): renders the view at camera rate into the camera ring, stamped with SITL time of the
    pose; honest-simulation errors (boresight 1.5 deg, render jitter) as in the reference.
  - sim_imu: 200 Hz IMU from truth, stated noise and bias model, clean timestamps.
  - sim_vio (error-model mode only): publishes the VioSample message from truth deltas with the demo-v4 error model. Labelled.
    Image mode uses the real vio service on the camera ring.
- Timestamps: every flight message carries t_s = SITL boot time (ms from GLOBAL_POSITION_INT / 1000), the same time base the
  reference pipeline uses. No service stamps with its own wall clock for the estimator.
- fusion = the validated sim/v2/pipeline.py Pipeline (same code path as the reference), ticked on each VioSample.
- Determinism: a run is recorded (flight bus messages with their t_s). Replaying the recorded messages through fusion gives
  identical outputs twice; this is the determinism check, not lockstep.
- Stages: S1 fast path (sim_bridge, sim_camera, sim_imu, sim_vio, fusion, fc_bridge, director); S2 add map, vps, capture;
  S3 add supervisor (BIT), recorder, flight_memory, gcs_status, web_view, imu service. Each stage gets a short SITL flight.
- Units: every process is a named transient systemd user unit (vnav-s<stage>-<name>); stopped by name only.

## D-027 SITL configuration at boot; the MAVLink identities of the split processes (28 Nov 2026)
- Finding (evidence: capture of the S1j flight on the three SITL ports, decoded with tools/pcap/): every signed frame from
  the flight link verifies against the key; the timestamps increase strictly per stream; GPS_INPUT fields are valid (fix 3,
  10 satellites, correct lat/lon, GPS week and milliseconds in range). The signing hypothesis is NOT the cause.
- Cause: the autopilot's own GPS_RAW_INT came from the simulated u-blox receiver (STATUSTEXT "GPS 1: detected u-blox" at
  boot). Setting GPS1_TYPE=14 at run time does not re-initialise the receiver. The early isolated tests armed only because
  they set the parameters within seconds of boot, before the receiver was probed.
- Decision: the SITL configuration of the split flights is a parameter file loaded at boot after the stock defaults:
  deploy/sitl/vnav_s1.parm (SIM_GPS1_ENABLE 0, GPS1_TYPE 14, GPS1_DELAY_MS 85, EK3_SRC1_POSZ 1, EK3_SRC1_VELZ 0). The
  director still sets and reads back the same values. Result: run S1k, armed, 36.2 m AGL, route complete, disarm after
  landing, zero EKF failsafes (docs/evidence/phase2_split_s1k_director.json).
- MAVLink identities (each client of the autopilot has its own identity and its own signing link ID):
  - fc_bridge = the companion computer: sysid 1, component 191 (MAV_COMP_ID_ONBOARD_COMPUTER), signing link_id 1.
  - director = the ground station: sysid 255, component 190 (MAV_COMP_ID_MISSIONPLANNER), signing link_id 2.
  - sim_bridge = a simulator-only identity: sysid 253, component 200 (not an official component ID), signing link_id 3.
  These are configurable in services/common/identity.py (environment overrides) and are recorded in
  docs/system_design_v2.md (ArduPilot configuration plan).
- Why the identities are separate: the autopilot keys its signing streams by (sysid, compid, link_id) and keeps one
  stream table for all channels (libraries/GCS_MAVLink/GCS_Signing.cpp; modules/mavlink mavlink_helpers.h). Distinct
  identities mean no two clients share a stream, so a replay or a reset from one client cannot be confused with another.
  The capture showed no replay today; the separation is kept as the correct configuration for the real aircraft.

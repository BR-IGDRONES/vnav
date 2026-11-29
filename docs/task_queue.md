# Task queue for the VPS lanes (Session 1, 28 Nov 2026)

Read on "continue". One lane, one owner. Each task names its evidence and its done-criterion. Tasks for Session 1 (integration)
are in `docs/status.md`. Rules: named units only in your lane; one SITL flight at a time; the lane lock (`sim/v2/split/lanelock.py`)
on every launcher; truth criteria (SR-42) on every flight; no tag moves; no edits to Session 1's runners without asking.

## SIMULATOR READY (Session 1, 29 Nov 2026)

Status: READY for nominal split flights in the Gazebo terrain simulator (stage s1, SITL JSON backend, camera from Gazebo). This is a simulator statement, not a flight result. Not sent to any flight controller.

Exact launch command (run from `/srv/victim/vnav2`, one run at a time, lane 5760 to 5791):

    /srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --tag <tag> --out /srv/victim/sitl_work/split-<tag> --seed 7 --sim gz

Units are named `vnav-<tag>-*`; the launcher stops them by name when the run ends. Evidence: `/srv/victim/sitl_work/split-sim1` (verification with the command above, tag `sim1`), and `split-gz3` / `split-gz4` (earlier runs with the same code).

Nominal flight, truth criteria (sim1): C1 max estimate error 1.85 m (limit 25 m); C2 route deviation 0.05 m (limit 25 m); C3 protection-level violations 0. Director: passed True, max AGL 36.0 m (cruise 40 m), landing commanded 56.6 s, disarm 106.9 s, zero EKF failsafe messages.

Real-time factor (full stack, measured from the recorder's simulated and wall-clock times): steady 0.66 (50 to 100 s of simulated time); whole run 0.40 including start-up. The world and SITL alone (no VNAV services) run at 0.89.

Frame convention: Gazebo z = 0 at the home point (ground), SITL home altitude is the real elevation (200.12 m), truth AGL measured to the ground under the vehicle. Details and the Session 3 builder rules: `docs/gazebo_feasibility.md` section 11.

Not yet done (the next tasks in this session): the landing-defect re-test and the A7 memory re-test in this simulator. 400 Hz IMU over the companion link is not available (the autopilot's scheduler cap, section 9); 300 Hz is.

## LANES READY (Session 1, 29 Nov 2026)

Each lane runs the Gazebo split flight on its own ports, SITL instance and lock. S1 is unchanged (the defaults). Run one flight at a time per lane; the lock refuses a second run on the same lane.

| Lane | Ports (SITL serial 0 / companion / ground, web, Gazebo JSON) | SITL instance | Lock | Units | Exact command (from `/srv/victim/vnav2`) |
|---|---|---|---|---|---|
| S1 integration | 5760 / 5762 / 5763, 5790, 5791 | -I0 | lane-integration.lock | vnav-<tag>-* | `/srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --tag <tag> --out /srv/victim/sitl_work/split-<tag> --seed 7 --sim gz` |
| S2 algo-a | 5800 / 5802 / 5803, 5830, 5831 | -I4 | lane-algo-a.lock | vnav-a-<name>-* | `/srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --lane s2 --tag a-<name> --out /srv/victim/sitl_work/split-a-<name> --seed 7 --sim gz` |
| S3 algo-b | 5840 / 5842 / 5843, 5870, 5871 | -I8 | lane-algo-b.lock | vnav-b-<name>-* | `/srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --lane s3 --tag b-<name> --out /srv/victim/sitl_work/split-b-<name> --seed 7 --sim gz` |

Stage (`--stage s1`, `s2`, `s3`) and `--cruise-agl`, `--memory-fix` and `--climb-timeout-scaled` work on every lane. The tag must start with `a-` on S2 and `b-` on S3; the launcher refuses otherwise.

Evidence (both passed, truth criteria, short S1-stage flight): S2 `/srv/victim/sitl_work/split-a-lane2` (max error 1.90 m, route deviation 0.06 m, protection-level violations 0, disarm 106.3 s); S3 `/srv/victim/sitl_work/split-b-lane3` (max error 1.87 m, route deviation 0.06 m, violations 0, disarm 106.5 s). SITL on S3 bound 5840, 5842, 5843 and JSON 5871 only; on S2 it bound 5800, 5802, 5803 and JSON 5831.

Known record: one S2 attempt at 08:02 started SITL with the S1 instance before the lane instance fix, and that SITL bound 5760 for about one minute. The lane guard checks ports before a run starts but not the ports SITL binds itself, so the guard does not catch this case; the instance now follows the lane base. Session 1 and Session 2 should check their own ports if this matters to them.

Limit: the Gazebo world texture is 10 m/px Sentinel-2. Above about 145 m the VPS is out of band, and at 160 m the protection level suppresses GPS input. Low-altitude Gazebo tests with VPS on need Session 3's high-resolution world.

HIRES LAUNCH READY (Session 1, 29 Nov 2026): a short flight on the high-resolution world passed the truth criteria twice on lane S2 (a-hires1: max error 1.88 m, route deviation 0.07 m, zero protection-level violations, disarm after landing; a-hires2: 1.90 m, 0.07 m, 0). Use it for flights without the VPS (VIO, fallback, landing). LIMITS: the VPS is NOT working on this world yet (the rendered camera frame is clipped, so every VPS fix is NO_MATCH); do not record VPS results on it until the render is fixed (docs/gazebo_feasibility.md section 16). Lane S3 uses the same command with --lane s3 (not yet flown on this world).

S2 lane, high-resolution world (1.475 km, 0.6 m texture, 0.72 m heightmap, ground at home z = 0; VPS band from the map: 175 to 560 m, but the VPS is off on this world, see limits):

    /srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --lane s2 --tag a-<name> --gz-world /srv/victim/sim_worlds/hires_home_1475m --map-dir /srv/victim/sitl_work/hires/keyfix/mappkg --out /srv/victim/sitl_work/split-a-<name> --seed 7 --sim gz

S3 lane, the same command with `--lane s3 --tag b-<name> --out /srv/victim/sitl_work/split-b-<name>`.

Verified frame at rest (S2 hires run): Gazebo vehicle z 0.194 m (iris rest height above ground z = 0), SITL relative altitude 0.0 m, truth AGL -0.007 m.

## Session 2: algo-a, lane 5800 to 5839 (units vnav-a-*)
| # | Task | Done when | Evidence |
|---|---|---|---|
| A-1 | A7 memory on the product path: find why the accepted memory fixes are 12.9 m off (median; mostly north). Suspects: the attitude convention in `rectify_to_nadir` against the FC attitude (roll, pitch, yaw as the bridge reports them), and the keyframe's own position | a memory-on split flight (`--memory-fix`) passes the truth criteria with zero protection-level violations | `docs/phase2_gate.md` (A7 wiring); `sitl_work/a7-memory-on-s7` |
| A-2 | A2 protection level in the algo-a branch: the alert-limit rule (50 m) is on v2 only; bring the protection-level bound (SR-43) into your branch and show it on a flight | a flight with zero protection-level violations and with an alert-limit stop | `docs/open_items.md` H2 |
| A-3 | A3 smoothing-lag protection (sigma and protection level cover the unapplied correction): make it pass a gate flight on the default path, or keep it off | a flight with it on passes; or the option stays off and the reason is recorded | `FusionParams.lag_protection`; `merge-a-final-nominal-s7` |
| A-4 | A9 focal calibration: log the estimate fields per decision (n, span, spread, reason) and test the spread limit offline before a second flight | the calibrator converges on the wrong-focal flight, or the limit is changed with its reason | algo_a_results A9 |
| A-5 | OpenVINS: the initialisation fix (init_max_features) on the bridge, and the image-VIO variants on real Jetson data later | a bridge run with features on the sim frames | algo_a_results OpenVINS item 3 |

## Session 3: algo-b, lane 5840 to 5879 (units vnav-b-*)
| # | Task | Done when | Evidence |
|---|---|---|---|
| B-1 | 3,300 m and 6 km on the merged v2 with the pixel-centre fix once it is on your branch (the half-pixel term is still in the bias budget; the probe found no convention bug, `docs/open_items.md` J) | the 6 km run reaches cruise, zero protection-level violations, fixes reach the estimate | `docs/algo_b_results.md` items 1 and 6 km |
| B-2 | The 3,300 m climb: Session 1's `--wp-spd-up` option on the reference harness reached 3,300 m (run `alt3300-s2-fu-c`, max AGL 3,300.2 m, first accepted fix at 2,900.5 m); compare with your climb override | your climb reaches cruise without the wrapper override, or you state the override as the reason | `docs/open_items.md` H7 |
| B-3 | Matcher backends (XFeat, ALIKED) remain optional; SIFT stays the default. Any change to the default needs the default-unchanged digest test and one nominal split flight | the decision table is filled from measurements on the VPS; the Jetson decides the backend | `docs/algo_b_results.md` matcher decision table |
| B-4 | The 3 km Sentinel-2 climb and VPS window (the window function is shared: `map_window_half_m` in `services/vps/matcher.py`) | a 3 km run with fixes reaching the estimate and zero protection-level violations | `docs/open_items.md` H5, H7 |
| B-5 | The A0 limit: a 30 m map shift at 3 km is inside the expected accuracy of a 10 m map; the GNSS comparison (SR-38) is the defence and is not wired | either a defence that catches it at 3 km, or the limit stays stated | `docs/open_items.md` A0 / H5 |

## Both lanes
- Do not move any tag. The milestone tags are `v2.0-sim-milestone-1` and `v2.0-sim-milestone-2` (Session 1 only).
- Report to Session 1 by a commit on your branch with the evidence path, not by a message.


## High-fidelity simulator (28 Nov 2026)
- Status: Gazebo Harmonic and the ArduPilot Gazebo plugin are installed and build; a rendering feasibility run is recorded
  (`docs/gazebo_feasibility.md`). The simulator is NOT usable for flights yet: the SITL lockstep and the sensor integration are not done.
- Session 2 and Session 3: do not use the Gazebo simulator yet. Tell Session 1 when the integrated simulator reports usable.

- 28 Nov 2026 (4-hour integration block): SIMULATOR NOT READY. Terrain world built and loads; SITL JSON ports are set inside the lane
  (5790/5791); the vehicle, the lockstep SITL run, the camera bridge and the nominal flight are not done. Do not start on the simulator
  until a line "SIMULATOR READY" with the exact launch command appears in this file.

- 28 Nov 2026, later: the simulator is still NOT READY. The vehicle and camera are in the terrain world and the lane guard passes;
  SITL does not yet receive the simulator's sensor packets (see docs/gazebo_feasibility.md section 6). Integration stopped at a
  permission denial; the owner decides how to proceed.

- 28 Nov 2026 (latest): SIMULATOR NOT READY. The vehicle, camera, lane guard and IR-lock port are in place; the SITL-to-plugin servo
  packets do not reach the plugin (docs/gazebo_feasibility.md section 7). Units vnav-s1x-gz and vnav-s1x-sitl are running for the
  diagnosis; stop them with systemctl --user stop when the diagnosis is done.

HIRES WORLD READY (Session 3, 29 Nov 2026): /srv/victim/sim_worlds/hires_home_1475m (world.sdf with the stock system plugins and model://iris_with_gimbal; heightmap.png 2049 samples at 0.72 m, centred on home; texture.png 0.3 m/px; map_package signed, synthetic=true, same texture). LABELS: HIGH-RES WORLD; the texture is Sentinel-2 plus SYNTHETIC detail below 10 m; the heightmap is GLO-30 interpolated. Validated: gz sdf -k (without the model include, see manifest) and a 90 s headless gz sim load (0 errors). Frame: ground under home z = 0 (bilinear 199.65 m); Session 1's GZ_HOME altitude 200.12 m is the nearest 10 m DSM pixel: 0.47 m difference, to be decided by Session 1.

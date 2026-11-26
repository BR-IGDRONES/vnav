# Specifications for the NOT IMPLEMENTED tests (written 26 Nov 2026; nothing here is built yet)

These are specifications only. Each item lists what it checks, how it runs, its pass criterion and the estimated run time. Build them later, after the health-board fixes and the camera bring-up. Run times assume one SITL instance with a report (about 6-7 min flight plus about 4.5 min report), and 2 instances in parallel where noted.

## N-1 Honest simulation (Part 3 of the plan)

- **Module(s):** C (VIO), D (VPS), E (filter), G (health).
- **Checks:** the chain still works when the simulation differs from the map and the sensors: map vs view differences (lighting, colour, blur, shadows, small geometric change); VIO scale and heading bias of 1-2 %; AGL error; boresight error of 1-2 deg; timestamp jitter. Every injected value is written to summary.json and report.md.
- **How it runs:** a new option set on closed_loop (one flag per error), with the nominal seed. Six cases: map/view difference, scale 2 %, heading 2 deg, AGL error 5 %, boresight 2 deg, timestamp jitter 5 ms. Each case runs with the fixed filter setting (no tuning).
- **Pass criterion:** every case keeps the reported coverage at 90-99 % (full length) with mean NEES 1.5-3, and no case has a wrong fix accepted by the filter; VPS acceptance and error are reported.
- **Estimated run time:** 6 cases x about 11 min; about 35 min with 2 instances in parallel.

## N-2 Look-alike periodic map through the full filter (Part 3)

- **Module(s):** D (VPS), E (filter), G (health).
- **Checks:** a synthetic map that repeats a pattern (look-alike terrain). The filter must not accept a wrong fix: startup, convergence, wrong-fix rejection, recovery.
- **How it runs:** a new synthetic world (periodic texture) passed to the same runner by an option; full-length route.
- **Pass criterion:** zero accepted wrong fixes (a fix more than 3 sigma from truth that the filter applies); after startup the filter error stays below 5 m in the route; the number of rejected fixes is reported.
- **Estimated run time:** about 12 min (one instance).

## N-3 Short-loss recovery (Part 4)

- **Module(s):** G (health), E (filter), F (GPS_INPUT).
- **Checks:** health forced to LOST for a time shorter than the EKF failsafe trigger (about 8 s, from the logs), then released. The filter re-anchors to VPS. The error falls back down and there is no jump beyond the output limit.
- **How it runs:** `--lost-from <t> --lost-for 6` on the nominal route, with the EKF failsafe still active (FS_EKF_ACTION stays 1).
- **Pass criterion:** no EKF failsafe during the loss; the EKF position jump per tick stays below 2.5 m (current maximum in the nominal run 2.9 m is a known value; the new limit must be set from that run); the filter error returns below 2 m within 30 s after the loss ends; VPS fixes resume.
- **Estimated run time:** about 12 min (one instance).

## N-4 Source switching with RC option 90 (Part 4, MoP 11.4)

- **Module(s):** F (MAVLink, EKF source sets), G (health).
- **Checks:** GPS1 is simulated as ground truth; the GPS_INPUT stream is the pipeline source. The EKF source set is switched in flight with RC option 90 (EKF_SOURCE_SET) to the other source and back. Any position jump is reported.
- **How it runs:** an RC channel override (RC_CHANNELS_OVERRIDE) from the runner at fixed times; the parameter names are read back from the running SITL first (RCx_OPTION 90).
- **Pass criterion:** the EKF selects the commanded source within 2 s both ways; the position jump at each switch is reported and below 2.5 m; FS_EKF_ACTION reads back as 1 at the end.
- **Estimated run time:** about 12 min (one instance). Needs the parameter names confirmed in the running SITL first.

## N-5 Gazebo closed loop on the physics world (Part 5)

- **Module(s):** all, through the flight; the vehicle physics come from Gazebo (iris_runway).
- **Checks:** the same chain and the 2.8 mm profile run on the Gazebo physics (sim_vehicle --model JSON, headless server, same GZ_PARTITION and GZ_IP). The route and altitude must fit the world; if they do not, the change is stated.
- **How it runs:** gz sim server (headless) plus sim_vehicle with JSON, then the runner with the same options as the nominal case. The GUI recording commands are prepared but not run.
- **Pass criterion:** route completed, landing and disarm, frame-to-send p99 reported, the same coverage rule as S-1 (full length 90-99 %, mean NEES 1.5-3), and the world changes listed.
- **Estimated run time:** setup 15 min (first run loads the world); the flight about 15 min at Gazebo real-time factor (to be measured). Not run in the sweep: needs its own time box.

# High-fidelity simulation: installation and feasibility record (28 Nov 2026)

Status: step 1 approved by the owner; step 2 partly run (rendering only); step 3 (integration with SITL lockstep, the frame ring, the IMU
and rangefinder path, the FC as SITL) NOT done. The simulator is not usable for the split flights yet.

## 1. What was installed (approved: Gazebo Harmonic and the ArduPilot Gazebo plugin)
| Package or source | Version | Licence | Why |
|---|---|---|---|
| OSRF apt repository (`packages.osrfoundation.org`, `ubuntu-stable noble`), key `pkgs-osrf-archive-keyring.gpg` | added | — | the Harmonic packages are not in the Ubuntu index |
| gz-harmonic (Gazebo Sim 8.15.0, with its libraries, including libgz-transport13 13.7.0) | 1.0.0-1~noble | Apache-2.0 | the simulator |
| ArduPilot Gazebo plugin (`github.com/ArduPilot/ardupilot_gazebo`), built in `/srv/victim/src/ardupilot_gazebo/build` | commit f116b03 (2026-10-29) | Apache-2.0 | the ArduPilot JSON interface and the iris and camera models |
| rapidjson-dev | 1.1.0+dfsg2-7.2 | MIT | the plugin's build dependency |
| libgstreamer1.0-dev, libgstreamer-plugins-base1.0-dev, gstreamer1.0-plugins-base; libgudev and libelf/libdw dev pulled by them | Ubuntu 24.04 versions | LGPL-2.1 (GStreamer) | the plugin's camera GStreamer library |
| libgz-transport13-dev, cppzmq-dev | 13.7.0-1~noble; Ubuntu version | Apache-2.0 / MIT | the plugin's transport and ZeroMQ headers |
| libsqlite3-0 | upgraded to 3.45.1-1ubuntu2.11 | public domain | a dependency upgrade of gz-harmonic (the only existing package changed) |
Disk: about 2.5 GB added (35 GB were free before). No NVIDIA package, no kernel, no boot change.

## 2. Rendering backend
No GPU on this machine (no nvidia-smi, no GPU in lspci). Gazebo runs with `--headless-rendering` on software OpenGL (Mesa). The camera
renderer is ogre2 (`render_engine` ogre2 in the world).

## 3. Feasibility result (rendering only, time-boxed; label: SIMULATION, not a flight result)
- World: a flat ground plane (2000 m) and one downward camera at 100 m, 1280 x 800, 20 Hz, horizontal FOV 1.2 rad (`/srv/victim/scratch-golden/gz/cam_world.sdf`).
- With the physics limited to real time (real_time_factor 1): real_time_factor 1.000 (the limit, not the cost).
- With the limit removed: **real-time factor about 14 to 20** (`stats3.txt`). The camera alone is not the bottleneck on this CPU.
- Not yet measured: a textured terrain from the imagery (the rendering cost grows with the texture and the geometry), a vehicle with
  physics, the IMU at 400 Hz, and SITL in lockstep. Each of these will lower the factor; the 14 to 20 is a ceiling for the camera only.

## 4. What remains for step 3 (integration) and why it is not done here
- SITL in lockstep with the JSON interface: the iris model with the ArduPilot plugin, the SITL started with `--model JSON`, and the
  plugin's UDP ports. Lane rule: the SITL TCP ports stay 5760 to 5799; the JSON UDP ports must be set inside the lane too (to be
  configured and checked, not assumed).
- The simulated camera into the capture frame ring with the sensor timestamp, the frame number and the exposure, exactly as the real
  camera driver writes it (`services/capture`, `services/common/frame_ring.py`).
- The IMU at 400 Hz and the rangefinder reaching the system the way the Cube Orange delivers them (through the FC's dataflash and
  MAVLink streams, not a direct path).
- Step 4 (re-test of the reference landing defect and A7 in the new simulator) depends on step 3.


## 5. Integration status (28 Nov 2026, the four-hour block)
- SITL JSON ports inside the lane: `--sim-port-in 5790 --sim-port-out 5791` on the SITL command line (ArduPilot SITL has these options;
  no source change). The plugin's SDF must match: `fdm_port_in` 5791, `fdm_port_out` 5790. Lane guard check: pending, not yet wired.
- Terrain world built with Session 3's builder: DEM (Copernicus GLO-30 DSM, resampled onto the Sentinel-2 grid with
  `tools/sim_worlds/dem_to_grid.py`) and the December 2025 Sentinel-2 texture; heightmap 513 samples, 5.12 km extent, elevation range
  34.3 m; manifest and SHA-256 written. It loads in headless Gazebo with zero errors (`world_inline.sdf`).
- Builder issue (for Session 3): the generated `world.sdf` includes `model://sun`, which Gazebo cannot resolve from the repository
  path; the workaround was an inline directional light. The builder should write the light itself.
- NOT DONE: the vehicle with the ArduPilot JSON plugin and its camera and rangefinder; SITL in lockstep with Gazebo; the camera bridge
  into the capture frame ring; the IMU path; one nominal split flight in the simulator; the real-time factor of the full system; the
  re-tests of the reference-harness landing defect and of A7. The simulator is NOT READY.


## 6. Integration progress and the stop (28 Nov 2026, four-hour block)
- Done: the lane guard passes on ports 5790 and 5791 (`sim.v2.split.lanes.assert_lane`). The vehicle (iris with the ArduPilot plugin,
  a copy in `/srv/victim/scratch-golden/gz/models`) with a downward camera at 1280 x 800 and 20 Hz is in the terrain world
  (`world_vehicle.sdf`), and the world loads headless with zero errors. SITL home is the crop centre (28.4676140, 77.5030149,
  200.12 m), vehicle start 16.66 m above the terrain base.
- Not working yet: SITL in JSON mode reports "No JSON sensor message received, resending servos". The simulator plugin does not
  deliver sensor packets to SITL on the lane ports 5790/5791 (the plugin's port settings are the open question: its `fdm_port_out` is
  deprecated and the connection is auto-detected). SITL's serial-0 port (5760) therefore has no heartbeat yet.
- Stopped on a permission denial: the sandbox refused a command that stops the earlier gz and SITL test processes (the first
  simulator is PID in `/srv/victim/sitl_work/gz-lock1/gz.pid`, SITL in `.../sitl.pid`; both are still running) and then restarts
  the test on the stock JSON ports. That restart is the next diagnostic. It needs the owner's permission to stop those processes,
  or the owner may stop them by name.
- Still to do after the handshake: the camera bridge into the capture frame ring (Gazebo topic to FrameRing, sensor timestamp, frame
  number, exposure), the IMU path through the autopilot, the nominal split flight with the error-model VIO and truth criteria, the
  full-system real-time factor, and the landing-defect and A7 re-tests. Simulator not ready.


## 7. Handshake checks (permitted checks, 28 Nov 2026, named units vnav-s1x-gz and vnav-s1x-sitl)
- (1) gz run flag: `gz sim -s -r` (run). The simulation time advances (about 76,000 iterations): the plugin steps.
- (2) SITL model and address: `--model JSON:127.0.0.1`; log: "JSON control interface set to 127.0.0.1:5791".
- (3) Ports: the plugin listens on 127.0.0.1:5791 (SITL's `--sim-port-out`); SITL sends its servo packets to 5791. The plugin's
  `fdm_port_out` is deprecated in this plugin build ("connection is auto detected"), so the return path is not set by us.
- (4) IR-lock port moved into the lane: `--irlock-port 5795`.
- Result: SITL still logs "No JSON sensor message received, resending servos", and the plugin logs no connection to the autopilot
  (no "Connected to ArduPilot controller"). Lockstep and asynchronous modes both fail the same way. The plugin receives no servo
  packets in the current run, although SITL sends them to 5791.
- Next step (not done): determine why the plugin does not receive SITL's servo packets, from the plugin's receive path with a packet
  capture on the loopback port 5791 (is SITL's packet reaching the socket, and what does the plugin's parser reject?).
- Units running at the stop: `vnav-s1x-gz` and `vnav-s1x-sitl` (stop with `systemctl --user stop`).
- Simulator NOT READY. The camera bridge, IMU path, nominal flight, real-time factor, landing and A7 re-tests are not done.

## 8. Handshake diagnosis and camera bridge (simulator, not a flight result)

Divide-and-conquer on the SITL JSON handshake, one change per step, each checked by a heartbeat and message count on tcp:5760 and by counting "No JSON sensor" lines in the SITL unit log:

| Step | Change from the previous working step | Result |
|---|---|---|
| 1 | Stock iris_runway world, stock models, stock ports 9002/9003 | Works: heartbeat, 24 messages, 0 "No JSON" |
| 2a | Ports 5791 (vehicle fdm_port_in) and --sim-port-out 5791, stock world | Works: 26 messages, 0 "No JSON" |
| 2b | Builder terrain world (vehicle at 200.3 m, home at the crop centre) | Fails: 123 "No JSON"; the plugin logs "Duplicate input frame" |
| 2c-2g | Flat ground instead of terrain; then iris_with_gimbal; then stock physics block | All fail, except 2g (stock world, runway replaced by flat plane) which works: 29 messages |
| 2h | Terrain world plus the stock plugin blocks | Works: 32 messages, 0 "No JSON" |
| 3 | Downward camera on the vehicle, iris_with_gimbal, terrain world | Works: 33 messages; down_cam image topic present |

Root cause: the builder's world file declared none of the simulator's system plugins (sensors, user commands, scene broadcaster, and the physics block). Without the sensors system no camera or IMU sensor is created. Adding the stock plugin blocks to the terrain world restores the handshake. The vehicle model iris_with_ardupilot does not load the downward camera in this setup; iris_with_gimbal does. Recorded as a Session 3 builder fix: the builder must emit the stock system plugins.

Camera bridge (sim/v2/split/gz_camera.py): subscribes to the camera image topic, converts the 1280x800 RGB image to a 640x400 grey frame, writes it into the camera ring with the sensor timestamp, and publishes CameraFrame with frame_no. Exposure is recorded as None: the simulator camera has no exposure model, so no value is invented.

Live probe of the downward camera with the terrain world and camera running: 1280x800, 3 bytes per pixel, monotonic sensor timestamps, 20 Hz in simulated time, about 10 Hz in wall-clock time. This implies a simulator real-time factor of about 0.5 with the camera on. The per-run statistics topic returned no data, so this is an estimate from the frame timestamps.

## 9. IMU over the companion link, real-time factor, camera on the flight bus (simulator, not a flight result)

IMU requests use MAV_CMD_SET_MESSAGE_INTERVAL (511) for HIGHRES_IMU (105) and RAW_IMU (27) on serial 0 of SITL, measured at the client:

| Requested | Result | Measured at the client |
|---|---|---|
| 400 Hz | Denied (MAV_RESULT 2) | none |
| 300 Hz | Accepted | 295 Hz (HIGHRES_IMU) |
| 200 Hz | Accepted | 161 to 178 Hz |
| 50 Hz | Accepted | 40 Hz |

Cause of the 400 Hz denial, read in the ArduPilot source (libraries/GCS_MAVLink/GCS_Common.cpp): a requested interval shorter than the scheduler cap is refused. The main loop is SCHED_LOOP_RATE = 400 Hz in this SITL, so 400 Hz (2.5 ms) is at the cap and is refused. Achievable on this link: up to about 300 Hz. 400 Hz would need a higher SCHED_LOOP_RATE on the autopilot; not tested here.

Real-time factor with the terrain world and downward camera running (from the simulated time advanced in HIGHRES_IMU time_usec over 30 s of wall clock): 0.887 (200 Hz request) and 0.885 (300 Hz request). This replaces the earlier estimate of about 0.5, which came from camera frame timing.

Decision input for the product: on this simulator the autopilot can deliver about 300 Hz of IMU over the companion link, so the link is not the bottleneck for an IMU rate in the 200 to 300 Hz band. Whether 400 Hz is needed, and whether the real Cube or a dedicated Jetson IMU delivers it, is not answered by simulation; the real-hardware measurement is a STOP item.

Camera on the flight bus: sim/v2/split/gz_camera.py run as a service on a temporary bus, with a bus subscriber and the frame ring read back: 163 CameraFrame messages in 15 s, each matched by a readable ring frame of 400x640 grey with the sensor timestamp and frame number.

Map package for the Gazebo area: built with the map builder (services/map/build_package.py) from the Sentinel-2 texture at its grid position, origin at local east and north about the Gazebo home, +/-2565 m, signed with the SITL map key. Georeferencing uncertainty declared as 10 m (a conservative stated value, not a measurement).

## 10. The "stall" at t = 117 s was the end of the flight; truth altitude defect; assets moved into the repository (simulator, not a flight result)

Diagnosis of the reported stall (run gz2, with a per-unit sampler of CPU, wait channel and thread states):
- The truth file stopped at t = 110.2 s, the disarm time (statustext "Disarming motors" at 109.55 s). The director had armed at 34.2 s, reached 36.2 m (0.9 x 40 m cruise), flew the route, landed and disarmed. The director returned at 22:56; the launcher then stopped every unit by name. Nothing was waiting: the units were not stalled, and the "stall" was the normal end of the flight as seen through the truth file.
- The director's record still reports passed = False with no error. The pass rule has not been examined yet.
- The final position was (e, n) = (89.6, -79.5) m from home, away from the route, so the landing location needs review against the route criteria.

Truth altitude defect (measured, not yet fixed):
- With the vehicle at rest after the flight, the Gazebo pose of the vehicle is z = 196.91 m (dynamic_pose, model iris). SITL reports relative altitude 0 (GLOBAL_POSITION_INT) at the same time.
- SIM_STATE altitude is about 397 m, which equals the home altitude 200.12 m plus the Gazebo z. The bridge computes truth AGL as SIM_STATE altitude minus home altitude, so it reads about 196 m on the ground.
- The terrain model is placed at z = 183.662 (absolute MSL) in the world file. The physics places the vehicle on the ground at z = 196.9 at the home point, so the home altitude 200.12 is not the ground level at the vehicle position.
- Consequence: truth AGL, and any altitude-based criterion that uses it, are wrong in this simulator. The fix is to take truth from the simulator itself (the vehicle's Gazebo pose and the terrain height under it), not from SIM_STATE minus home. Not done yet.

Assets moved into the repository (step 3): `sim/v2/gazebo/` holds the terrain world, heightmap and texture (Copernicus GLO-30 and Sentinel-2 with notices), the two iris models with the downward camera added, and the upstream gimbal models; `NOTICE.md` records sources and licences (ardupilot_gazebo, LGPL-3.0). The Gazebo plugin build (`/srv/victim/src/ardupilot_gazebo/build`) is still an external build dependency and is not in the repository. The launcher's `--sim gz` mode now reads the repository copies.

Dependencies still outside the repository: the Gazebo plugin build (ardupilot_gazebo), the Gazebo Harmonic install, the ArduCopter 4.7.3 SITL build, and the map package output under /srv/victim/sitl_work/gz-aoi (built by the map builder from the repository texture).

## 11. Frame convention, the terrain misregistration, and the director's missing home (simulator, not a flight result)

Frame convention (fixed at the source, for the world builder and Session 3):
- Gazebo world z = 0 at the home point is the ground (ArduPilot's Gazebo plugin expects the home at z = 0). The terrain model pose z = -(home elevation - heightmap base); with the heightmap base at 183.662 m MSL and home elevation 200.124 m MSL, the pose is z = -16.462.
- SITL keeps the real home altitude (200.12 m, the DSM value at the home point).
- The heightmap is the DSM crop at the same grid origin as the Sentinel-2 texture (manifest crop_origin_px). Built by `sim/v2/gazebo/tools/build_heightmap.py` from `worlds/dsm_crop_513.npy`.
- Vehicle spawn: z = 0.2 m. At rest the iris model origin is 0.193 m above its ground contact (measured), so truth AGL is measured to the ground contact with `VNAV_TRUTH_REST_OFFSET_M = 0.193` in Gazebo mode (0 in the synthetic mode).

Measured at rest after the fix: Gazebo z of the vehicle 0.193 m (ground contact at z = 0), SITL relative altitude 0.0 m, SIM_STATE altitude 200.31 m, truth AGL 0.00 m after the rest offset.

Defects found and fixed:
1. Terrain misregistration (builder error, the root of the altitude mismatch). The heightmap was built from a DSM crop shifted about 28 rows south and 30 columns west (about 280 m south, 300 m west) relative to the texture and the home point; the best fit (rms 0.59 m) found it, against 2.3 m for the aligned crop. Rebuilt from the aligned crop. Session 3 builder rule: check the heightmap against the DSM crop at the texture origin before use.
2. Terrain pose: the terrain was placed at its absolute elevation (z = 183.662), so the ground at home was 200 m above the Gazebo origin. Now z = -16.462.
3. Truth AGL: measured from SIM_STATE altitude minus home altitude, with the vehicle's 0.193 m rest offset not removed. Now subtracted in Gazebo mode.
4. Horizontal (the landing at (89.6, -79.5) m): the director's waypoints were computed from the synthetic home (-35.363261, 149.165230), because the launcher did not pass VNAV_HOME to the director subprocess. The vehicle flew south-east toward that point (bearing about 131 degrees, the direction of the synthetic home from the Gazebo home), while the truth used the run home. The route deviation (C2 79.6 m against 25 m) is this mismatch, not an axis error: the truth ENU and the route ENU both use the run home, and the estimate matched the truth within 3.15 m (C1), so the autopilot flew the wrong target. Fixed by passing VNAV_HOME to the director.

Director pass rule (same run, gz2): every condition passed except C2 (route deviation). Landing command at 64.45 s, disarm at 110.15 s after landing, 36.22 m reached (0.9 x 40 m), no EKF failsafe messages, truth C1 3.15 m OK, C3 0 PL violations OK. The `passed: false` with no error was C2 alone; the record now says so in `truth`.

## 12. Landing re-test at 160 m (simulator, not a flight result)

Reference route (stage s2), cruise 160 m, VPS and GPS on, Gazebo terrain, seed 7.

Three runs, each with one change:
1. Default climb wait (90 s, wall clock): the climb stopped at 112.3 m, short of 144 m (90% of 160 m). The director stopped the run as "takeoff did not reach cruise". Not a landing result.
2. Scaled climb wait (`--climb-timeout-scaled`: 90 s plus 0.5 s per metre above 100 m = 120 s): reached 144.2 m. LAND commanded at 287.9 s. The run ended in the director's wall-clock limit at 405 s of simulated time, at 2.3 m AGL and still descending at about 0.5 m/s. Not disarmed. The simulator ran at about half real time, so 600 s of wall clock was not enough for a 160 m descent.
3. Simulated-time budget (the director's landing budget now counts simulated time, with a wall-clock safety cap of four times the budget): LAND at 286.9 s, disarm at 410.7 s. PASS: truth C1 max error 7.65 m (limit 25 m), C2 route deviation 0.07 m (limit 25 m), C3 protection-level violations 0.

Behaviour seen in the run, and not a fault in it: from 120 s, the bridge suppresses GPS input (GPS_INPUT stops being sent) because the protection level exceeds the 50 m alert limit (SR-07). The EKF reports "stopped aiding" at 131.6 s and the vehicle lands on the inertial solution with no position fix. The truth error stayed below 8 m through the landing, and the vehicle disarmed on the ground.

Changes in this step: the scaled climb-wait option is on the launcher (`--climb-timeout-scaled`; the default is unchanged), and the director's landing budget counts simulated time.

## 13. A7 memory re-test (simulator, not a flight result): flight passes, memory contributes nothing yet

Stage s3 (full system), reference route, cruise 80 m, `--memory-fix`, Gazebo terrain, seed 7 (run `a7s3`): director passed; truth C1 max error 7.86 m, C2 route deviation 0.07 m, C3 protection-level violations 0; LAND at 258.9 s, disarm at 329.9 s. Stage s2 with the memory flag (run `a7`) also passed, but s2 has no flight-memory unit, so it does not test A7.

Memory path in run a7s3: 28 KeyframeAdded messages, 0 MemoryFix messages. The fix is published only when `try_fix` returns a result (services/flight_memory/runner.py). The gates in `try_fix` are the altitude below the VPS band (80 m: passed), a frame and an attitude (the attitude stream is on with the flag), and a match with at least MIN_INLIERS (40) features among the K_NEAREST keyframes. Which gate stops the match is not isolated yet: the service keeps no per-reason counts in its journal. Open: log the counts (tries, candidates, inlier counts) per decision and replay the keyframes offline; the A7 north-error question from the handoff cannot be answered until a fix is proposed.

## 14. Why the VPS and the memory path produced nothing in the Gazebo runs (simulator, not a flight result)

Three findings, in the order they were found:

1. VPS map key (defect, fixed). The map key file (`/srv/victim/keys/map_sitl.key`) holds 64 hex characters, which the VPS decodes to the 32-byte key (services/fc_bridge/core.py `load_signing_key`). The builder signed with the 64 raw ASCII bytes. The VPS then refused the package with CHECKSUM at start (every Gazebo run from the first s2/s3 runs; the VPS was dead, and the earlier runs' VPS fixes were never produced). Fixed: `sim/v2/gazebo/tools/build_map_package.py` signs with the VPS's loader; the package verifies through `TileSource` with the flight route and margin; the Gazebo mode uses `gazebo/keyfix/mappkg`. The VPS now starts with no CHECKSUM errors.

2. VPS OFF with reason ENVELOPE below about 146 m AGL is by design (VPS_BAND_MIN_M = 145.8 m). At the 80 m A7 altitude the VPS is out of its band, and the memory path is the only fix source there.

3. The memory path proposes no fix at 80 m, and this is the image, not the algorithm. In a diagnostic run (tries 169, best inliers 0, no-match 169): the matcher returns no match on every try. The matcher itself works: on two identical textured frames at 80 m it returns 1501 inliers and zero displacement, and a 30-pixel shift measures 2.57 m (30 px x 0.086 m/px). The Gazebo camera at 80 m covers 640 px x 0.086 m/px = 55 m by 34 m, which is about 6 by 3 pixels of the 10 m/px Sentinel-2 texture. There is no image detail at camera scale to match. This is the limit that Session 3's high-resolution world has to remove. A7 and the VPS-on landing test below about 146 m cannot be decided in this world.

Diagnostics kept in the code: the memory runner prints the gate state every 10 s of estimates (MEMDBG), and the wiring counts the best and summed inliers and the no-match count.

State of the re-tests: the landing re-test at 160 m passed (section 12) with GPS suppressed by the protection level; its VPS was dead, so it is not a VPS-on landing test. A7 at 80 m is blocked by the world resolution, as above.

## 15. High-resolution world: frame, package check, and the launch option (simulator, not a flight result)

Session 3's world (`/srv/victim/sim_worlds/hires_home_1475m`, branch algo-b, commit a5ee5ae): 2049 samples at 0.72 m, texture 0.3 m (Sentinel-2 with SYNTHETIC detail below 10 m, labelled in the manifest), home at the centre sample (1024, 1024).

Frame: the rendered elevation at the home sample is 198.204 m (zmin 191.2046 m + 20404 / 65535 x 22.4823 m), not the 199.65 m that the manifest records from the DSM. The launcher takes the rendered value (`sim/v2/gazebo/tools/render_terrain.py`), sets SITL's home altitude to 198.204 m, and sets the terrain pose to -(198.204 - 191.2046) = -6.9994 m, so the ground at home is z = 0 in Gazebo. The S1 world's rendered home ground is 200.124 m, the same value as before, so the S1 frame is unchanged.

Map package: Session 3's package does not verify. It fails the checksum with the VPS's key loader and with the raw key bytes, and its bounds are in UTM (east about 745000 m), not in the flight frame. It is not used. The package was rebuilt from the same texture in the flight frame (east and north about home, +/- 368.85 m, 0.3 m pixels, declared georeferencing 3.0 m as in Session 3, synthetic label kept). It verifies through the VPS's own `TileSource` with `services.fc_bridge.core.load_signing_key`: `/srv/victim/sitl_work/hires/keyfix/mappkg`.

Truth terrain for AGL: the launcher writes the rendered elevations to the run directory (`truth_terrain.npy`, spacing 1474.56 / 2048 = 0.72 m) and the simulator bridge samples that grid with `VNAV_TRUTH_SPACING_M`. The S1 terrain (10 m) is unchanged: -2.96 m at (60, 0).

Launcher option: `--gz-world <dir>` (needs `--sim gz` and an explicit `--map-dir`). Without it, the repository world is used, as before.

Not yet run: the at-rest check on the high-resolution world (Gazebo z, SITL relative altitude, truth AGL) and the short flight. The launch of that flight was denied by the automatic action review in this session, so no high-resolution flight has been run.

## 16. VPS on the high-resolution world: what was found and what is not fixed (simulator, not a flight result)

Corrected findings (this replaces an earlier, wrong conclusion in this section):

1. Texture scale: the texture is 2459 px across the 1474.56 m terrain, which is 0.6 m per pixel, not the 0.3 m stated in the world's manifest. The world's original tile size (1474.56 m) is therefore right. An earlier change that set the tile to 737.7 m was wrong and is removed. The map package in `/srv/victim/sitl_work/hires/keyfix/mappkg` was built at 0.3 m per pixel and should be rebuilt at 0.6 m per pixel (its band then becomes 175 to 560 m, so the VPS would be out of band at 160 m).

2. STALE crash (defect, fixed): a stale frame made the VPS emit the ring status "STALE" as a health reason; the health module does not define it, so the VPS process exited mid-flight. Ring statuses now map to defined codes (STALE to STALE_INPUT, other failed reads to NO_INPUT) in the VPS, capture and VIO services (`services/common/frame_ring.py: reason_for`), with a test.

3. Camera render (open, the cause of NO_MATCH): the raw Gazebo frame (1280 x 800, captured from the live simulator at 40 m) shows the ground in only the upper-left part, about 48 % of the width and 43 % of the height; the rest is the renderer's grey background. The camera's mount is correct: the camera link is at a 90 degree pitch (optical axis down), and the vehicle is level within about 4 degrees at rest. The bridge conversion is not the cause (it reads the frame as the simulator sends it). So the rendered image itself is clipped. The VPS matcher then sees a partial frame and finds 19 features (against 88 in the map crop). This is a simulator camera-render problem to be solved in the Gazebo camera/render setup before any VPS-on result in the simulator.

4. Climb wait: now counted in simulated time with a wall-clock cap (earlier cut the climb at 137.8 m against 144 m).

Not yet done: the cause of the clipped render (Gazebo ogre2 render target or camera setup in headless mode), the rebuild of the map at 0.6 m per pixel, and a VPS-on result on the high-resolution world. Until these are done, no VPS-on test in the simulator can pass.

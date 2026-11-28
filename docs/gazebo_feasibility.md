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

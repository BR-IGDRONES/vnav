# Gazebo simulator assets (VNAV v2, simulator only)

Used by `sim/v2/split/launch.py --sim gz`. Not flight data. Labelled as simulation everywhere it is used.

- `worlds/vnav_terrain.sdf`: the terrain world. Plugins: physics, user commands, sensors, scene broadcaster, IMU, navsat, ogre2 render engine (copied from the ardupilot_gazebo world's system plugins, which the builder world lacked). Vehicle `model://iris_with_gimbal`.
- `worlds/heightmap.png`, `worlds/texture.png`, `worlds/manifest.json`: terrain from Copernicus GLO-30 DSM (elevation) and Sentinel-2 L2A imagery (texture), area 28.4676N 77.5030E. Licence notice: "Copernicus Sentinel data 2025, 2026" and "Contains modified Copernicus Sentinel data". The full notice list is in `worlds/manifest.json`.
- `models/iris_with_standoffs`: iris quadrotor mesh and collision from ardupilot_gazebo (LGPL-3.0, see `LICENSE-ardupilot_gazebo.md`), with a downward camera (`cam_link`, 20 Hz, 1280x800) added for VNAV.
- `models/iris_with_gimbal`: the same iris with the gimbal, port changed to 5791 for the SITL JSON backend.
- `models/gimbal_small_2d`, `models/gimbal_small_3d`: copies of the ardupilot_gazebo gimbal models (LGPL-3.0).

Maintainers: confirm the iris mesh's original licence (the mesh is upstream from the ardupilot_gazebo project) before any external distribution.

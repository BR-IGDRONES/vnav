# Gazebo dry-run for SITL (23 Nov 2026). NOTHING INSTALLED. Awaiting "approved".

## 1. Version and OS support
- ardupilot_gazebo README (main branch, fetched 23 Nov 2026): supports Gazebo Garden, Harmonic (LTS, "recommended"), Ionic and Jetty (LTS). Its prerequisites section says Garden and Harmonic are supported on Ubuntu 22.04 (Jammy). It does not state Ubuntu 24.04 support for any version.
- CMakeLists.txt: `GZ_VERSION=jetty` branch uses gz-cmake, gz-common, gz-rendering and gz-sim (unversioned). It also needs RapidJSON, OpenCV and GStreamer (1.0, app and plugins-base) as REQUIRED.
- OSRF packages (packages.osrfoundation.org, noble, arm64): Jetty, Ionic and Harmonic packages exist in the index. Jetty (LTS) is the one that targets Ubuntu 24.04 in practice.
- **Decision for you:** Jetty (matches noble) versus Harmonic (README-recommended, documented for 22.04). Recommendation: Jetty, tested on 24.04 by us.

## 2. Source line and key (NOT added)
- Key: download `https://packages.osrfoundation.org/gazebo.gpg` to `/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg` (name as used in the Gazebo install guide; verify before the real install).
  Fingerprint checked in a /tmp keyring: `D248 6D2D D83D B692 72AF E988 6717 0598 AF24 9743`.
- Source line for `/etc/apt/sources.list.d/gazebo-stable.list`:
  `deb [arch=arm64 signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable noble main`

## 3. Method of the dry-run (no system change)
- Temporary apt config under /tmp only: lists, cache, sources and keyring in /tmp; `-o Dir::State::Lists`, `Dir::Cache`, `Dir::Etc::sourceparts`, `Dir::Etc::trustedparts`.
- `apt-get update` into the /tmp lists: OSRF InRelease signature verified with the fingerprint above.
- The system's ESM lists were copied read-only from `/var/lib/apt/lists` (ESM credentials are root-only, so no refresh was possible). This is why installed `+esm` versions resolve.
- Nothing under /etc/apt, /var/lib/apt or /usr was touched. `apt-get -s` never installs.

## 4. Packages (simulated)
Plan: `gz-jetty-sim-cli libgz-sim10-dev libgz-rendering10-dev rapidjson-dev libopencv-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev`
Result: 357 newly installed, 0 upgraded, 0 removed, 33 not upgraded (unchanged).
Server-only (no -dev, no plugin build): 92 packages, about 49 MB download, about 206 MB installed.

MoP dry-run checks (docs/installation_mop_v2.md, section 5 "Configuration Control", subsection "Installing packages (dry-run check)"):
- Check 1 `apt-get -s install --no-install-recommends PACKAGES | grep -E '^(Inst|Remv)'`: 357 lines (first: `Inst catch2 (3.4.0-1build1 Ubuntu:24.04/noble [arm64])`, `Inst libpgm-dev ...`).
- Check 2 `... | grep -E '^Remv|^Inst [^ ]+ \[|^Inst (nvidia-l4t|arducam|linux-)'`: **prints nothing**.

Sizes (per-package index Size and Installed-Size, one version each):
- Download: 135.8 MB.
- Installed: about 806 MB.
- Free disk on / now: 19 GB. After install: about 18 GB (ardupilot_gazebo build adds an unknown amount, expected small).
- Note: an earlier 1,158 MB figure double-counted packages with two listed versions; corrected here.

Heavy part: the -dev packages pull in Qt6, GDAL/ruby-level libraries and the GUI stack (122 OSRF packages in total). Headless server use does not need them; the plugin build does.

## 5. ardupilot_gazebo build (user space, after approval only)
```
cd ~
git clone https://github.com/ArduPilot/ardupilot_gazebo
cd ~/ardupilot_gazebo && mkdir -p build && cd build
export GZ_VERSION=jetty
cmake .. -DCMAKE_BUILD_TYPE=RelWithDebInfo
make -j4
```
Environment (set in every terminal used for Gazebo or SITL):
```
export GZ_VERSION=jetty
export GZ_SIM_SYSTEM_PLUGIN_PATH=$HOME/ardupilot_gazebo/build:$GZ_SIM_SYSTEM_PLUGIN_PATH
export GZ_SIM_RESOURCE_PATH=$HOME/ardupilot_gazebo/models:$HOME/ardupilot_gazebo/worlds:$GZ_SIM_RESOURCE_PATH
export GZ_PARTITION=vnav_sitl
export GZ_IP=127.0.0.1
```

## 6. Headless run plan (server only, no GUI, no Gazebo cameras)
- Server: `gz sim -s -r iris_runway.sdf` (`-s` server only, `-r` start running). No `--render-engine` and no display; the sensors we need are simulated by our renderer, not Gazebo cameras.
- SITL: `Tools/autotest/sim_vehicle.py -v ArduCopter -f gazebo-iris --model JSON` with MAVProxy switched off (flag name to be checked with `sim_vehicle.py --help` before use; not verified). Or SITL started directly as now, with the JSON model. No --console, no --map.
- Same `GZ_PARTITION` and `GZ_IP=127.0.0.1` in every terminal, so Gazebo transport finds the server.
- GUI only on the desktop (`gz sim -g`), never from this shell.
- Note: `gz sim -s` with rendering-based sensors would need headless rendering (EGL). Not required for this plan. Not tested here.

## 7. CPU and RAM estimate (ESTIMATE, not measured)
- Gazebo server (dartsim, iris model, no cameras): about 0.5–1 core, 300–600 MB RAM.
- ArduCopter SITL (built-in physics): about 1 core, about 200 MB.
- Our pipeline (renderer, VIO, SIFT VPS, particle filter, GPS_INPUT sender): about 2 cores, about 1 GB at the 3000×3000 synthetic world.
- Total: roughly 3.5–4 of 6 cores, 1.7–2.0 GB RAM from our processes, plus the OS and desktop share of the 8 GB. Fits, but not measured. Measure with `tegrastats` before any long run.

## 8. Not done (by design)
- Nothing added, installed or built. The plugin build in ~/ waits for "approved".

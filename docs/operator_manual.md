# VNAV v2: operator manual

Scope: the software in this repository as of 28 Nov 2026. It is **not yet flown on the Jetson**. Everything here is verified in
SITL and on the VPS (see `docs/phase2_gate.md`) unless a section says otherwise. Read `docs/jetson_handoff.md` before any
hardware use.

## 1. What the system does, in one paragraph
VNAV estimates the vehicle's horizontal position without GPS. A camera feeds a visual-odometry estimate (VIO), a matcher
compares the image with a signed map package (VPS) when the vehicle is in the camera's altitude band, and a particle filter
fuses both. The flight controller receives the estimate as GPS_INPUT. The system never commands the flight controller
movement; the flight controller flies its own EKF. If the estimate is not trustworthy, the system stops sending GPS_INPUT, and
the flight controller's own failsafes take over (LAND after about 8 s of no input, in SITL).

## 2. Rules that do not change
- Never disable an arming check or a failsafe on the flight controller to get a flight to start.
- Never send anything to a real flight controller from a SITL or bench configuration.
- Never fly with a pre-flight BIT that is not GO. A no-go is a stop, not a warning.
- Never use a map package that the verifier rejects. A map offset is a no-go (`MAP_OFFSET`).
- One companion computer per flight link; the flight controller must see exactly one client.

## 3. Before the flight: the pre-flight BIT
The supervisor runs the built-in test every second. The operator reads the GO or NO-GO on the ground station (`services/gcs_status`)
and the web view (`services/web_view`, when enabled with `VNAV_WEB_ENABLE`, token-protected).

Each check is named. A NO-GO names its reason. A check that cannot be measured reads `NO_INPUT`, which is also a NO-GO.

| Reason | Meaning | Operator action |
|---|---|---|
| STALE_INPUT | an input is older than its limit (camera, IMU, FC) | check the sensor and its cable; restart the service |
| CAMERA_FROZEN | the camera repeats its frames while the vehicle moves (or repeats bit-for-bit) | check the lens cover and the camera cable; restart the capture service |
| RATE_LOW | a sensor delivers fewer frames than the minimum fraction of its nominal rate | check the camera mode and load |
| SEQ_GAP | frames or messages are lost | check the cable and the load |
| NO_INPUT | a measurement was not provided | the check did not run; find out why |
| BLUR / SATURATED | the image is too dark, too bright or too blurred to match | wait for light, clean the lens |
| COVERAGE | the map does not cover the planned route with margin | use another map package or another route |
| CHECKSUM | the map package signature or checksum failed | do not fly; re-install the signed package |
| PARAM_WRONG | a flight controller parameter does not match the configuration (read back) | set the parameter, reboot the FC if it is a boot-time parameter |
| GPS_DRIVER_WRONG | the FC's GPS driver is not the MAVLink driver | set GPS1_TYPE as the configuration says |
| KEY_MISMATCH | the companion's signing key does not match the FC's | check the key file; do not change it in flight |
| CHANNEL_ZERO | the flight link is on channel 0 (USB) | move the link to TELEM2 |
| UNEXPECTED_CLIENT | a second client is connected to the flight link | disconnect the other client |
| LINK_LOST | no MAVLink heartbeat | check the FC link |
| SERVICE_DOWN | a service is unhealthy | restart it; systemd restarts a failed service (`Restart=on-failure` in the unit files, not yet installed by the installer) |
| MAP_OFFSET | the first in-band fix disagrees with the take-off point by more than 10 m (SR-37) | the map is shifted or wrong for this site; do not fly |
| DISK_LOW / TEMP_HIGH / OVERLOAD | a platform limit | free disk space, cool the unit, reduce the load |

The declared platform values (temperature sensor, power mode, DEM, map margin) are labelled DECLARED in the report when the
platform cannot measure them. A DECLARED value is not a measurement.

## 4. During the flight
- The estimate, its protection level and the ladder level (L0 good to L5 lost) are on the ground station.
- L0 is full quality. L1 and L2 are a degraded estimate with growing uncertainty. L3 and above mean the output is coasting or
  stopped; the flight controller's failsafes apply.
- A protection level above 50 m stops GPS_INPUT (SR-07). This is the design's integrity rule. It is not a warning to ignore.
- Do not reconfigure the companion or restart services by hand in flight. A failed non-critical service is restarted by systemd;
  the estimate continues from the other inputs, and the BIT and the ladder show what was lost.

## 5. After the flight
- The recording is in the flight log directory (`VNAV_LOG_DIR`). It is complete when the directory has a `COMPLETE` marker;
  `INCOMPLETE` means the recorder stopped early. Keep the recording with the flight notes.
- Note the BIT reasons that appeared during the flight, and any `CAMERA_FROZEN` or `SEQ_GAP` count.
- Report anything that is not GO, or any failsafe, to the maintainers with the recording.

## 6. Known limits (say these to the customer)
- Not yet flown on the Jetson. The Jetson tests are in `docs/jetson_handoff.md`.
- The camera profiles are calculated; calibration is not done.
- A camera freeze while the vehicle is still is flagged only once the vehicle moves (SR-41, the still case is a stated limit).
- The continuous GNSS cross-check (SR-38) is not wired.
- The VPS fixes are only as good as the map: a wrong or shifted map is a no-go, but a map that is wrong in a way the checks do not see
  is a risk (F25, SR-43, open for the algorithm branches).

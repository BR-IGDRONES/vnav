# Proposed Knowledge Base entries (27 Nov 2026). NOT applied: waiting for "approved".

## P1. Linger for the operator's user (system setting, approved 27 Nov 2026)
- Command run: `sudo loginctl enable-linger jetson` (approved by the operator). Verified: `loginctl show-user jetson` reports `Linger=yes`; `/var/lib/systemd/linger/jetson` exists.
- Effect: the systemd user manager keeps running after logout, so transient user units (soaks, flights, batch runs) survive a session end. No other system setting changed.
- Where it belongs in the KB: §4 (System configuration), as a row under the configuration lock.

## P2. OV9281 exposure and gain read-back (software, 27 Nov 2026)
- Read at capture start: exposure control 681, analogue gain 100 (driver defaults). Control ids: exposure 0x00980911, analogue_gain 0x009e0903.
- Units NOT verified. Do not use the setting for flight until the mains-flicker measurement is done (docs/exposure_units.md).
- Where: §11 (OV9281).

## P3. OpenVINS (software, 27 Nov 2026; not part of the pipeline)
- Built from upstream master commit 6948812 with the system Ceres 2.2 (ROS off, ArUco off). Built-in simulator runs.
- Where: a new section for third-party software, after §3 (Software stack).

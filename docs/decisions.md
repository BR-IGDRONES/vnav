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

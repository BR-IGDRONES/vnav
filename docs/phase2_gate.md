# Phase 2 gate (27 Nov 2026): NOT PASSED

Labels on every number: SITL 4.7.3 binary on the VPS, SYNTHETIC world, HONEST SIMULATION (camera view differs from the map;
boresight 1.5 deg in the render, treated as calibrated with a 0.2 deg residual, D-015), interim VIO (flow, no IMU).
Nothing was sent to a flight controller. Nothing here is a flight result.

## Gate criteria and status

| Criterion (v2 brief, Phase 2 gate) | Status | Evidence |
|---|---|---|
| Nominal route and landing reproduce demo-v4 | NOT PASSED | Run 24: route completed (999/1000 points), VPS 199/199 accepted, max AGL 163.8 m, but 1 EKF failsafe during descent (nominal pass requires 0). `docs/evidence/phase2_nominal_run24_result.json` |
| Stream-stop failsafe LAND (demo-v4) | PASSED on the earlier harness | Stream stopped at 161.9 s; first LAND-mode tick 8.1 s later (demo-v4: 8.2 s). Disarm 136 s after the stop (demo-v4: 135 s). `docs/evidence/phase2_failsafe_result.json`. Run with the harness before the double-step and disarm-time fixes |
| Same seed gives the same result twice (bit-for-bit) | PASSED for the replay path | `sim/v2/replay.py`: two replays of the recorded inputs are identical. Live and replay agree on position, sigma and ladder for the checked recording (positions 0.0 m difference, sigma 0.0, ladder 0 mismatches). Live-run determinism is not claimed (D-002) |
| Installer dry-run, install, rollback, uninstall | PASSED (tests) | 7 installer tests (`tests/test_v2_installer.py`). Re-run on the final tree is still to do |
| Pre-flight BIT passes in SITL and fails correctly on injected faults | NOT DONE | The checklist and no-go logic are unit-tested (`services/supervisor/core.py`). No SITL run yet |
| CI green | PARTLY | Last CI run on the earlier commit was green (lint, types, unit, contract, installer, traceability, secret scan). Runs after later commits not checked |
| Coverage at least 85 % in vnav_core and fusion | NOT MEASURED | Needs coverage tooling run |

## Known open items that block the nominal gate
1. EKF failsafe during the coast-only descent below the VPS band (146 m). VIO drift grows during the descent until the EKF rejects GPS.
2. Online boresight estimation (A1) is not built. A calibrated residual of 0.2 deg (target) is assumed, not measured.
3. Service runners (`services/<name>/__main__.py`) referenced by the systemd units are not written.

## What this gate does not cover
Phases 3 (honest benchmark), 4 (algorithms A1 to A10) and 5 (handoff) have not started. The Jetson has not been used.

## Update (27 Nov 2026): Track 1 closed; first nominal pass on the strict criteria

Run 35 (commit f8143fb, error-model VIO with demo-v4 parameters, boresight calibrated with 0.2 deg residual, seed 7,
SITL 4.7.3, VPS machine): PASSED the strict nominal criteria.
- zero EKF failsafe messages; 201 of 201 VPS fixes accepted; route complete (999/999 points)
- takeoff reached 144 m; max AGL 160.2 m; LAND commanded at 304.0 s; disarm at 428.0 s (after landing)
- evidence: `docs/evidence/phase2_nominal_run35_result.json`

How run 33's no-disarm was resolved (D-022 to D-024): land detector flags read from the dataflash log; the fix at
D-023 (GPS_INPUT ignores altitude and vertical velocity; barometer height) was tested in run 34 and made the EKF worse
(five failsafe messages); the cause of the EKF yaw resets was the 2 s velocity slope lagging at route corners (D-024), and
the velocity from the VIO step (0.5 s window) cleared them in run 35.

Still open for the gate: repeatability (two more nominal runs, seeds 7 and 8, and the failsafe run, are running in a
sequence unit `vnav-gate-sequence`), the image-VIO mode (Stage D, A5), services as separate processes (Stage B), the
fault injections, pre-flight BIT, coverage, and the installer re-run.

# VNAV v2: maintainer guide

Audience: the people who change this code. Read `docs/finish_plan.md` (rules), `docs/status.md` (RESUME HERE), and
`docs/phase2_gate.md` (what has been measured, and how) first.

## 1. Repository layout
| Path | What it is |
|---|---|
| `libs/vnav_core/` | the shared library: geodesy and frames (`frames.py`), schemas, versioning (`__version__`) |
| `services/<name>/` | one package per service; `__main__.py` is the entry point; `core.py` is pure logic; `runner.py` is the bus body |
| `services/common/` | the service base (`service.py`), the bus (`bus.py`), the shared-memory frame ring (`frame_ring.py`), identities (`identity.py`), health reasons (`health.py`) |
| `services/supervisor/` | the pre-flight BIT (`bit.py`), its check names (`core.py`), the supervisor body (`runner.py`) |
| `services/vps/`, `services/map/` | the visual position fix (matcher, window sizing, georeference check) and the signed map package |
| `services/fusion/` | particle filter and the ladder (L0 to L5) |
| `services/fc_bridge/` | the MAVLink link to the flight controller: GPS_INPUT, signing, parameter read-back |
| `services/capture/`, `services/imu/`, `services/vio/` | camera and IMU input; VIO; the CAMERA_FROZEN rule is in `capture/core.py` |
| `sim/v2/` | the simulator and the reference harness: `live.py` (reference), `world.py` (synthetic world and sensor noise), `world_raster.py` (real imagery), `truth_criteria.py` (SR-42), `pipeline.py` (the pipeline shared with the harness), `vio_model.py` |
| `sim/v2/split/` | the split-process flight: `launch.py` (stages s1, s2, s3; units named `vnav-<tag>-<suffix>`), `director.py` (the route and the failsafe), `sim_bridge.py`, `sim_camera.py`, `sim_imu.py`, `sim_vio.py`, `gate_metrics.py`, `fault.py`, `provision.py`, `lanes.py` |
| `deploy/` | the installer (`install.sh`), lock files, configuration examples, systemd units, the SITL parameter file |
| `tests/test_v2_*.py` | the unit and integration tests (run with `-I`, see section 3) |
| `docs/` | requirements, system design, FMEA (`hazard_analysis.md`), decisions, gate record, operator and install guides |
| `scripts/traceability.py` | checks that every requirement has a design section and a test, and every failure row (F1 to F25) has an FMEA row and a requirement |

## 2. Rules when changing code
- Scripted edits must assert their exact match count. A replacement that matches nothing is a silent no-op (this happened once;
  see `docs/finish_plan.md`).
- Do not relax a gate criterion to make a run pass. If a criterion is wrong, say so in the gate record and change it with its
  reason; never change a pass into a fail-free result by moving a limit.
- Labels are part of the result: SITL, SIMULATION, HONEST SIMULATION, DECLARED, HARDWARE. Do not drop them.
- Every failure row must have a test ID, an FMEA row, and a requirement. Run `scripts/traceability.py --check`.
- No secrets in git. Keys live outside the repository (`VNAV_KEY_FILE`, `VNAV_MAP_KEY_FILE`).
- Commit without a co-author trailer, and push after each step.

## 3. Tests
Run the v2 suite with the isolated interpreter (`-I` ignores the environment's `PYTHONPATH`, so the test imports the tree it
is in):
```
nice -n 10 python -I -m unittest discover -s tests -p "test_v2_*.py" -t .
python3 scripts/traceability.py --check
```
At 28 Nov 2026 the suite has 296 tests and passes. The `KeyError` lines printed at the end of some tests come from the
resource tracker's cleanup of shared-memory rings and do not affect the result.

Coverage: `coverage` (branch) on `vnav_core` and `fusion`; the last measured values are in `docs/phase2_gate.md`.

## 4. The reference harness and the split flight
- `sim/v2/live.py --mode nominal|failsafe --seed N` is the reference run (one process). Its result file records the world, the
  camera profile, the focal length, the map pixel size, the VPS band, and the truth criteria (SR-42).
- `sim/v2/split/launch.py --stage s3 --tag <tag> --out <dir> --seed N --cruise-agl H --route s2` is the split flight (every service
  in its own process, real buses, SITL). Faults: `--fault freeze|camera|imu|map_route|param|no_fc|service|signing|client|gps`.
  One SITL flight at a time. Units are named `vnav-<tag>-*` and stopped by name.
- Ports 5760 to 5799 only. `sim/v2/split/lanes.py` enforces this (`VNAV_LANE_GUARD`).
- Heavy offline jobs run at `nice -n 10`.

## 5. Criteria (where the numbers live)
- Flight events: `live.py` and `director.py` (landed, disarmed after touchdown, route complete, EKF failsafe count, LAND latency).
- Truth criteria (simulation only, SR-42): `sim/v2/truth_criteria.py`: max error 25 m, route deviation 25 m, zero protection-level
  violations.
- BIT checks: `services/supervisor/core.py` (`PREFLIGHT_CHECKS`) and `services/supervisor/bit.py`.
- Thresholds that are targets are labelled TARGET in the code (`services/capture/core.py`, `services/vps/georef.py`,
  `services/fc_bridge/core.py`); they are to be calibrated on the Jetson.

## 6. Simulation model (labelled, do not treat as measurement)
- Sensor noise: `sim/v2/world.py` `add_sensor_noise`: read sigma 1.5 grey levels; shot noise 0.3 per sqrt(grey). Used in
  `live.py` and `sim_camera.py`. Changing it moves every reference baseline: re-run `rebase-nominal-s7` and record it.
- VIO error model: `sim/v2/vio_model.py` (VIO ERROR MODEL in the records). The split flight also has a simulated VIO (`sim_vio.py`)
  that publishes `model: VIO ERROR MODEL`; the real VIO publishes without that field. Filter on it when reading a recording.
- Declared platform values (temperature, power mode, DEM, map margin in SITL): see `services/supervisor/runner.py`
  (`VPS_SITL_PROFILE`). They are labelled DECLARED in the BIT.

## 7. Records and evidence
- Each run writes its result file, per-tick records (`inputs_outputs.jsonl` in the reference harness; `truth.jsonl` and the
  recorder's `flights/*/part*.jsonl` in the split flight) and the launch record (`launch.json`, `units.json`).
- A pass is only evidence if its records exist and its truth criteria were computed from them. A PASS whose records have no
  truth is recorded as UNVERIFIED in `docs/phase2_gate.md`.
- Old runs are not re-checked against new criteria unless someone re-computes them from the saved records (Update 14 did this for
  the Stage A and Stage B runs that had records).

## 8. Known open items for maintainers
- SR-38 (continuous GNSS comparison) is not wired: no GNSS source in SITL.
- SR-43 (protection level bounds the error): OPEN for the algorithm branches; the Session 2 flight is the evidence.
- The flight-memory fault rerun with the keyframe-0 fix; the pip install from the lock file (not run on the VPS).
- The VPS window sizing (`services/vps/matcher.py`, `window_half_m`) is verified by unit tests and by the 1 km and 3 km Sentinel-2
  runs owned by Session 3.

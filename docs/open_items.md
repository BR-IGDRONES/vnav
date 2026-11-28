# VNAV v2: open items (28 Nov 2026)

Every item that is not done, with its owner and the evidence for it. "Owner" is the session or role that can close it. A
closed item moves to the gate record (`docs/phase2_gate.md`) with its evidence. Nothing here is a flight result.

## A. Blocking (the software gates are not all passed)
| # | Item | Why it matters | Evidence | Owner | Status |
|---|---|---|---|---|---|
| A0 | 3 km take-off check: the 30 m map shift is inside the expected accuracy at 3 km on a 10 m map and is not caught by SR-37 | stated limit; the continuous GNSS comparison (SR-38) is the defence and is not wired | Session 1 (SR-38) | OPEN |
| A1 | Landing does not complete on the live reference path (no landed-on-ground, no disarm). Reproduces at 160 m with a 30 s hover (short mission), not at 40 m; not caused by camera noise, boresight order, machine load, scheduler timing or throttle | the live reference cannot give a new baseline; the split path lands normally | `phase2_gate.md` Updates 16, 18, 19; `bisect2-short-HEAD-160-nonoise` (fails), `bisect1-short-HEAD-nonoise` (passes at 40 m), `ref-defaults-s7` (passes); the events after LAND (17 and 18 missing) | Session 1 | OPEN, time-box reached (four runs). Land-detector conditions at touchdown not identified |
| A2 | Protection level does not bound the error on the algo-a A+B flight; the branch had no alert-limit rule | integrity (SR-43, F25) | `algo_a_runs/optAB_s7`: error 1,119 m, 2,039 published ticks with error above the protection level | Session 2 (algo-a) | OPEN for the algo-a branch; v2 has the 50 m rule (SR-07) |
| A3 | The reference landing of the noisy live run and the 160 m reference after the boresight change | a reference re-baseline is required | `docs/phase2_gate.md` Update 17 | Session 1 | OPEN (blocked by A1) |
| A4 | Stage B split PASSes that have no truth record (fault runs `gate-fault-*`, BIT runs, `split-s1x-*`, `gate2/3/4`) | UNVERIFIED against truth | `docs/phase2_gate.md` Update 14 | Session 1 | OPEN: re-run with the truth file, one at a time |

## B. Optional components, OFF by default (merged; not in the default path)
| # | Item | Status | Evidence | Owner |
|---|---|---|---|---|
| B1 | algo-a heading tracker (`services/vio/heading.py`, A5 option A) | merged, optional; not imported by the default path | algo-a tests pass (pytest, 40) | Session 2 |
| B2 | algo-a image-VIO variants (`services/vio/imu_aided.py`, `services/vio/a1_geometry.py`, the flight-memory image memory) | merged, optional; not default | tests pass; not KEPT by Session 2 | Session 2 |
| B3 | algo-a outage hold in the pipeline (`outage_hold`) | merged, OFF by default; the default pipeline digest is the pre-merge digest (`tests/test_v2_pipeline_default.py`) | digest test | Session 2 |
| B4 | algo-a A2 calibration option | not KEPT; not merged as default | `docs/algo_a_results.md` | Session 2 |
| B5 | OpenVINS bridge (`sim/v2/algo_a/ov_bridge`, `ov_config`) | merged as files; OpenVINS was built on the VPS (26 Nov, install record); not in the v2 default path | `docs/openvins_dryrun.md`, `docs/openvins_install_record.md` | Session 2 |
| B6 | algo-b optional components (run_live_b bench, stagec metrics) | merged; bench tools only; take the lane lock | `docs/algo_b_results.md`; 309 tests pass on the merged tree | Session 3 |
| B7 | Matcher backends ONNX XFeat and ALIKED | optional; SIFT is the default | `services/vps/matcher.py`, `onnx_xfeat.py`, `onnx_aliked.py` | Session 3 |
| B8 | A6 threshold (the 2.5 m step rule, SR-06) | DEFERRED; the proposal stands, the target is set in A6 | `docs/requirements.md` §8 | Phase 4 |

## C. Not done in simulation
| # | Item | Evidence | Owner |
|---|---|---|---|
| C1 | Continuous GNSS comparison (SR-38) not wired: no GNSS source in SITL | `services/vps/georef.py` `compare_gnss` only | Phase 2 (2b) |
| C2 | 3 km Sentinel-2 flight: the climb does not reach cruise; the VPS window (sized on v2) and the climb override are being diagnosed | `docs/phase2_gate.md` Update 9 Sentinel-2 entry; algo-b 3 km record | Session 3 |
| C3 | Flight-memory fault rerun with the keyframe-0 fix | not run | Session 1 |
| C4 | `pip install` from `deploy/lock` on the VPS | not run | Session 1 |
| C5 | Flight-controller parameter and the signing check on a real TELEM2 link | Jetson only | Jetson |
| C6 | Multi-hour soak in SITL | not run | Session 1 |

## D. Jetson-only tests (not runnable on the VPS)
See `docs/jetson_handoff.md` section 3: camera on the Jetson (3.1), TensorRT timing (3.2), thermal and load (3.3), TELEM2 and signing
(3.4), BIT on hardware (3.5), CAMERA_FROZEN on the real sensor (3.6), 30-minute soak (3.7). Calibrated OV9281 and AR0234 profiles
(calculated now, not calibrated). The real sensor noise floor sets the frozen thresholds (SR-41).

## E. Field data
- No real flight has been made. Every result is SITL, synthetic world, or real imagery with a simulated flight (Sentinel-2).
- No real map package for the planned Indian routes (FR-03; `docs/imagery_sources_india.md`).

## F. Safety items that stay as they are
- The protection level above 50 m stops GPS_INPUT (SR-07). Not shown to bound the error in any v2 flight with a real fault.
- A frozen camera while the vehicle is still is flagged by the bit-identical rule (SR-41); near-identical frames are flagged only
  while moving. The real sensor noise must be measured.
- The take-off georeference check is a labelled deviation: the first in-band fix is during the climb (SR-37).

## G. Tags
- v2.0-sim-milestone-1: simulation milestone (this list is its "open" part).
- v2.0-rc1: waits for the Jetson tests and for A1 to A4 to close. Not tagged.

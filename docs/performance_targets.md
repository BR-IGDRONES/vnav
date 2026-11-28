# Performance targets by altitude band (VNAV v2, 28 Nov 2026)

Status: TARGETS, not results. Nothing here has been measured on a real flight or on the Jetson. The simulation numbers in
`docs/phase2_gate.md` are SITL, synthetic or real-imagery-with-simulated-flight, and are not evidence for these targets.

## 1. Horizontal accuracy (95 % of airborne ticks, error against the truth)
| Band (AGL) | Target (95 %) | Assumes (sensors, lens, map, calibration) | Current evidence (simulation only) |
|---|---|---|---|
| 0 to 150 m | 1 to 3 m | OV9281 2.8 mm, calculated (not calibrated); rangefinder for AGL; map 0.5 m/px; boresight calibrated to better than 0.2 deg | 1.0 to 2.8 m error in the reference nominal and Stage B flights (VPS on, synthetic world, error-model VIO) |
| 150 m to 1 km | 2 to 5 m | OV9281 2.8 mm or AR0234 6 mm; map 0.5 m/px (0.5 to 1 m); boresight residual 0.2 deg (11 m at 3 km, 2 m at 500 m) | not measured above 160 m with VPS on; the 1 km Sentinel-2 run had the VPS correctly off |
| 1 to 3 km | 5 to 10 m | AR0234 12 mm or 25 mm narrow; map 10 m/px allowed (the GSD sets the floor); georeference uncertainty about 3 m | Session 3: about 20 m bias at 3.3 km with the budget model; the bias is the boresight (11 m), registration (3 m) and a residual of about 3.6 m; not met yet |
| 3 to 6 km | 10 to 15 m | AR0234 25 mm narrow; map 10 m/px; boresight and registration as above | Session 3: 6 km judged from records; not met |

Horizontal accuracy is the 95 % radial error against the truth in a field test, and against the simulator truth in SITL.

## 2. Integrity (all bands)
- **Zero protection-level violations.** On every published GPS_INPUT tick, the error is not larger than the protection level. A
  violation is an integrity failure (SR-43, F25), not a tuning matter.
- **Protection level covers the systematic terms.** The protection level includes the bias allowance (boresight residual times AGL,
  map georeferencing, half-pixel term), not only k times sigma (SR-07 detail, `services/vps/core.py` `fix_uncertainty`).
- **No wrong fix is published.** A fix that is off by more than the band's target is rejected at the gate or the take-off check, or the
  output stops (SR-37, SR-07).

## 3. Availability (share of airborne ticks with a published, integrity-passing estimate)
| Band | Target | Note |
|---|---|---|
| 0 to 150 m | at least 0.90 (TARGET, to be confirmed by the owner) | VIO carries the estimate between fixes |
| 150 m to 1 km | at least 0.80 (TARGET) | depends on map coverage and matches |
| 1 to 3 km | at least 0.60 (TARGET) | Session 3's budget run: 0.51 coverage with the larger protection level |
| 3 to 6 km | at least 0.40 (TARGET) | coverage is limited by the matcher and the window; the GNSS cross-check is the missing defence |

Availability below the target is a degraded mission, not an integrity failure, provided the output stops (no wrong fix published).

## 4. Dependencies
- Map resolution sets the floor of the horizontal accuracy: 0.5 m/px gives a 0.5 m quantisation term; 10 m/px gives 5 m (the half-pixel term).
- The boresight residual grows with altitude: 0.2 deg gives about 0.35 m per 100 m of AGL.
- The GNSS cross-check (SR-38) is needed for the 3 to 6 km band; without it there is no independent check of the map offset there.

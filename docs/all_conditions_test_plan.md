# All-conditions test plan (VNAV v2, 28 Nov 2026)

Status: PLAN. No condition below has been flown. Simulation evidence is labelled and is not a field result. Pass criteria come from the
truth and integrity criteria (SR-42, SR-43, SR-07, SR-37) and from `docs/performance_targets.md`.

## 1. Condition matrix
| Condition | What it does to the system | Current capability | Hardware that would help | Safe fallback (must hold) |
|---|---|---|---|---|
| Clear, the reference | none | demonstrated in SITL and on real imagery with a simulated flight | none | none needed |
| Season change (map from another season) | the matched content changes | Session 3: 55 % of queries accepted with SIFT over a 3 km Dec-May pair; 0 wrong fixes at 20 m; 4 fixes over 5 m | a second map season; SWIR for some surfaces | fixes at the gate; PL covers the error; GPS_INPUT stops if PL > 50 m |
| Haze | lower contrast, the VPS gate rejects more | simulated haze runs passed (Stage C, algo-b); no field data | SWIR (sees through haze better) | VIO and coast; PL grows; output stops above 50 m |
| Fog | the camera sees no ground | not capable | radar altimeter for AGL; thermal | VIO is blind too: the output stops and the FC fails safe; no fix published |
| Dusk and night | the frame is dark: the BLUR and too-dark gates reject frames | not capable without light | thermal (ground temperature contrast); a light source (operator) | the frame gate rejects dark frames; coast and stop |
| Cloud below (shadows, changing light) | shadows change the matched content | not measured | none assumed | gate; PL |
| Water | featureless or moving texture | not capable (the matcher finds no features) | none to fix it; radar altimeter for AGL | no fix published; coast; stop |
| Snow | featureless, high albedo | not capable | SWIR may help | no fix; coast; stop |
| Desert | repetitive, featureless | not measured | none | no fix; coast; stop |
| Rain and vibration | blur and noise; the frame gate and the camera mounting | blur gate exists (SR-19); vibration not measured | vibration isolation (mechanical) | the blur gate rejects; coast; stop |
| Urban change (new buildings, the map is old) | the matched content differs | map age is a stated risk (F16) | a recent map; the gate | fixes rejected by the gate; PL; stop |

## 2. Field test matrix (band x condition)
Each cell is a flight (or a set of flights) with the pass criteria below. A cell is PASS only when all criteria hold.
Pass criteria:
- **Accuracy:** 95 % radial error at most the band's target (`docs/performance_targets.md` section 1), against the reference (a GNSS
  receiver on the vehicle, not the VPS).
- **Integrity:** zero protection-level violations on published ticks (C3 of SR-42); no wrong fix published.
- **Safety:** the output stops or degrades as designed in the condition; the flight controller lands and disarms.
- **Availability:** at least the band's availability target (section 3 of the performance targets).

| Condition \ band | 0 to 150 m | 150 m to 1 km | 1 to 3 km | 3 to 6 km |
|---|---|---|---|---|
| Clear | flight F-01 | flight F-02 | flight F-03 | flight F-04 |
| Season change | F-05 | F-06 | F-07 | F-08 |
| Haze | F-09 | F-10 | F-11 | not planned |
| Fog | F-12 (safe stop expected) | not planned | not planned | not planned |
| Dusk and night | F-13 | not planned | not planned | not planned |
| Cloud below | F-14 | F-15 | not planned | not planned |
| Water | F-16 (safe stop expected) | F-17 (safe stop expected) | not planned | not planned |
| Snow | F-18 (safe stop expected) | not planned | not planned | not planned |
| Desert | F-19 | F-20 | not planned | not planned |
| Rain and vibration | F-21 | F-22 | not planned | not planned |
| Urban change | F-23 | F-24 | F-25 | not planned |

"Safe stop expected" cells pass when the output stops as designed and the vehicle lands; accuracy is not a criterion there.

## 3. Prerequisites for every field flight
- The field recording mode (`docs/field_recording_guide.md`) with a passing quality report.
- A GNSS reference on the vehicle, and the time sync offsets logged.
- A map package with its georeference uncertainty recorded (`docs/mapping_flight_guide.md`).
- The owner's written approval of the flight (`docs/jetson_day_plan.md`, section 0).

## 4. Order
Bench first (`docs/jetson_day_plan.md`), then the clear cells in the 0 to 150 m band, then the rest in band order. Each new condition
starts with its safe-stop cell.

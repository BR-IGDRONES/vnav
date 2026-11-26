# Real-footage VPS tool (prototype; tested only on SYNTHETIC DJI-shaped data)

Status: PROTOTYPE, 26 Nov 2026. No real footage has been processed yet.

## What it does
`scripts/footage_vps.py` takes a downward video, a DJI-style .SRT log (latitude, longitude, relative altitude, gimbal yaw per frame) and a map package, runs the same VPS localisation as the simulation (`src/vnav_vps.py`: SIFT matching and RANSAC homography) on frames sampled every `--step-s` seconds, and reports the match rate and the error against the logged GPS.

Command:
```
python3 -I scripts/footage_vps.py --video flight.mp4 --srt flight.SRT --map <map_package_dir> \
    --focal-px <focal length in px at the video resolution, from the camera's calibration> --out <folder>
```
Outputs: `fixes.csv` (one row per attempt) and `summary.json` (match rate, reasons, error median/p95/max, labels).

## Assumptions (stated; check on real footage)
- The camera looks straight down (gimbal pitch -90 deg). The frame is rotated by the logged yaw to north-up. **The sign of the rotation (`--yaw-sign`) must be checked on real frames.** On synthetic data +1 matches 15 of 15 attempts; -1 matches 4 of 15.
- `--focal-px` is an input (the camera's calibration). It is not guessed.
- The position prior is the logged GPS with `--prior-sigma-m`. This is a TEST mode: the error is against the GPS that was given as the prior, so a GPS-denied test needs a start fix instead. Labelled in the summary.
- The map must come from licensed imagery (see docs/imagery_sources_india.md) or from the operator's own footage.

## Test results (synthetic only, 26 Nov 2026)
- 30 s synthetic flight at 150 m AGL, 8 m/s, 300 frames, 1280x720, 0.5 m/px map: 15 of 15 accepted, error vs GPS median 0.35 m (p95 0.36 m).
- Same flight with the yaw sign flipped: 4 of 15 accepted (11 rejected as insane homographies).
- Unit tests: tests/test_footage_vps.py (3 tests, end to end on a 10 s synthetic flight).

## Not done
- No real footage; no real DJI SRT format check beyond the fields listed above.
- No attitude other than the yaw (the gimbal pitch and roll are assumed).
- No time sync check between the video and the SRT clock (the tool uses the video's own time).

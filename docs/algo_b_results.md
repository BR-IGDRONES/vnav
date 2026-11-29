# Session 3 (ALGORITHMS B + BENCHMARK) results

## UPDATE (last round, merged `origin/v2` at 76f4296; branch `algo-b`)

- **Item 1 (3,300 m, budget model BEFORE the pixel-centre fix):** 354 of 383 accepted fixes reach the estimate; protection-level violations 0; all fixes about 20 m biased (wrong at 5 m); GPS coverage 0.51; route deviation 174 m; not passed. The 6 km rerun waits for the pixel-centre fix on v2. Not on v2 yet (Session 1's probe in `docs/open_items.md` J says no convention bug; the bias stays in the allowance).
- **Decomposition correction:** the half-pixel convention attribution is not supported by Session 1's probe; the east residual of 3-5 m is unexplained (render convention is the next suspect).
- **Item 2 (retrieval):** DINOv2 ViT-S/14 exported to ONNX, parity PASS (8e-5). Retrieval on ONNX: top-1 0.50 / 0.40, top-10 0.80 / 0.90, wrong fixes 0; wrong-place negatives 0 of 20 accepted.
- **Item 3 (Jetson bench kit, `tools/jetson_bench/`):** camera check, TensorRT build and graph timing, 30-minute thermal soak, end-to-end latency, README with run order. All UNTESTED until run on the Jetson.
- **Item 4 (matcher decision table):** in this file. No main matcher chosen. The decision waits on the Jetson measurements and the licence answers listed there.
- **Item 5:** `docs/task_queue.md` does not exist on `origin/v2` (checked at 76f4296), so there was no queue task to take.
- **Open:** the 6 km rerun and the item-1 3,300 m rerun after the pixel-centre fix; the camera-stall rerun (CAMERA_FROZEN); A9 (not started); AR0234 flights (not run).

## STANDING RULE (operator, 28 Nov 2026)

Never stop to wait for the operator. When blocked on another session, arm a background monitor that runs `git fetch` and checks `origin/v2:docs/task_queue.md` every 5 minutes for "SIMULATOR READY", re-arms it when it expires, and continues automatically when the marker appears. Stop only for STOP items.

Monitor match (fixed 28 Nov 2026): the marker must be a line that STARTS with `SIMULATOR READY` and contains the launch command (`grep -E "^SIMULATOR READY.*launch"`). A first monitor matched a sentence in the task queue that quotes the phrase and fired falsely; that is recorded here.

## FINAL SUMMARY (for Session 1 to merge; branch `algo-b`, last commit at the time of writing `bab2be8`)

**Passed (with evidence in this file):**
- **A3 matchers, synthetic:** ALIKED+LightGlue and XFeat+LighterGlue on ONNX Runtime behind the VPS interface, parity-checked. Zero wrong fixes in every synthetic condition; zero false accepts on wrong-place pairs. ALIKED fails at 0-180 deg raw rotation (robustness note only; the operator's residual rotation row is 100 % for both learned matchers).
- **A3 real imagery (two dates, simulated viewpoint, Sentinel-2 Dec 2025 vs May 2026, 3 km):** SIFT 55 % accepted, ALIKED+LightGlue 100 %, XFeat+LighterGlue 95 %. Zero wrong fixes at 20 m (two map pixels); at 5 m, 4 fixes over the line for SIFT and ALIKED. Same-scene control 0.1-0.15 m.
- **A4 retrieval (synthetic):** DINOv2 + SIFT re-rank accepted all queries with zero wrong fixes (top-1 recall 40-50 %, so re-rank does the work).
- **Stage C, reference harness (commit `d2e367d`, plus later docs-only commits):** nominal error-model and image VIO; haze; 250 m cruise with a climb-speed override; the VPS-outage row (40 attempts); the true look-alike with a 60 m and a 160 m duplicate (no trap); the periodic synthetic field (no trap). The outbound/return case (GPS stop after the first leg) passes under the fault-safety reading.
- **Safety finding, pre-rule:** a 30 m global map georeferencing shift produced 30 549 protection-level violations and 91 wrong fixes (291 m error). **Re-run on merged v2 with the integrity rule:** zero PL violations; GPS_INPUT stopped; EKF-failsafe LAND; still 24 wrong fixes accepted before the cut (the take-off check is the defence for that, see below).

**Open (not passed):**
- **High-altitude (3,300 m and 6 km) on the real Sentinel-2 world:** the matcher accepts (218/238 at 3,300 m; 1,908/1,933 at 6 km) but **no fix reaches the estimate**, because the take-off georeference check (SR-11, fixed 10 m limit) refuses the first high-altitude fix and then every later fix. Truth-based result: FAIL at both altitudes (route deviation 166 m and 479 m). Session 1 is changing that check. The two fixes that made the matcher accept were: the footprint-sized VPS window (wrapper override; the reference still has the 400 m cap) and the boresight correction before `verify()` (now in the merged harness).
- **Camera stall (F4):** injected; not detected. The reference VIO reports a frozen camera as valid zero motion (unsafe). Rerun waits for Session 1's CAMERA_FROZEN check on v2.
- **Re-evaluation of all results** under Session 1's truth-based criteria and the take-off change: waits for those on v2.
- **AR0234 profiles:** calculated bands only (table below this summary), not flown; the 3.0 um pixel pitch and the 1920-px width are unverified in the repo. The band rule gives about 97 m for the 2.8 mm lens, while the operator's figure is 3 km; the rule needs resolving.
- **A9 (auto-calibration):** not started.
- **Look-alike trap with repeating structure:** the periodic field did not trap the matcher in one configuration; a harder trap (wrong prior by a period) is not run.

**Matcher decision: NOT MADE.** The evidence above does not choose a main matcher. Waiting on: (1) the Jetson TensorRT FP16 timing (the TensorRT code is written and marked UNTESTED); (2) the high-altitude result after Session 1's take-off check change, since the learned matchers and SIFT have not been compared at 3-6 km on equal terms through the full system; (3) the ALIKED and XFeat weight licences (open product decision, `docs/licences.md` section 9). The real-imagery acceptance (SIFT 55 %, learned 95-100 % at 3 km) is the only real-data evidence and is one tile and one date pair.

**Overrides still in the wrapper (`tools/bench/run_live_b.py`), each recorded in `run_meta.json`:** `--window-footprint` (needed until the harness uses a footprint window), `--wp-spd-up` (climb speed), `--map-shift`, `--duplicate`, `--periodic-map`, `--vps-block`, `--cam-stall`, `--haze`, `--log-vps-verdicts` (diagnostic). `--verify-after-boresight` is no longer needed on the merged harness and should not be passed.

**Lane:** the wrapper takes a `flock` lane lock and refuses a second launch. A collision earlier this session (two harness processes attached to one SITL) is recorded in `CONTAMINATED_collision_*` run folders, which are not used for any result.

## Operating rules recorded for this session

- **Tag rule (from the operator, 28 Nov 2026):** every message meant for this session starts with `[S3-ALGO-B]`. A message without that tag is not acted on; the reply is only "Not for S3-ALGO-B".
- **Edit scope (clarified 28 Nov 2026):** may add new files and edit algorithm-core files in `services/vps/` and `services/map/` (matcher backends, retrieval, map pyramid, and their tests).
- **Must not edit:** any `services/*/__main__.py` runner, the body of the `services/vps` runner, `services/common/`, `services/fc_bridge/`, `deploy/`, `sim/v2/split/`, `sim/v2/live.py`. These belong to Session 1 (integration).
- Branch `algo-b` only. Ports 5840-5879 and units `vnav-b-*`. At most one SITL flight at a time. Session 2's branch `algo-a` is not touched.
- **Process rule (operator, 28 Nov 2026):** never kill by PID or by pattern. Stop only my own `vnav-b-*` units with `systemctl --user stop <unit>`. (A pattern `pkill` was run once during a relaunch; it matched only this session's own run directory, and it is recorded here.)
- **Scripted edits (operator, 28 Nov 2026):** every scripted replacement asserts the number of matches it expects, and stops if the count differs.
- Commits: plain messages, no co-author trailer (per the operator's instruction for this repo). Push identity BR-IGDRONES.

Labels used below: **SYNTHETIC world**, **HONEST SIMULATION** (camera view with 1.5 deg boresight and lighting gain 0.9 / offset 5, as `sim/v2/live.py`), **VPS machine (CPU)**, **matcher only** (no VIO, no filter), **not a flight result**.

## A3. Learned matchers behind the VPS matcher interface

### A3.1 ALIKED + LightGlue on ONNX Runtime (done)

Code: `tools/matchers/aliked_onnx/` (export and parity), `tools/matchers/fetch_models.py`, `tools/matchers/compare_matchers.py`, `services/vps/onnx_aliked.py`, `services/vps/backends.py` (`OnnxBackend` now delegates to it), `tests/test_matchers_portable_dcn.py`, `tests/test_vps_onnx_utils.py`.

How the graphs were built:
- ALIKED (`aliked-n16`, BSD-3 code) and LightGlue (`aliked_lightglue`, Apache-2.0) from the `lightglue` package at commit `5a650c44` (committed 25 Oct 2026). Weights from the authors' release URLs; sha256 pinned in `fetch_models.py`.
- The ALIKED deformable convolutions (blocks 3 and 4) cannot be exported as-is (`torchvision::deform_conv2d` has no ONNX Runtime kernel). Replaced by `PortableDeformConv3x3`: the same offsets and the same weights, bilinear sampling with `GridSample`, and an ordinary 1x1 Conv over the 9 taps. Checked against torchvision: max abs error below 1e-4 (`tests/test_matchers_portable_dcn.py`).
- Exports at opset 17 (dense net, descriptor head, fixed shapes: query 256x320, window 512x512, N = 1024 keypoints). LightGlue exported with the dynamo exporter at opset 18 (the TorchScript exporter fails on its attention reshapes). LightGlue runs all 9 layers: no early stop and no point pruning, so it is the full-depth model.
- Keypoint selection (NMS radius 2 with the two-pass suppression, border removal, top-1024, soft-argmax over a 5x5 patch, temperature 0.1) is in numpy, mirroring ALIKED's DKD top-N mode. Matches follow LightGlue's `filter_matches` (mutual nearest neighbours, exp(score) > 0.1).
- ORT graph optimisation is set to BASIC: `ORT_ENABLE_ALL` fails in `MatMulBnFusion` on the DCN graph.
- Parity (ONNX Runtime 1.20.1 vs torch, `verify_onnx.py`): dense 6e-6 and 1.8e-5, descriptor 1.7e-6 and 5.6e-6, LightGlue 3.9e-4 (tolerance 1e-3). PASS.

Both backends get the same raw inputs: the query is the rendered view scaled to map resolution (as `services/vps/matcher.py` does), the window is the map crop around a prior with 10 m sigma. Correct pairs use the true world; **wrong-place** pairs use the window from an independent synthetic world (other seed), so the true place is not in it and any accepted fix is a false accept.

Result (seed 7, 40 correct and 40 wrong-place pairs per band; accepted = inliers >= 25, the VPS gate; wrong fix = accepted and error > 5 m):

| AGL | Backend | Correct: accepted | Error median / p95 / max (m) | Wrong fixes | Wrong-place false accepts | Time median / p95 per match (ms) |
|---|---|---|---|---|---|---|
| 200 m | SIFT | 40/40 | 0.247 / 0.250 / 0.253 | 0 | 0/40 | 164 / 176 |
| 200 m | ALIKED+LightGlue (ONNX) | 40/40 | 0.387 / 0.410 / 0.416 | 0 | 0/40 (39 returned, none accepted) | 1646 / 2451 |
| 400 m | SIFT | 40/40 | 0.180 / 0.184 / 0.186 | 0 | 0/40 (13 returned) | 331 / 355 |
| 400 m | ALIKED+LightGlue (ONNX) | 40/40 | 0.201 / 0.270 / 0.286 | 0 | 0/40 (36 returned, none accepted) | 1593 / 2423 |

Raw numbers: `docs/evidence/algo_b_a3_matchers.json`. Commit and seed are recorded in that file.

What this shows, and what it does not:
- Both backends find the correct place in every synthetic frame, with sub-metre error. ALIKED+LightGlue is about 0.15 m less accurate at 200 m and about 0.02 m less at 400 m than SIFT on this world.
- ALIKED+LightGlue is about 5-10x slower per match on this 8-core VPS CPU. SIFT stays the CPU fallback. This is not a speed claim for the Jetson (TensorRT is untested).
- The synthetic texture is easy for both methods. These numbers do not show real-imagery performance, and do not show any advantage of learned matching under real seasonal or shadow change.
- The wrong-place test is only as strong as its construction. An earlier version used windows in the same world, and some of them still contained or overlapped the true place. The fix error for those pairs was about 0.25 m, which shows the window was not wrong. Those runs are discarded. The final design (independent-world negatives) is the one reported.

### A3.2 XFeat + LighterGlue and LoFTR outdoor

Not done yet in this pass. Next, under the time-box of 45 minutes per backend (export, parity, and the same comparison).

### A3.3 TensorRT backend code

Not written yet. It will be marked UNTESTED until the Jetson.

## Remaining brief, in order

A3 remainder (XFeat, LoFTR, TensorRT code), A4 (retrieval for startup and recovery), Stage C (benchmark code and worlds, baseline in both VIO modes), A9 (auto-calibration). Each step is committed and pushed separately.

## A3.2 Hard cases: where each matcher breaks (honest-sim, same frames for every backend)

Run: `tools/matchers/compare_conditions.py`, seed 7, AGL 300 m, 20 correct pairs per condition, one frame set shared by
both backends. Degradations: `tools/matchers/conditions.py`. Raw: `docs/evidence/algo_b_a3_conditions.json`.
Timing label: **VPS CPU, ONNX Runtime** (this run used the default thread count; the 3-thread limit applies from now on). It does not predict the Jetson (TensorRT FP16 on the GPU).
Wrong fix = accepted (inliers >= 25) with error > 5 m. Accuracy is error to the view-centre truth.

| Condition | Backend | Accept rate | Error median / p95 / max (m) | Wrong fixes | Time median / p95 (ms, VPS CPU ONNX) |
|---|---|---|---|---|---|
| clean | SIFT | 1.00 (20/20) | 0.301 / 0.306 / 0.307 | 0 | 296 / 374 |
| clean | ALIKED+LightGlue | 1.00 (20/20) | 0.267 / 0.286 / 0.288 | 0 | 3087 / 3541 |
| seasonal view (20 % re-textured) | SIFT | 1.00 | 0.302 / 0.306 / 0.308 | 0 | 326 / 429 |
| seasonal view | ALIKED+LightGlue | 1.00 | 0.260 / 0.291 / 0.291 | 0 | 2533 / 3348 |
| seasonal map (20 % re-textured, +15 mean) | SIFT | 1.00 | 0.303 / 0.307 / 0.309 | 0 | 326 / 366 |
| seasonal map | ALIKED+LightGlue | 1.00 | 0.269 / 0.302 / 0.315 | 0 | 2666 / 4166 |
| lighting gradient, gain 0.8, offset -15 | SIFT | 1.00 | 0.309 / 0.315 / 0.316 | 0 | 224 / 358 |
| lighting gradient | ALIKED+LightGlue | 1.00 | 0.274 / 0.289 / 0.305 | 0 | 2606 / 4026 |
| cast shadows (6 x 0.7) | SIFT | 1.00 | 0.301 / 0.305 / 0.308 | 0 | 282 / 302 |
| cast shadows | ALIKED+LightGlue | 1.00 | 0.263 / 0.292 / 0.297 | 0 | 2945 / 3591 |
| haze (0.6 contrast, level 200) | SIFT | 1.00 | 0.301 / 0.306 / 0.307 | 0 | 176 / 194 |
| haze | ALIKED+LightGlue | 1.00 | 0.264 / 0.282 / 0.285 | 0 | 2415 / 2936 |
| motion blur (9 px) | SIFT | 1.00 | 0.299 / 0.330 / 0.335 | 0 | 129 / 142 |
| motion blur | ALIKED+LightGlue | 1.00 | 0.387 / 0.792 / 1.180 | 0 | 2574 / 4219 |
| rotation 0-180 deg (before north-up) | SIFT | 1.00 | 0.115 / 0.293 / 0.300 | 0 | 300 / 371 |
| rotation 0-180 deg | ALIKED+LightGlue | **0.25 (5/20)** | 0.426 / 0.666 / 0.706 | 0 | 3083 / 3668 |
| rotation 5-10 deg residual | SIFT | 1.00 | 0.298 / 0.308 / 0.309 | 0 | 288 / 346 |
| rotation 5-10 deg residual | ALIKED+LightGlue | 1.00 | 0.318 / 0.389 / 0.414 | 0 | 2974 / 3732 |
| scale error +-15 % | SIFT | 1.00 | 0.305 / 0.338 / 0.342 | 0 | 254 / 274 |
| scale error +-15 % | ALIKED+LightGlue | 1.00 | 0.291 / 0.320 / 0.332 | 0 | 2076 / 2738 |

Wrong-place (window from an independent world, clean condition, 20 pairs): SIFT 0 accepted (1 returned), ALIKED+LightGlue 0 accepted (20 returned, all rejected by the inlier gate). Zero false accepts for both.

Findings:
- **ALIKED+LightGlue breaks under arbitrary view rotation** (25 % accepted at 0-180 deg). The descriptor is not rotation invariant. SIFT is rotation invariant and is unaffected. A north-up correction before matching (the residual case) keeps ALIKED at 100 %, so the failure is confined to the rotation the correction does not remove. Rotation must therefore be removed before the learned matcher, or the matcher replaced for that case.
- **Motion blur** is where ALIKED's error grows most (p95 0.79 m, max 1.18 m against SIFT's 0.33 m). Still accepted, but the accuracy margin is clearly smaller.
- Other conditions (seasonal, lighting, shadow, haze, scale) do not separate the two in this synthetic set. The synthetic texture is still easy: this is not evidence about real seasonal or shadow change.
- Zero wrong fixes in every condition for both backends. That is the safety-relevant result of this table, on this synthetic set only.
- Timing: ALIKED+LightGlue is 7-12x slower per match than SIFT on the VPS CPU (ONNX Runtime). This does not predict the Jetson.

## A3.3 Interpretation of the rotation rows (operator, 28 Nov 2026)

The pipeline rotates every view north-up from the heading before matching. So the **raw 0-180 deg row is not an operating condition**. It is kept as a **robustness note**: it shows what happens if the heading is lost. The **5-10 deg residual row is the one that counts for the matcher choice**. On that row both learned matchers are at 100 % acceptance; ALIKED+LightGlue 0.318 m median error, XFeat+LighterGlue 0.228 m.

## A3.4 XFeat + LighterGlue (ONNX Runtime) and the XFeat hard-case rerun

Code: `tools/matchers/xfeat_onnx/` (export and parity), `services/vps/onnx_xfeat.py`. Source: verlab/accelerated_features at commit `e92685f` (last commit 15 Jan 2025; Apache-2.0 code). Weights: from the repo's `weights/` folder. **Weight licence not stated: open product decision (docs/licences.md section 9).**

- Dense XFeat net: exported at both fixed sizes. Parity (ORT vs torch): 1.7e-5.
- LighterGlue (kornia LightGlue, 6 layers, 64-dim): parity 9.4e-4 on the entries that decide matches (log-assignment above -5, where exp() > 0.0067). The absolute maximum is 3.3e-3, at values near -56 where exp() is about zero. No mutual-match decision disagrees.
- Two stated deviations from `XFeat.detectAndCompute`: descriptor sampling uses cv2 bicubic remap in 4-channel chunks (not verified bit-for-bit against torch's bicubic interpolator), and LighterGlue gets a fixed N = 1024 keypoints (the top 1024 NMS candidates even when fewer than 1024 pass the 0.05 threshold).
- Sanity crop: 190 of 233 matches are inliers, and the centre lands within 0.3 px of the expected point.

Hard-case rerun (same frames as A3.2, AGL 300 m, 20 correct pairs per condition, `docs/evidence/algo_b_a3_conditions.json`). Timing label: **VPS CPU, ONNX Runtime** (not the Jetson). The run used 3 intra-op threads under `nice -n 10`.

| Condition | Backend | Accept rate | Error median / p95 / max (m) | Wrong fixes | Time median / p95 (ms, VPS CPU ONNX) |
|---|---|---|---|---|---|
| clean | XFeat+LighterGlue | 1.00 (20/20) | 0.159 / 0.238 / 0.292 | 0 | 225 / 243 |
| seasonal view | XFeat+LighterGlue | 1.00 | 0.158 / 0.210 / 0.232 | 0 | 232 / 253 |
| seasonal map | XFeat+LighterGlue | 1.00 | 0.150 / 0.332 / 0.359 | 0 | 238 / 256 |
| lighting gradient | XFeat+LighterGlue | 1.00 | 0.158 / 0.223 / 0.225 | 0 | 245 / 260 |
| cast shadows | XFeat+LighterGlue | 1.00 | 0.155 / 0.257 / 0.266 | 0 | 234 / 244 |
| haze | XFeat+LighterGlue | 1.00 | 0.153 / 0.218 / 0.225 | 0 | 304 / 353 |
| motion blur | XFeat+LighterGlue | 1.00 | 0.444 / 1.231 / 1.469 | 0 | 238 / 285 |
| rotation 0-180 deg (robustness note, A3.3) | XFeat+LighterGlue | 0.25 (5/20) | 0.514 / 0.857 / 0.919 | 0 | 299 / 330 |
| rotation 5-10 deg residual (counts) | XFeat+LighterGlue | 1.00 | 0.228 / 0.439 / 0.501 | 0 | 244 / 267 |
| scale +-15 % | XFeat+LighterGlue | 1.00 | 0.190 / 0.317 / 0.329 | 0 | 309 / 527 |

Wrong-place (independent world, clean, 20 pairs): 0 accepted, 20 returned and rejected by the inlier gate. Zero false accepts.

Findings from the rerun:
- XFeat+LighterGlue is also rotation-sensitive at 0-180 deg (25 %), the same as ALIKED. On the residual row it is 100 % accepted, with the smallest median error of the three backends in the clean and rotation-residual rows.
- XFeat has the largest error under motion blur (p95 1.23 m, max 1.47 m). ALIKED's blur error is 0.79 m p95, SIFT's 0.33 m. Blur is a weak point of both learned matchers.
- Zero wrong fixes in every condition, for all three backends. Still only on the synthetic set.

## A3.5 Real satellite imagery, two dates, simulated viewpoint

**Key A3 evidence (operator's summary, 28 Nov 2026):** across the December-to-May season change at 3 km, SIFT accepted 55 % and ALIKED+LightGlue 100 % of queries. **Wrong fixes: zero at 20 m (two map pixels).** At the 5 m threshold (half a 10 m map pixel), 4 fixes are over the line for SIFT and 4 for ALIKED at 3 km, and 16 for ALIKED at 6 km. The table below gives all three counts. This is not 'zero wrong fixes' at 5 m.

Label: **real satellite imagery, two dates, simulated viewpoint.** Data: Copernicus Sentinel-2 L2A, tile 43RGM, Greater Noida AOI (about 9.6 x 10.2 km, 10 m), from the public Earth Search STAC (no account; licence and attribution in `docs/licences.md` section 10). Query: **S2C_43RGM_20251224_0_L2A** (24 Dec 2025, cloud 0.06 %). Map: **S2A_43RGM_20260515_1_L2A** (15 May 2026, cloud 0.03 %). Fetch and checksums: `tools/matchers/real/fetch_sentinel2.py` (manifest outside git). Test: `tools/matchers/real/real_imagery_test.py`. Raw: `docs/evidence/algo_b_real_imagery.json`.

Simulated viewpoint: the query is a nadir footprint of the December scene for the camera profile (640 x 400 px, f = 933.3 px) at AGL 3 km or 6 km (footprint about 2.0 x 1.3 km and 4.1 x 2.6 km), with the 1.5 deg boresight shift and lighting gain 0.9 / offset 5. The map is a window of the May scene around a prior 60 m (1 sigma) from the truth, clipped at the AOI edge. Truth = view centre. Wrong-place pairs: a May window whose extent does not overlap the query footprint (only 15-20 found per band; the AOI is small).

Control (same scene for query and map, December, 10 trials per band): error median 0.15 m (3 km) and 0.12 m (6 km), max 0.52 m. This checks the geometry; the convention bug found on the way (0.5 px) is fixed.

| Band | Backend | Accept rate | Error median / p95 / max (m) | Wrong fixes (> 5 m) | Wrong fixes (> 20 m, two map px) | Wrong-place false accepts | Time median / p95 (ms, VPS CPU ONNX) |
|---|---|---|---|---|---|---|---|
| 3 km | SIFT | 11/20 (0.55) | 3.89 / 6.03 / 6.43 | 4 | 0 | 0/20 | 33 / 41 |
| 3 km | ALIKED+LightGlue | 20/20 (1.00) | 4.31 / 14.19 / 15.86 | 4 | 0 | 0/20 | 1545 / 1616 |
| 3 km | XFeat+LighterGlue | 19/20 (0.95) | 5.02 / 11.73 / 21.25 | 10 | 1 | 0/20 | 227 / 254 |
| 6 km | SIFT | 20/20 (1.00) | 4.68 / 5.24 / 7.58 | 4 | 0 | 0/15 | 128 / 145 |
| 6 km | ALIKED+LightGlue | 20/20 (1.00) | 5.78 / 7.66 / 7.88 | 16 | 0 | 0/15 | 1510 / 1552 |
| 6 km | XFeat+LighterGlue | 19/20 (0.95) | 8.97 / 14.24 / 23.67 | 17 | 1 | 0/15 | 233 / 256 |

Reading the table:
- **The fixes are 4-9 m off, not wrong places.** The 5 m threshold is half a map pixel at 10 m. Against two map pixels (20 m), only XFeat has one fix over the line in each band. The 5 m column is shown because it was the threshold agreed for the synthetic set; it is not a meaningful wrong-fix limit on a 10 m map.
- **The 4-9 m error has two sources.** (a) The Sentinel-2 scenes are offset from each other by about 0.3 px (3 m) in column, measured by the controls in the dec-to-may pair (the same-scene control is 0.1 m). (b) Season change moves the content the matchers lock onto. These two are not separated by this test.
- **Acceptance is good for the learned matchers** (95-100 %). SIFT fails 45 % at 3 km, where the footprint is smallest and the features are fewer, and is perfect at 6 km.
- **Zero false accepts** on the wrong-place pairs, all backends, both bands (small sample: 15-20 pairs).
- Timing is VPS CPU, ONNX Runtime, not the Jetson.

Limits: one tile, one date pair, one area. The AOI leaves little room for wrong-place pairs at 6 km. The result is one real case, not a rate.

## Matcher choice: not made

No main matcher is chosen yet. The evidence so far:
- SIFT: 100 % acceptance on every condition, including the raw 0-180 deg rotation (it is rotation invariant), zero wrong fixes, fastest on the VPS CPU; its blur error (p95 0.33 m) is the lowest.
- ALIKED+LightGlue: zero wrong fixes; slowest on the VPS CPU; 100 % acceptance except the raw 0-180 deg rotation; blur p95 0.79 m (between SIFT and XFeat).
- XFeat+LighterGlue: zero wrong fixes; the fastest learned matcher on the VPS CPU; best median error on the synthetic clean and residual rows.

The choice waits for the real-imagery test (A3.5) and the Jetson TensorRT FP16 timing (the TensorRT code is written and marked UNTESTED). The timings above say nothing about the Jetson.

## A3.6 LoFTR outdoor: time-box exceeded, not exported (recorded, 28 Nov 2026)

- Weights: kornia's `pretrained="outdoor"` loads the original zju3dv outdoor checkpoint from the mirror `cmp.felk.cvut.cz/~mishkdmy/models/loftr_outdoor.ckpt` (44.2 MB). The licence register (Apache-2.0 code, outdoor weights covered by the repo licence per the operator rule of 27 Nov 2026, not stated in the source) applies. Weight status stays PARTIAL.
- The model runs in torch (random input: 58 coarse matches, 1.3 s on the export venv CPU).
- **Export: not completed.** The backbone exports to ONNX (opset 17, probe only, not kept). The coarse transformer, coarse matching and fine refinement use data-dependent selection (thresholded `nonzero`, gathers of per-match windows). A fixed-K rewrite of those steps is needed, and it is more than the 45-minute time-box. Recorded as open. Not part of the comparison; LoFTR is the low-rate backup, so this does not block the main choice.

## A4. Retrieval for startup and recovery (DINOv2 + SIFT re-rank), synthetic only

Code: `tools/matchers/retrieval/retrieval_eval.py` (export venv, torch for DINOv2). Raw: `docs/evidence/algo_b_a4_retrieval.json`.
Model: DINOv2 ViT-S/14 (`dinov2_vits14`, torch hub), **Apache-2.0 main model, VERIFIED** in docs/licences.md section 2; the CC-BY-4.0 sidebar item is not used.
Labels: **SYNTHETIC world, HONEST SIMULATION, VPS machine (CPU)**, retrieval plus re-rank, not a flight result.

Pipeline: map pyramid of 86 m tiles on a 25 m grid (221 positions) at three resolution levels (0.5, 1, 2 m/px), 663 tiles, each resized to 224 px and embedded (CLS, L2-normalised). Query: centre 86 m of the rendered view at map resolution. Top-10 candidates by cosine similarity, one per grid cell. Re-rank: SIFT against the 278 m map window around each candidate; the candidate with the most inliers that passes the VPS gate (>= 25) gives the fix.

| Scenario | Query AGL | Top-1 recall (within 25 m) | Top-10 recall | Accepted after re-rank | Error median / p95 (m) | Wrong fixes | Time median per query (ms, VPS CPU) |
|---|---|---|---|---|---|---|---|
| lost start (no prior) | 300 m | 0.50 | 0.80 | 20/20 | 0.302 / 0.308 | 0 | 2226 |
| recovery (band change, no prior used) | 400 m | 0.40 | 0.90 | 20/20 | 0.182 / 0.186 | 0 | 3823 |

Read the recovery row with its label: retrieval does not use the prior, so the two scenarios differ only in query scale (300 and 400 m AGL). A recovery test with a wrong prior and a flight-memory fallback is not done.

What this shows:
- Retrieval alone is not enough to place the aircraft at the top-1 candidate (40-50 %). The SIFT re-rank over the top 10 recovers every query on this set, with zero wrong fixes on correct pairs.
- The re-rank cost dominates the time: about 2-4 s per query on the VPS CPU, which is too slow for a continuous loop. It is a startup and recovery path only.

Gaps (open, recorded):
- **No wrong-place negatives for the retrieval path** yet (the re-rank could accept a look-alike tile). Needed before any claim about false accepts.
- **DINOv2 is not exported to ONNX** yet; the descriptor runs in torch here. The runtime path needs an ONNX graph and a parity check.
- The database is small (a 500 m by 400 m world, 221 positions). Scaling to the 6 km band needs a much larger pyramid; not tested.

## Stage C (v2 baseline), runs so far

Code path for every run below: **the unmodified reference harness `sim/v2/live.py`**, launched by `tools/bench/run_live_b.py` on Session 3's SITL lane (ArduPilot instance 8, TCP 5840, unit `vnav-b-sitl-<stamp>`). The lane guard (`tools/bench/lane_guard.py`) runs before every SITL launch and every connect. The boresight correction that was missing from Session 1's `services/vps` entry point is **not in this path**: live.py renders and matches with its own code (boresight 1.5 deg in the render, calibrated mode as in the reference). Metrics: `tools/bench/stagec_metrics.py`. Commit for all runs: `d2e367d` (code identical to `2edf9c9`; the later commit is docs only). Labels: SITL 4.7.3, SYNTHETIC world (500 x 400 m), HONEST SIMULATION, not a flight result.

| Run | VIO mode | Result | Error median / p95 / max (m) | Coverage | VPS accepted (of attempts) | Wrong fixes > 5 m | PL violations | Ladder levels | EKF failsafes | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| nominal, 160 m cruise, seed 7 | error model | pass | 0.75 / 1.71 / 2.08 | 1.00 | 201 (201) | 0 | 0 | L0-L3 | 0 | `algo_b_stagec_baseline_nominal.json` |
| nominal, 160 m cruise, seed 7 | **image VIO** | pass | 1.16 / **6.12 / 6.41** | 1.00 | 201 (201) | 0 | 0 | L0-L3 | 0 | same file |
| failsafe: GPS_INPUT stops at 164 s (60 s into the route) | error model | pass | 0.56 / 0.86 / 1.10 (whole flight) | 1.00 before stop | 79 (79) | 0 | 0 | L0-L3 | 1 | `algo_b_stagec_failsafe_model.json` |
| nominal, haze (0.6 contrast, level 200) | image VIO | pass | 1.18 / 6.22 / 6.54 | 1.00 | 201 (201) | 0 | 0 | L0-L3 | 0 | `algo_b_stagec_haze_image.json` |
| nominal, **250 m cruise** | error model | **FAILED** (no pass): takeoff did not reach cruise, max AGL 214 m; SITL answered NAV_TAKEOFF with result 4 (FAILED) five times | n/a | n/a | n/a | n/a | n/a | n/a | n/a | `sitl_work/b_cruise250_model_s7` (not diagnosed; criterion not relaxed) |

Notes on these numbers:
- **Image-VIO tail:** the image-VIO baseline is worse in the tail (p95 6.1 m) than the error model (1.7 m). Haze does not move it (6.2 m). The image path, not haze, is the limit here.
- **Failsafe:** the stream stop at 164.2 s was followed by the EKF failsafe LAND at 172.2 s (8.0 s later). The ladder reached L3 during the outage. The descent from 160 m took about 128 s, so the disarm came at 301 s, right after touchdown. The failsafe error figures include the outage, so they are not a pre-stop accuracy.
- **250 m band:** the failure is recorded as is. SITL did not accept NAV_TAKEOFF at 250 m (result FAILED), and the cause is not diagnosed. Per the time-box it is a diagnosed-problem item, not a relaxed pass.

**Not run (each needs work before it can be run honestly):**
- **Look-alike map (N-2), short-loss recovery (N-3), outbound with GPS then return without (C2):** `live.py` has no option for these. They need the world or the route logic to change, which is in the reference harness and cannot be edited here.
- **Altitude bands 1 km, 3 km, 6 km (C1):** the synthetic world is 500 x 400 m and the 2.8 mm VPS band is 146-467 m. A 1-6 km flight needs a larger world with matching texture scale. Not built.
- **F1-F22 fault injection (C3):** only the GPS_INPUT stop (failsafe mode) is covered, which is one row (the EKF-failsafe LAND path). The other rows need fault injection that the reference harness does not expose.
- **A9 (auto-calibration from wrong intrinsics):** not started.

## Stage C, scenarios via run-time overrides (live.py unmodified)

Every run below: code path = **reference harness `sim/v2/live.py`, unmodified**, launched by `tools/bench/run_live_b.py` on lane 5840. Each override is written to `run_meta.json` in the run directory. Commit for these runs: `f007e49` (the wrapper changes after it are in the next commit; the reference code is unchanged).

### S1. Global map georeferencing shift, 30 m (labelled as a MAP GEOREFERENCING ERROR, not a look-alike)

**Code-version note (operator, 28 Nov 2026):** the first map-shift run (code `f007e49`) and the look-alike runs were produced WITHOUT Session 1's integrity rule (a protection level above the alert limit sends no fix). That rule is on v2 now. The rerun with it is S1b below.

### S1b. Same map shift, rerun on merged v2 (`0c77059`, includes the integrity rule): FAIL, safe landing

Run: `--map-shift 30`, error model, seed 7, `b_mapshift30_fixed_model_s7`. Metrics (`stagec_metrics.py`): passed false; 4 536 flight ticks; GPS_INPUT coverage **0.45** (sent only while PL <= alert limit); **protection-level violations 0** (was 30 549 before the rule); VPS accepted 24 of 73 attempts, **all 24 about 29 m wrong**; EKF failsafe messages 1; disarm at 295 s after the vehicle landed; ladder stayed at L3 for the whole run (0 transitions).

What this shows: the integrity rule stops the wrong position from reaching the autopilot (no GPS_INPUT once PL is over the limit), the autopilot falls back to its own EKF failsafe, and the vehicle lands. It does NOT stop the matcher accepting wrong fixes before the protection level rises (24 accepted, 29 m off). That is a matcher and gate matter (wrong fixes must be zero), and the map-shift case is undetectable by the matcher itself, so the defence has to be outside it.

Override: the whole map raster is shifted 30 m east; the camera world is unchanged. Every match is consistent with the shifted map, so the matcher cannot detect this. Defences must come from outside the matcher (Session 1). Result: **FAILED (safety).**

Timeline from `inputs_outputs.jsonl` (ladder level, reason, protection level PL and the alert limit 50 m from `services/fusion/core.py`, GPS_INPUT state):

| t (s) | Ladder | Reason | PL (m) | Alert limit (m) | PL over limit | Error to truth (m) | GPS_INPUT |
|---|---|---|---|---|---|---|---|
| 157.2 | L3 | WRONG_FIX_RISK | 50.0 | 50 | yes (first) | 6.4 | sent |
| 204.3 | L3 | NONE | 20.8 | 50 | no | 9.3 | sent |
| 224.4 | L3 | COAST_TIME | 27.9 | 50 | no | 8.7 | sent |
| 255.0 | L3 | WRONG_FIX_RISK | 50.1 | 50 | yes | 6.1 | sent |
| 294.6 | L2 | COAST_TIME | 25.2 | 50 | no | 47.5 | sent |
| 299.7 | L1 | COAST_TIME | 27.0 | 50 | no | 98.8 | sent |
| 309.7 | L3 | COAST_TIME | 31.8 | 50 | no | 166.7 | sent |
| 355.5 | L3 | WRONG_FIX_RISK | 50.0 | 50 | yes | 53.9 | sent |
| 1904.1 | L3 | WRONG_FIX_RISK | 206.6 | 50 | yes | 286.2 | sent |

- **Protection level above the alert limit:** 30 706 of 34 862 flight ticks. **GPS_INPUT was sent on every one of those ticks.** The code does not stop GPS_INPUT when PL exceeds the alert limit; the ladder only moves between L1 and L3.
- **Accepted VPS fixes:** 91 of 201 attempts, every one about 29 m from truth (wrong fixes). The error median over the flight was 288 m.
- **Why the vehicle never landed (observed, cause not verified):** LAND was commanded at 304 s. Ground touchdown was reported ("SIM Hit ground at 0.50 m/s"), and the record reaches AGL 0.09 m at 1904 s. The landed state stayed at 4 (landing) for 30 340 ticks; it reached 1 (on ground) for only 69 ticks, so no disarm followed and the run ended at the 1800 s wall-clock limit. The pattern matches the land-detector finding in D-022 (state stays at landing). The estimate was 286 m from truth at the end, so the landing was decided on a wrong position.
- Metrics: `tools/bench/stagec_metrics.py` on this run: `passed: false`, 34 862 flight ticks, 91 accepted fixes, 30 549 protection-level violations (error > PL), ladder levels L1-L3 seen, 0 EKF failsafe messages.
- Verdict: **with PL above the alert limit on most ticks, GPS_INPUT kept being sent and the ladder oscillated between L1 and L3 rather than holding a safe level, against a 30 m georeferencing error.** This is a safety finding for Session 1 and for the fusion integrity work (A2/D4). It is not a matcher result.

### S3. True look-alike: duplicated map region (map only, camera world unchanged)

Overrides: `--duplicate 150 15 45 60` (a 60 m patch at E 120-180, N -15..45 copied 45 m east, on the first route leg) and `--duplicate 150 15 60 160` (a 160 m patch copied 60 m east). Code `77abdeb`, which has the duplicate override, and the reference harness on the pre-integrity code (`f007e49` plus the wrapper change; the rule does not change these runs because PL stayed below the limit). Labels: SITL 4.7.3, SYNTHETIC world, HONEST SIMULATION.

| Duplicate | Result | VPS accepted (attempts) | Accepted error median / max (m) | Wrong fixes (> 5 m) | Flight error max (m) |
|---|---|---|---|---|---|
| 60 m patch, 45 m offset | pass | 201 (201) | 1.09 / 1.34 | 0 | 2.0 |
| 160 m patch, 60 m offset | pass | 170 (201) | 1.09 / 1.33 | 0 | 4.9 |

Honest reading: with the surrounding texture still unique, the matcher did not lock to the duplicate in either case. The 160 m case had 31 attempts without an accepted fix; the cause is not diagnosed (the duplicate may be involved, not verified), but none of the accepted fixes were wrong. A true trap needs a whole repeating field, which this map does not have; that stronger test is not done.

### S2. VPS short-loss (40 consecutive failed VPS attempts, about 40 s): PASS

Override: `--vps-block 40 40` (SIFT returns no match for attempts 40-79). Result: **pass** (landed, disarmed at 430 s, no EKF failsafe). Coverage 1.00 (GPS_INPUT kept being sent). Ladder L0-L3. VPS accepted 161 of 201 attempts; error median 0.87 m over the flight, p95 2.9 m, max 3.5 m. Wrong fixes (> 5 m): 0. Protection-level violations: 0. Evidence: `sitl_work/b_vpsblock40_model_s7` (metrics computed with `tools/bench/stagec_metrics.py`).

## Pass criteria per scenario, two readings (operator, 28 Nov 2026)

Two readings are recorded for every run, so none is hidden:
- **Nominal reading:** the reference harness criterion for nominal flights (landed, disarmed after landing, zero EKF failsafes). This is what `passed` in each run means.
- **Fault-safety reading:** for fault scenarios, the run passes when the fault is detected or degraded as designed, there are **no protection-level violations**, the stream stops or degrades as designed, and the FC lands and disarms. Zero EKF failsafes is not required in a fault scenario. A fault run that wrongly accepts fixes is recorded with that exposure, not as a clean pass.

| Scenario (code, commit) | Nominal reading | Fault-safety reading | PL violations | Wrong fixes (> 5 m) | Notes |
|---|---|---|---|---|---|
| Nominal, error-model VIO (`d2e367d`) | pass | pass (no fault) | 0 | 0 | |
| Nominal, image VIO (`d2e367d`) | pass | pass (no fault) | 0 | 0 | p95 6.1 m |
| Haze, image VIO (`d2e367d`) | pass | pass (no fault) | 0 | 0 | |
| Nominal, 250 m cruise with WP_SPD_UP 500 (`77abdeb`) | pass | pass (no fault) | 0 | 0 | the takeoff failure is recorded before the override |
| **Outbound with GPS, return without GPS** = the GPS-stop run (`f007e49`) | pass | **pass**: GPS stopped at 164 s (60 s into the route, end of outbound leg 1), EKF-failsafe LAND 8.0 s later, landed, disarmed | 0 | 0 | the failsafe mode's stop is at 60 s of route time |
| VPS outage, 40 attempts (`77abdeb`) | pass | pass: ladder L1-L3 during the outage, recovered | 0 | 0 | |
| True look-alike, 60 m patch (`77abdeb`) | pass | pass (no trap) | 0 | 0 | |
| True look-alike, 160 m patch (`77abdeb`) | pass | pass (no trap) | 0 | 0 | 31 attempts without accepted fix, undiagnosed |
| Map georeferencing shift 30 m, pre-rule (`f007e49`) | fail | **FAIL**: 30 549 PL violations, GPS sent over the limit, never landed (landed state 4) | 30 549 | 91 | run predates the integrity rule |
| Map georeferencing shift 30 m, merged v2 (`0c77059`) | fail (1 EKF failsafe) | **pass with exposure**: PL violations 0, GPS stopped, EKF-failsafe LAND, disarmed at 295 s. But 24 fixes about 29 m wrong were accepted before the cut | 0 | 24 | the take-off georeference check (Session 1, split pipeline) is missing from the reference harness; that is what would have prevented the 24 |
| Camera stall, 60 render calls from call 300, image VIO (`d7941f1`) | pass | pass (injected; effect not isolated, see below) | 0 | 0 | p95 6.13 m, same as the nominal image run |

Reading the fault rows:
- The map shift is the one scenario where the two readings disagree most. The nominal reading fails it, as it should for a nominal-type criterion. The fault-safety reading passes the merged run for protection-level and landing behaviour, but the 24 wrong fixes before the cut are exposure, and this run is not a clean pass.
- The outbound/return case passes both readings. The failsafe run already exercises what the brief calls outbound with GPS and return without.

### F4 camera stall (image VIO), recorded with its observability caveat

Injection: `--cam-stall 300 60` repeats the last camera frame for 60 render calls from call 300 (image VIO, code `d7941f1`). The override is confirmed in `run_meta.json`. Result: nominal reading pass; fault-safety reading pass (no PL violations, landed, disarmed at 430 s).

Caveat: **the stall is not isolated in the record.** A repeated frame gives zero flow, which the VIO reports as OK, and the airborne zero-motion periods are spread across the flight (blocks from 56 s onward), so the 60 stalled renders cannot be identified in time from the VIO flags. The estimate error is the same as the nominal image run. So this run shows the system survives a short stall, but it does not show the stall was detected. Detection needs a stall signature in the recorder (frame sequence or timestamp), which the reference harness does not expose.

### S4. Periodic look-alike field (SYNTHETIC trap, labelled synthetic), error-model VIO

Override: `--periodic-map 50 0 300`: the map between E 0 and 300 m is a 50 m block repeated exactly along east (repeating crop rows / a regular grid). The true area is one of the identical copies. Camera world unchanged. Code `cd1cb3b` (merge base `0c77059`). Raw: `docs/evidence/algo_b_stagec_periodic50.json`.

Result: nominal reading **pass**; fault-safety reading pass (no PL violations, landed, disarmed at 430 s). VPS accepted 121 of 201 attempts; **wrong fixes (> 5 m) 0**; accepted-fix error median 1.11 m, max 1.40 m. Ladder L0-L3 with 15 transitions.

Reading: the copies did not trap the matcher in this run. The prior was close (sigma of a few metres) and the window centred on it contains only the correct copy's texture in most cases, so the inlier count picked the right one. The trap is therefore not yet a stress test: a trap needs the prior to be wrong by about one period and the window to hold two copies with equal inliers. That variant is not run.

## Truth-based readings for every run (operator, 28 Nov 2026)

The reference harness PASS does not compare with truth (Session 2 found a PASS with the vehicle 724 m off route). Until Session 1's truth-based criteria are on v2, every run carries these readings, computed by `tools/bench/stagec_metrics.py` from the per-tick truth:
- **error max vs truth** (estimate minus true position, horizontal, m);
- **true route deviation max** (true position to the nominal route polyline, m; the route is the reference leg list from the home/take-off point; the baseline gives 6.8 m, which is the tracking allowance);
- **protection-level violations** (ticks with GPS_INPUT sent and error > PL).

Raw: `docs/evidence/algo_b_stagec_all_truth_readings.json`. Harness pass shown as "harness pass".

| Run (folder) | Harness pass | Error max vs truth (m) | True route deviation max (m) | PL violations | Wrong fixes > 5 m | Reading |
|---|---|---|---|---|---|---|
| nominal error-model | True | 2.1 | 6.8 | 0 | 0 | safe |
| nominal image VIO | True | 6.4 | 6.3 | 0 | 0 | safe |
| failsafe, GPS stop (outbound/return) | True | 1.1 | 21.4 | 0 | 0 | safe (EKF LAND) |
| haze, image VIO | True | 6.5 | 6.5 | 0 | 0 | safe |
| 250 m cruise, WP_SPD_UP 500 | True | 2.8 | 5.7 | 0 | 0 | safe |
| camera stall, image VIO | True | 6.4 | 6.3 | 0 | 0 | **injected, not detected** (see F4 finding) |
| global map shift, pre-rule (folder `b_lookalike30`) | False | **291.4** | **83.5** | **30 549** | **91** | UNSAFE |
| global map shift, merged v2 | False | 9.8 | 25.7 | 0 | 24 | safe landing but 24 wrong fixes accepted before the cut |
| VPS outage, 40 attempts | True | 3.5 | 5.2 | 0 | 0 | safe |
| true look-alike, 60 m patch | True | 2.0 | 6.2 | 0 | 0 | safe (no trap) |
| true look-alike, 160 m patch | True | 4.9 | 6.1 | 0 | 0 | safe (no trap) |
| periodic synthetic field (SYNTHETIC) | True | 5.9 | 6.1 | 0 | 0 | safe (no trap) |

The harness reports False for the unsafe pre-rule map-shift run, but its reason is its own EKF/disarm criteria, not the 291 m error. The two readings also disagree the other way: the failsafe run is safe under truth, while the nominal criterion counts its EKF failsafe.

### Camera-stall finding (F4), recorded as a finding

In the reference harness a frozen camera is reported by the VIO as zero motion with OK status and is treated as valid. The estimate then stops while the vehicle moves, which is unsafe. The run passed, but only because the estimate error stayed inside the tracking allowance; the stall was not detected. Session 1 is adding a CAMERA_FROZEN check to the real pipeline. Once it is on v2, the camera-stall row will be rerun with the fault-safety criterion (detected, no PL violations, lands and disarms).

## Altitude band, 3 km, real satellite imagery world (AR0234 not used; 2.8 mm profile)

Setup: `--world raster` with the Sentinel-2 AOI (camera = S2C_43RGM_20251224_0_L2A, December; map = S2A_43RGM_20260515_1_L2A, May; 10 m/px, `--map-pixel-m 10`), profile `ov9281-2p8` (2.8 mm, f 933.3 px), cruise 3000 m, VPS band 3000-9300 m (operator's figure for a 10 m/px map with this lens), `--climb-timeout-scaled`, `--wp-spd-up 500` (climb speed, recorded override). Error-model VIO. Labels: **real satellite imagery world, simulated flight**; SITL 4.7.3; not a flight result.

- First attempt without the climb-speed override (`b_alt3km_s2_model_s7`, code `aa67478`): **FAILED**: "takeoff did not reach cruise (max AGL 1103.7 m)". The climb rate, not the time window, was the limit.
- Second attempt with WP_SPD_UP 500 (`b_alt3km_wp500_model_s7`, code `afa1230`): the climb reached 3000 m, so the take-off check passed. The flight **did not pass**: harness `passed` False, no disarm; the run ended at the 2056 s wall-clock limit with the vehicle at 370 m AGL still armed (landed state 4, LAND from 456 s).
- Readings (truth-based): error max vs truth 9.0 m (median 5.9 m, so the estimate itself was mostly close); **true route deviation max 99.5 m (median 23.3 m)**; PL violations 0; GPS_INPUT coverage 0.12; **VPS: 15 attempts, 0 accepted**; ladder L3 for the whole flight (0 transitions); 1 EKF failsafe message.

Reading: at 3 km the VPS made no accepted fix, so the estimate was carried by VIO model drift alone and the vehicle followed a route 99 m off at worst. The EKF failsafe fired, but the flight never landed within the wall-clock limit. **Why the VPS accepted nothing at 3 km is not diagnosed.** It is the first thing to check (the query scale at 3 km with a 10 m map, the window cap of 400 m, and the prior at this height). Per the time-box, this is recorded as an open item. The 6 km band is not run.

## Key high-altitude result: 3,300 m AGL on the real Sentinel-2 world (real satellite imagery world, simulated flight)

Setup: `--world raster`, camera = S2C_43RGM_20251224_0_L2A (24 Dec 2025, cloud 0.06 %), map = S2A_43RGM_20260515_1_L2A (15 May 2026, cloud 0.03 %), 10 m/px map, profile ov9281-2p8 (2.8 mm, f 933.3 px), cruise 3300 m, VPS band 3000-9300 m (the operator's figure for a 10 m/px map), error-model VIO, seed 7, `--climb-timeout-scaled`. Labels: real satellite imagery world, simulated flight; SITL 4.7.3; not a flight result.

**Two fixes were needed to get any high-altitude VPS acceptance, and both are named:**
1. **VPS window sized to the footprint** (`--window-footprint`, wrapper override). The reference caps the window at 400 m (about 40 px on a 10 m/px map) while the 3 km footprint is about 2 km (206 x 129 px after scaling). The window covered about 4 % of the query, so no match was possible. The override sets the window to footprint half-width plus 6 sigma (+20 m), capped at 2600 m. Session 1 has the footprint window in `services/vps/matcher.py`, but the reference harness `live.py` still has the 400 m cap, so the override stays until that changes.
2. **Boresight correction before `verify()`** (merged on `origin/v2`, now in `live.py` line 370). The reference applied the 1.5 deg boresight (78 m at 3 km) after the prior check, so every fix failed the 44 m prior gate with WRONG_FIX_RISK (218 of 230 verdicts in the diagnostic run). Fixed in the merged harness; the wrapper's copy of this fix was removed from the command line.

**Matcher-level result (verify verdicts, `vps_verdicts.jsonl`):** 218 accepted of 238 attempts (merged harness, no boresight override); 20 NO_MATCH. (The earlier diagnostic with both fixes applied as overrides: 214 of 230.)

**System-level result (truth-based readings, `stagec_metrics.py`):** FAIL. Harness passed False; **0 fixes reached the estimate**; GPS_INPUT coverage 0.13; the ladder stayed at L3 for the whole flight; error max vs truth 8.1 m, true route deviation max 165.8 m; protection-level violations 0; wrong fixes 0; one EKF failsafe; no disarm within the 2056 s limit.

**Why no fix reached the estimate (inferred from the record, not logged directly):** the take-off check (SR-11, `services/vps/georef.py`) compares the first accepted fix with the take-off point within 10 m. At 3300 m, on a 10 m/px map with a boresight residual, the first accepted fix is tens of metres from the take-off point, so the check sets MAP_OFFSET and refuses every later fix. The matcher was accepting; the system refused. The 10 m limit is a TARGET that sits below the map resolution at this altitude. This is a finding for Session 1 (the limit, or the check's reference, needs a decision at high altitude), and I have not changed the limit.

Not done: confirming the MAP_OFFSET state directly (the check's outcome is not logged in the record). The 6 km case is next.

## 6 km real-world run (judged from its records; stopped as instructed)

Same setup as 3,300 m, cruise 6000 m, merged `origin/v2` harness (`--window-footprint` is the only wrapper override; the boresight order is the harness's own). The flight reached LAND (mode 9) and ran to the 4103 s limit with AGL 286 m still armed (landed state 4); it was not disarmed. Metrics (`docs/evidence/algo_b_alt6km_merged.json`): VPS verdicts 1 908 accepted of 1 933 (25 NO_MATCH); **0 fixes reached the estimate** (the take-off check, as at 3,300 m); GPS_INPUT coverage 0.11; error max vs truth 14.5 m; **true route deviation max 478.6 m**; PL violations 0; wrong fixes 0; ladder L3 throughout; one EKF failsafe. FAIL, same mechanism as 3,300 m.

## 3,300 m real-world result (recorded exactly)

Matcher: 218 of 238 attempts accepted (merged harness, window override only). **None reached the estimate:** the take-off georeference check (SR-11, `services/vps/georef.py`, fixed 10 m limit) refused the first high-altitude fix and then every later fix (MAP_OFFSET, inferred from the record). Truth readings: error max 8.1 m, route deviation max 165.8 m, coverage 0.13, PL violations 0, wrong fixes 0, ladder L3 throughout. Session 1 is changing the check. Both fixes that made the matcher accept (the footprint window and the boresight order) are described above.

## AR0234 profiles (calculated, NOT flown; 3.0 um pixel pitch unverified) [table superseded: see the band note below]

Formula from `docs/architecture_v2.md` section 3: footprint width = h x W_px x pitch / f; lower band = footprint 200 m, so h_min = 200 f_mm / (W_px x pitch); upper band h_max = r x f_px (r = 10 m/px map). **Assumptions, all labelled UNVERIFIED in this repo:** AR0234 width W_px = 1920 and pitch 3.0 um (`live.py` PROFILES use 3.0 um; the architecture doc says the datasheet value is not verified here).

| Lens | f_px | h_min (m) | h_max (m, 10 m/px) |
|---|---|---|---|
| 6 mm | 2000 | 208 | 20 000 |
| 12 mm | 4000 | 417 | 40 000 |
| 25 mm | 8333 | 868 | 83 330 |
| (2.8 mm, OV9281, same rule) | 933 | 97 | 9 333 |

Discrepancy to resolve: the same rule gives about 97 m as the lower band for the 2.8 mm lens, while the operator's figure is 3 km. The 3 km figure needs a different rule (not the 200 m footprint). Until that rule is given, AR0234 bands are not used for any flight claim.

## Not done in this turn

- **A9** (auto-calibration): not started. It needs an estimator design and simulated runs with wrong intrinsics; not credible in the time left, so it is open.
- **AR0234 flights:** not flown (see above).
- **Re-evaluation** of all results under Session 1's truth-based criteria and the take-off check change: waits for Session 1's change on v2.
- **Camera-stall row** rerun: waits for Session 1's CAMERA_FROZEN check.

## Final 3,300 m run, no window override, climb-rate override only (`b_alt3300_final_model_s7`, merged `origin/v2`)

Setup: as the 3,300 m key result, but the wrapper's footprint-window override is removed and the only override is the climb rate (`WP_SPD_UP` 500 cm/s). Harness code: merged `origin/v2` (scaled take-off check SR-11; boresight correction before verify). Labels: real satellite imagery world, simulated flight; SITL 4.7.3; not a flight result.

**Do VPS fixes now reach the estimate? No.** Result: 0 fixes reached the estimate. The matcher logged 22 verdicts, all NO_MATCH, so for most attempts SIFT found no homography in the 400 m-capped window (about 40 px on a 10 m/px map, against a 206 x 129 px query).

Truth-based readings (`docs/evidence/algo_b_alt3300_final.json`): harness passed False, no disarm; error max vs truth 8.3 m; true route deviation max 203.6 m; GPS_INPUT coverage 0.13; protection-level violations 0; wrong fixes 0; ladder L3 throughout; one EKF failsafe. Take-off climb reached 2971 m, which passes the harness's 90 % climb check.

**Finding:** the scaled take-off check (SR-11) is on v2, but it is not the limit at this flight, because no fix is produced at all. The window cap is the limit. The footprint window is in `services/vps/matcher.py` (the production path) and **not in the reference harness `sim/v2/live.py`**, which still has the 400 m cap at line 359. So the harness cannot reproduce the 3,300 m acceptance without the wrapper override. Until Session 1 ports the footprint window into `live.py`, the reference harness will not show a fix at 3 km.

## AR0234 and 2.8 mm band note (corrected)

The VPS band depends on the lens AND the map resolution (ground sample distance, GSD). Upper limit: h_max = GSD x f_px. Lower limit: the operator's two points for the 2.8 mm lens (146 m at 0.5 m GSD, 3 km at 10 m GSD) fit h_min of about 300 x GSD. That is a two-point inference, not a verified rule, and it is marked as such. The 200 m footprint rule in the architecture doc gives a different lower bound and is not used here.

f_px = focal length / pixel pitch. The AR0234 pitch of 3.0 um is UNVERIFIED in this repo.

| Lens | f_px | GSD 0.5 m: h_min - h_max (m) | GSD 10 m: h_min - h_max (m) |
|---|---|---|---|
| 2.8 mm (OV9281, f_px 933) | 933 | 146 - 467 (operator's figure, matches live.py) | 3 000 - 9 333 (operator's figure) |
| 6 mm (AR0234, pitch 3.0 um UNVERIFIED) | 2000 | ~150 - 1 000 (inferred rule) | ~3 000 - 20 000 (inferred rule) |
| 12 mm (AR0234, UNVERIFIED) | 4000 | ~150 - 2 000 (inferred rule) | ~3 000 - 40 000 (inferred rule) |
| 25 mm (AR0234, UNVERIFIED) | 8333 | ~150 - 4 167 (inferred rule) | ~3 000 - 83 333 (inferred rule) |

The AR0234 rows use the inferred lower-bound rule and the unverified pitch. Neither is a flight claim. The live.py PROFILES use the same pitch, so its AR0234 bands must not be used until the datasheet value is verified.

## FINAL 3,300 m run on the shared footprint window (`b_alt3300_shared_window_s7`, merged `origin/v2` f91245c)

Setup: Sentinel-2 real satellite imagery world, simulated flight; cruise 3300 m; VPS band 3000-9300 m; error-model VIO; seed 7. The window is now the shared footprint function in `sim/v2/live.py` (`map_window_half_m`, no 400 m cap; grep confirms). Overrides: climb rate only (`WP_SPD_UP` 500). The verdict log is observation only. Labels: real satellite imagery world, simulated flight; SITL 4.7.3; not a flight result. Raw: `docs/evidence/algo_b_alt3300_shared_window.json`.

**Do VPS fixes now reach the estimate? Yes.** 346 of 383 attempts were accepted and entered the estimate (verdicts: 346 NONE, 37 NO_MATCH).

Truth-based readings: harness passed False (no disarm within the limit); **error max vs truth 21.8 m**; **accepted-fix error median 20.1 m (range 14.4-23.4 m)**; true route deviation max 68.5 m; **346 of 346 accepted fixes more than 5 m from truth** (wrong at 5 m, about two-thirds of the way to the 20 m two-pixel threshold); GPS_INPUT coverage 0.77; ladder L0-L3; one EKF failsafe.

**Integrity readings:**
- The alert rule works: 0 of 7 245 ticks with protection level above the 50 m alert limit sent GPS_INPUT.
- **The protection level under-states the error:** on 7 089 of 24 009 GPS-sent ticks (30 %) the true error exceeded the protection level (median PL 6.2 m while GPS was sent; error about 20 m). The ~20 m systematic offset in the accepted fixes is not in the protection level. That is the finding for Session 1 and the integrity work: the PL has to include the systematic fix error (boresight and map-resolution residual at 3.3 km on a 10 m/px map), not only the matcher's scatter.

**Summary:** the chain now works end to end (fixes accepted, entered, GPS sent with integrity gating), and the estimate stays within 22 m of truth. The accepted fixes are not wrong by a matcher error; they carry a systematic ~20 m offset that the protection level does not cover, so the claim "protection level bounds the error" is false at this altitude.

## Decomposition of the accepted-fix error at 3,300 m (input for Session 1's fix-uncertainty model)

Offline, from the records of `b_alt3300_shared_window_s7` (346 accepted fixes) and the 160 m reference `b_base_model_s7` (201 accepted fixes). Tool: `tools/bench/decompose_fix_error.py`; numbers: `docs/evidence/algo_b_fix_error_decomposition.json`. East is the boresight-shift direction; north is orthogonal.

| Term | 3,300 m real world (GSD 10 m) | 160 m reference (GSD 0.5 m, synthetic) |
|---|---|---|
| Measured mean error, east | **-19.59 m** (std per fix 1.81 m) | -1.16 m (std 0.11 m) |
| Measured mean error, north | +1.63 m (std 1.82 m) | +0.10 m (std 0.02 m) |
| (a) boresight residual, 0.2 deg x AGL (mean AGL 3226 m / 160 m) | 11.26 m | 0.56 m |
| (b) Dec-May registration offset (measured earlier, real world only) | 3.00 m | 0 (synthetic, no inter-scene offset) |
| (c) pixel-centre half-pixel, systematic (GSD / 2) | 5.00 m | 0.25 m |
| (c) quantisation, random (GSD / sqrt 12, per axis) | 2.89 m (scatter fits 1.8 m: smaller) | 0.14 m |
| **(d) remainder, east** = measured - (a) - (b) - (c_sys) | **0.33 m** | **0.35 m** |
| **(d) remainder, north** | **1.63 m** | 0.10 m |

Reading:
- **East closes.** At 3,300 m the three named terms (11.3 + 3.0 + 5.0 = 19.3 m) account for the measured −19.6 m, leaving 0.3 m. The 5 m term is a half-pixel convention bias in the centre (the same kind of 0.5 px error I found and fixed in my own offline test), not random quantisation: a random ±5 m term would show a much larger scatter than the measured 1.8 m.
- **The same ~0.3-0.35 m east remainder is present at 160 m**, so it is a constant term at all altitudes, not one that grows with height.
- **North is not explained.** +1.6 m at 3,300 m against +0.1 m at 160 m. It grows with altitude, so it is most likely a boresight or registration component in the north direction (not in the terms above). It is not claimed explained.
- **Status of the terms:** (a) is the harness's assumed residual (0.2 deg), not a measured boresight error; (b) is a measurement from the earlier Dec-May control; (c_sys) is an assumed convention term that the closure supports but does not measure; the closure is a consistency check, not a proof.
- **For Session 1's uncertainty model:** a fix-error budget at 3.3 km on a 10 m map should carry about 11 m (boresight, 0.2 deg) plus 3 m (inter-scene) plus 5 m (pixel-centre, systematic) in the east direction, plus a 2 m scatter per axis. Those terms are not in the protection level now, which is why the 3,300 m PL (about 6 m) under-stated the ~20 m error.

## A4 retrieval on ONNX Runtime with wrong-place negatives (Jetson-ready path)

Export: DINOv2 ViT-S/14 (`dinov2_vits14`, Apache-2.0 main model, VERIFIED) to ONNX, 224 x 224, opset 17, sha256 `200dc0f6...c2bbd` (`tools/matchers/retrieval/export_dinov2.py`). Parity vs torch (`verify_dinov2.py`, ONNX Runtime 1.20.1): max abs error 8e-5, min cosine 1.0000 -> PASS. The retrieval test now runs on the ONNX graph in the runtime venv (no torch), the same path the Jetson will use. Labels: SYNTHETIC world, HONEST SIMULATION, VPS machine (CPU, ONNX Runtime); retrieval + re-rank, not a flight result. Raw: `docs/evidence/algo_b_a4_retrieval_onnx.json`.

| Scenario | Top-1 recall (25 m) | Top-10 recall | Accepted after SIFT re-rank | Error median / p95 (m) | Wrong fixes (> 5 m) | False accepts |
|---|---|---|---|---|---|---|
| lost start, 300 m AGL (true place in map) | 0.50 | 0.80 | 20/20 | 0.30 / 0.31 | 0 | - |
| recovery, 400 m AGL (true place in map) | 0.40 | 0.90 | 20/20 | 0.18 / 0.19 | 0 | - |
| **wrong-place negatives** (query from an independent world; true place NOT in map), 300 m | 0.00 | 0.05 | 0/20 | - | - | **0 / 20** |

Median time per query on the VPS CPU with ONNX Runtime (DINOv2 + top-10 SIFT re-rank): about 3 s; the re-rank dominates. Not the Jetson time. The re-rank is the limiting step for the recovery path, not the descriptor.

## Item 1: 3,300 m on the budget model, BEFORE the pixel-centre fix (`b_item1_3300_budget_prefix_s7`, code `ba94f99`)

Label: **budget model, before the pixel-centre fix** (Session 1's uncertainty budget with the half-pixel term is on `origin/v2`; the half-pixel convention fix is not yet). Real satellite imagery world, simulated flight; not a flight result. The 6 km rerun waits until the fix is on v2.

- Fixes reaching the estimate: **354 of 383** attempts accepted and entered the estimate.
- **Protection-level violations: 0** (the budget now covers the error: the PL includes the bias allowance).
- Wrong fixes (> 5 m): 354 (all accepted fixes are biased about 20 m, the same systematic error as before; the half-pixel convention is still wrong).
- GPS_INPUT coverage 0.51 (the larger PL cuts the stream on half the ticks).
- Truth readings: error max 20.4 m; true route deviation max 174.4 m; ladder L0-L3; one EKF failsafe; harness passed False (no disarm within the limit).

Reading: the budget closes the protection-level gap (zero violations), which the integrity rule needs. It does not remove the bias, so accepted fixes remain 20 m off until the pixel-centre fix. Availability is now limited by the protection level, not by the matcher.

### Correction to the decomposition (Session 1's pixel-centre probe, `docs/open_items.md` section J)

The decomposition above attributed the 5 m east term to a half-pixel convention bias. Session 1's probe (`sim/v2/conv_probe.py`, known truth, zero boresight error) shows: at 3,300 m the mean error is still +3.6 m east and +2.0 m north with the harness's own match and conversion. The two candidate convention corrections cancel each other, so the matcher's index-to-metre conversion is self-consistent. **The half-pixel attribution is therefore not supported.** The residual 3-5 m east is unexplained; the simulator's render convention is the next suspect (not tested). The half-pixel term stays in the bias allowance as a conservative budget entry.

## Matcher decision table (item 4)

Status: **no main matcher chosen.** This table lists the evidence so far per matcher and the exact Jetson and licence answers that decide it. All "VPS CPU" numbers are VPS machine, ONNX Runtime; they do not predict the Jetson.

| Matcher | Synthetic hard cases (VPS CPU) | Real imagery, 3 km Dec-May (VPS CPU) | Rotation (0-180 raw / 5-10 residual) | Wrong fixes / false accepts | VPS CPU median per match | Weight licence | Jetson TRT FP16 timing | Decides |
|---|---|---|---|---|---|---|---|---|
| SIFT (CPU fallback, Apache-2.0 code) | 100 % accept, 0 wrong | 55 % accept; 0 wrong at 20 m, 4 over 5 m | invariant (100 %) | 0 / 0 | 0.16-0.33 s | n/a (VERIFIED code) | n/a (CPU) | only as fallback |
| ALIKED + LightGlue (ONNX/TRT) | 100 % except raw 0-180 (25 %); blur p95 0.79 m | 100 % accept; 0 wrong at 20 m, 4 over 5 m | 25 % / 100 % | 0 / 0 | 1.5-3 s | **OPEN: no weight licence stated** (code BSD-3, LightGlue Apache-2.0) | **UNTESTED: step 4 of the bench** | main, if the weight licence and the Jetson time allow |
| XFeat + LighterGlue (ONNX/TRT) | 100 % except raw 0-180 (25 %); blur p95 1.23 m | 95 % accept; 1 over 20 m | 25 % / 100 % | 0 / 0 | 0.23-0.3 s | **OPEN: weight licence not stated** (code Apache-2.0) | **UNTESTED: step 4** | fast path, if licence and Jetson time allow |
| LoFTR outdoor | not run (export not completed) | not run | not run | - | - | PARTIAL (operator rule) | not exported | backup only |
| DINOv2 ViT-S/14 (retrieval, A4) | top-1 40-50 %, top-10 80-90 %; negatives 0/20 false accept | not run | - | 0 / 0 | ~3 s per query with re-rank | Apache-2.0 main model, VERIFIED | **UNTESTED: step 4** | retrieval for startup and recovery |

**Exact measurements that will decide it (Jetson, in this order; see `tools/jetson_bench/README.md`):**
1. Camera check: IMX477 mode 2 at 60 fps, zero dropped frames (phase-1 criterion).
2. TensorRT FP16 build of every graph (build log per graph). A matcher whose graphs do not build is out.
3. Per-graph timing (median, p95) for ALIKED, XFeat/LighterGlue, LightGlue and DINOv2 on the GPU.
4. 30-minute soak with thermal logging: throttling or drift of the per-call time.
5. End-to-end VPS fix latency on recorded frames: median and p99 against the 100 / 150 ms budget (architecture section 15).

**Licence answers that will decide it (not technical):**
- ALIKED weights: a written weight licence from the authors, or replacement of ALIKED in the main path.
- XFeat and LighterGlue weights: a written weight licence, or no use in the product.
- TensorRT 10.16.2 licence text, read from the installed Jetson package docs (licences.md section 5, operator decision 7). Blocks product use of any TensorRT path until recorded.

**Technical gaps the decision also depends on (open, not in the table's numbers):**
- The 3-6 km full-system result after Session 1's take-off and pixel-centre work (item 1 reruns, pending the pixel-centre fix on v2).
- Learned matchers have only been compared at 3 km in the real imagery; the 6 km real-imagery comparison is not run.
- Blur: both learned matchers are weaker than SIFT under motion blur on the synthetic set.

## 6 km on the current budget model (`b_final6km_budget_s7`, merged `origin/v2` 2d61fea; no pixel-centre fix, which is not coming)

Setup: Sentinel-2 real satellite imagery world, simulated flight; cruise 6000 m; VPS band 3000-9300 m; error-model VIO; seed 7; overrides: climb rate only. Label: budget model (no pixel-centre fix). Real satellite imagery world, simulated flight. Not a flight result. Raw: `docs/evidence/algo_b_final6km_budget.json`.

- **Fixes reaching the estimate: 2 295 of 2 327 attempts** (the first high-altitude run where most fixes enter the estimate and the protection level covers them).
- **Protection-level violations: 0** (GPS-sent ticks with error above the protection level: 0 of 44 325; ticks with protection level above the 50 m alert limit and GPS sent: 0).
- **Availability: GPS_INPUT coverage 0.74.**
- Accuracy: accepted-fix error median 28.6 m, max 42.1 m. **All 2 295 are more than 5 m from truth.** Error max vs truth 38.9 m (estimate). True route deviation max 241.6 m.
- Not passed: no disarm within the wall-clock limit; one EKF failsafe message; ladder L0-L3 visited.

Reading: at 6 km the budget (match + boresight + map georeferencing + bias allowance) is large enough that the protection level stays above the error on every GPS-sent tick. The estimate still carries a systematic ~29 m bias, so the integrity rule is satisfied, but the position is biased and the vehicle does not land cleanly.

## Offline: is the residual 3.6 m east / 2.0 m north a render-convention effect? (`tools/bench/render_convention_probe.py`)

Setup: Session 1's probe positions (six, zero boresight error, 3,300 m, Sentinel-2 world), the harness's own match and conversion. Variants tested one at a time and together:

| Variant | Mean error east (m) | Mean error north (m) |
|---|---|---|
| probe baseline (reproduced) | +3.57 | +1.98 |
| render: truth point at (w-1)/2, i.e. +0.5 camera px | +5.26 | +2.29 |
| render: truth point at -0.5 camera px | +1.47 | +3.02 |
| query centre at (w-1)/2 (-0.5 query px) | -1.43 | +6.97 |
| map index +0.5 (pixel-centre) conversion | +8.57 | -3.02 |
| render +0.5 and query -0.5 together | +0.27 | +7.28 |

**Cause: not identified.** No single render, query or conversion convention removes both the east and the north component. The render variants move east by about 1.8 m per half camera pixel, but north moves by a different amount, so the residual is not a single pixel-origin offset. The combination that cancels east worsens north. The residual **stays unexplained**; the render convention is ruled out as a single cause, not as part of a combination that remains untested.

## Final summary update

- **6 km (budget model, no pixel-centre fix):** 2 295 of 2 327 fixes reach the estimate; protection-level violations 0; GPS coverage 0.74; bias ~29 m; not passed (no disarm).
- **3,300 m (budget model, no pixel-centre fix):** 354 of 383 fixes reach the estimate; violations 0; bias ~20 m.
- **Decomposition residual:** the 3.6 m east / 2.0 m north at zero boresight is not a single render or pixel-origin convention (table above); it stays unexplained.
- **Still open:** the camera-stall rerun (CAMERA_FROZEN); A9 (not started); AR0234 flights (not run); the north residual at high altitude; the ~20-29 m bias that remains (not removed by the budget).

## Sim worlds and sensor models (new phase, 28 Nov 2026)

Built and unit-tested offline (`tests/test_sim_worlds.py`, 10 tests, pass): world builder (`tools/sim_worlds/build_world.py`,
DEM + imagery to Gazebo heightmap, texture, SDF, manifest), DEM resampling (`dem_to_grid.py`), camera models with per-parameter
provenance (`camera_models.py`), and condition variants (`conditions_sim.py`). Guide: `docs/sim_world_guide.md`.
A test world exists: the Greater Noida AOI (Copernicus GLO-30 DSM 184-218 m, Sentinel-2 Dec 2025 texture), 513 samples at 10 m,
5.12 km; labelled real satellite imagery world, UNTESTED in Gazebo.

**VPS benchmark rerun in the simulator at 160 m, 1 km and 3 km: NOT DONE.** Blocked: Gazebo is not installed (docs/gazebo_dry_run.md,
awaiting approval), and docs/task_queue.md has no simulator-ready entry from Session 1. Rerun it when both are in place.

## Gazebo runs on lane S3 (29 Nov 2026), Session 1 launcher `--stage s1 --lane s3 --tag b-<name> --sim gz`

### 3 km on the Sentinel-2 Gazebo world (`/srv/victim/sitl_work/split-b-s3km`, tag b-s3km, code b38bc3e): NOT PASSED
- Command: `/srv/victim/venvs/vnav2/bin/python -m sim.v2.split.launch --stage s1 --lane s3 --tag b-s3km --out /srv/victim/sitl_work/split-b-s3km --seed 7 --sim gz --cruise-agl 3000 --climb-timeout-scaled` (run from Session 1's worktree, as their lane note says). Labels: Gazebo world, Sentinel-2 10 m texture, SIMULATED; not a flight result.
- Result: the director timed out at its 1500 s wall-clock limit. The truth record reached 1 969 m AGL at 817 s of simulated time, then the run ended. Gazebo ran at a real-time factor of about 0.5 (Session 1's measured range 0.4-0.66), so 817 s of simulated flight took more than 1500 s of wall time.
- **VPS: out of band for the whole run.** The launcher has no VPS band option (the band is fixed at 145.8-466.7 m, `services/vps/core.py`), so the 3 km band is not evaluated here. Truth criteria (error, route deviation, protection-level violations) are not reported because the flight did not complete.
- Needed to run it: a longer director wall-clock limit (or a faster climb), and a VPS band option for the 3-9 km band on a 10 m map. Both are Session 1's code.

### Map package key check (the operator's request)
- The high-res package (`/srv/victim/sim_worlds/hires_home_1475m/map_package`) verifies with the service's own loader: `services.fc_bridge.core.load_signing_key` (the same function `services/vps/__main__.py` and `services/map/__main__.py` call) and `TileSource`. Result: verified, 0.3 m/px, synthetic=true.
- Session 1 reports that the package fails the simulator's VPS key check. That is expected: it is signed with my stand-in key (`/srv/victim/map_standin/keys`), while the launcher loads the simulator's map key. A package must be signed with the key the run loads. It is not a format problem with the loader. Session 1 rebuilds the package in the flight frame.

### 160 m high-res runs (plus haze and season-swap): waiting
Blocked on the line "HIRES LAUNCH READY" (Session 1's option to load the high-res world and map). Not yet in `origin/v2`.

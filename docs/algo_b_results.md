# Session 3 (ALGORITHMS B + BENCHMARK) results

## Operating rules recorded for this session

- **Tag rule (from the operator, 28 Nov 2026):** every message meant for this session starts with `[S3-ALGO-B]`. A message without that tag is not acted on; the reply is only "Not for S3-ALGO-B".
- **Edit scope (clarified 28 Nov 2026):** may add new files and edit algorithm-core files in `services/vps/` and `services/map/` (matcher backends, retrieval, map pyramid, and their tests).
- **Must not edit:** any `services/*/__main__.py` runner, the body of the `services/vps` runner, `services/common/`, `services/fc_bridge/`, `deploy/`, `sim/v2/split/`, `sim/v2/live.py`. These belong to Session 1 (integration).
- Branch `algo-b` only. Ports 5840-5879 and units `vnav-b-*`. At most one SITL flight at a time. Session 2's branch `algo-a` is not touched.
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

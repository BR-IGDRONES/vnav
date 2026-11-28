# Jetson bench kit (Session 3, algo-b) — UNTESTED until run on the Jetson

Every script here is UNTESTED: none has run on the Jetson Orin Nano. Each writes its own JSON with labels, and every
number from this kit is a Jetson number only when it comes from one of these runs. Nothing here changes camera settings,
flight parameters or the FC.

## Order to run (Jetson, JetPack 7.2.1, TensorRT 10.16.2 pinned; licence PENDING, see docs/licences.md)
1. **Licence first:** read the TensorRT licence from the installed package docs (licences.md section 5, operator decision 7).
   Nothing below is product evidence until that is recorded.
2. **Camera check** (`camera_check.py --device /dev/video0 --seconds 60 --gst --out camera_check.json`).
   Decides: IMX477 mode 2 at 60 fps with zero dropped frames (phase-1 criterion). Exposure is read back only; the units
   question stays open (docs/exposure_units.md).
3. **Build engines** (`sh build_engines.sh MODEL_DIR ENGINE_DIR`): copy the ONNX graphs and their .data files from the VPS
   model directory. Decides: which graphs build in FP16 at all. A build failure for a matcher removes it from the choice.
4. **Graph timing** (`trt_graph_timing.py --engine-dir ENGINE_DIR --out trt_timing.json`): per-graph median and p95 for
   ALIKED, XFeat, LightGlue, LighterGlue and DINOv2. Decides: the per-matcher GPU time that enters the decision table.
5. **Soak with thermal logging** (`soak_thermal.py --minutes 30 --out soak.jsonl`) while the matcher runs in a second shell
   (e.g. `trt_graph_timing.py --n 100000`, stopped by its own timer). Decides: whether the GPU throttles within 30 min
   (thermal_zone temperatures and clock from tegrastats) and whether the per-call time drifts.
6. **End-to-end latency** (`e2e_latency.py --engine-dir ... --frames FRAMES --window WIN.png --out e2e.json`) on frames
   recorded by step 2. Decides: whether the VPS fix path fits the 100 ms typical / 150 ms p99 budget (architecture section 15).

## What decides the main matcher (see docs/algo_b_results.md, "Matcher decision table")
Requires all of: steps 2-6 on the Jetson; the real-imagery acceptance and error table (done, VPS machine); the hard-case
table (done, VPS machine); the 3-6 km full-system runs after Session 1's take-off/pixel fixes; and the licence answers for
ALIKED and XFeat weights (open product decisions, docs/licences.md section 9). The VPS CPU timings do NOT predict the Jetson.

## Not in this kit (yet)
- A TensorRT engine for LoFTR (not exported; open).
- The OV9281 / AR0234 camera profile on the real camera (needs the calibration and the decision on the lens).

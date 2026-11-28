#!/bin/sh
# UNTESTED (Jetson only). Build FP16 TensorRT engines from the exported ONNX graphs (same fixed shapes as the VPS).
# Usage: sh build_trt_engines.sh <model_dir>   (the LightGlue .data file must sit next to its .onnx)
set -e
MODEL_DIR="${1:?model dir}"
for f in aliked_dense_256x320 aliked_desc_256x320_k1024 aliked_dense_512x512 aliked_desc_512x512_k1024 lightglue_aliked_k1024; do
  trtexec --onnx="$MODEL_DIR/$f.onnx" --fp16 --saveEngine="$MODEL_DIR/$f.fp16.engine"
done

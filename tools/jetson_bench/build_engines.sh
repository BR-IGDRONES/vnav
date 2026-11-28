#!/bin/sh
# UNTESTED (Jetson only). Build FP16 TensorRT engines for every graph in the matcher set (fixed shapes, same as the VPS).
# Usage: sh build_engines.sh MODEL_DIR ENGINE_DIR   (the LightGlue graphs need their .data files in MODEL_DIR)
set -e
M="$1"; E="$2"; mkdir -p "$E"
for g in aliked_dense_256x320 aliked_desc_256x320_k1024 aliked_dense_512x512 aliked_desc_512x512_k1024 \
         lightglue_aliked_k1024 xfeat_dense_256x320 xfeat_dense_512x512 lighterglue_xfeat_k1024 dinov2_vits14_224; do
  trtexec --onnx="$M/$g.onnx" --fp16 --saveEngine="$E/$g.fp16.engine" > "$E/$g.build.log" 2>&1
  echo "built $g"
done

"""TensorRT backend for ALIKED + LightGlue (Jetson). UNTESTED: no Jetson in this session. Written so the Jetson can build,
run and time it; every number from this path is pending the Jetson run (docs/jetson_handoff.md).

Same three graphs as services/vps/onnx_aliked.py, built to FP16 engines with trtexec (on the Jetson, TensorRT 10.x):
  trtexec --onnx=aliked_dense_256x320.onnx --fp16 --saveEngine=aliked_dense_256x320.fp16.engine
  (repeat for every .onnx in /srv/victim/models/vnav-matchers or the Jetson model directory; the LightGlue graph has an
   external .data file in the same directory, which trtexec reads when it is next to the .onnx)
The numpy keypoint selection, descriptor normalisation and match filtering are shared with the ONNX backend, so the only
difference between the two is the inference call. Engines are built per device (not portable across GPUs).

Runtime requirements on the Jetson: tensorrt python bindings (TensorRT 10.16.2 pinned in docs/licences.md is PENDING
licence verification), and cuda-python for device buffers. Neither is installed on the VPS, so the import is lazy.
"""
from __future__ import annotations

import os

import numpy as np

from services.vps.onnx_aliked import (MODEL_FILES, AlikedLightGlueOnnx, NUM_KP, QUERY_HW, WINDOW_HW)
from services.vps.backends import BackendUnavailable


class TrtSession:
    """Minimal session with the same run(None, feeds) call as onnxruntime.InferenceSession."""

    def __init__(self, engine_path: str):
        try:
            import tensorrt as trt
            from cuda import cudart
        except ImportError as e:                       # not on the VPS
            raise BackendUnavailable(f"TensorRT or cuda-python not available: {e}")
        if not os.path.isfile(engine_path):
            raise BackendUnavailable(f"engine not found: {engine_path}")
        self.trt = trt
        self.cudart = cudart
        logger = trt.Logger(trt.Logger.WARNING)
        with open(engine_path, "rb") as f, trt.Runtime(logger) as rt:
            self.engine = rt.deserialize_cuda_engine(f.read())
        if self.engine is None:
            raise BackendUnavailable(f"failed to deserialise {engine_path}")
        self.ctx = self.engine.create_execution_context()
        self.stream = cudart.cudaStreamCreate()[1]
        self.in_names = [self.engine.get_tensor_name(i) for i in range(self.engine.num_io_tensors)
                         if self.engine.get_tensor_mode(self.engine.get_tensor_name(i)) == trt.TensorIOMode.INPUT]
        self.out_names = [self.engine.get_tensor_name(i) for i in range(self.engine.num_io_tensors)
                          if self.engine.get_tensor_mode(self.engine.get_tensor_name(i)) == trt.TensorIOMode.OUTPUT]
        self._bufs = {}

    def _alloc(self, name, shape, dtype):
        nbytes = int(np.prod(shape)) * np.dtype(dtype).itemsize
        key = (name, nbytes)
        if key not in self._bufs:
            self._bufs[key] = self.cudart.cudaMalloc(nbytes)[1]
        return self._bufs[key]

    def run(self, _outputs, feeds: dict):
        cudart = self.cudart
        trt = self.trt
        for name in self.in_names:
            arr = np.ascontiguousarray(feeds[name])
            self.ctx.set_input_shape(name, arr.shape)
            dptr = self._alloc(name, arr.shape, arr.dtype)
            cudart.cudaMemcpyAsync(dptr, arr.ctypes.data, arr.nbytes,
                                   cudart.cudaMemcpyKind.cudaMemcpyHostToDevice, self.stream)
            self.ctx.set_tensor_address(name, int(dptr))
        outs = []
        for name in self.out_names:
            shape = tuple(self.ctx.get_tensor_shape(name))
            dtype = trt.nptype(self.engine.get_tensor_dtype(name))
            out = np.empty(shape, dtype)
            dptr = self._alloc(name, shape, dtype)
            self.ctx.set_tensor_address(name, int(dptr))
            outs.append((name, out, dptr))
        ok = self.ctx.execute_async_v3(int(self.stream))
        if not ok:
            raise RuntimeError("TensorRT execute_async_v3 failed")
        for name, out, dptr in outs:
            cudart.cudaMemcpyAsync(out.ctypes.data, dptr, out.nbytes,
                                   cudart.cudaMemcpyKind.cudaMemcpyDeviceToHost, self.stream)
        cudart.cudaStreamSynchronize(self.stream)
        return [o for _, o, _ in outs]


class AlikedLightGlueTrt(AlikedLightGlueOnnx):
    """Same pipeline as AlikedLightGlueOnnx, with TensorRT FP16 engines instead of ONNX Runtime sessions."""
    name = "tensorrt-aliked-lightglue"

    def __init__(self, engine_dir: str, ransac_px: float = 3.0, min_matches: int = 8, precision: str = "fp16"):
        # deliberately not calling AlikedLightGlueOnnx.__init__ (it creates ONNX Runtime sessions)
        self.ransac_px = ransac_px
        self.min_matches = min_matches
        self.s = {}
        for key, onnx_name in MODEL_FILES.items():
            eng = os.path.join(engine_dir, onnx_name.replace(".onnx", f".{precision}.engine"))
            self.s[key] = TrtSession(eng)

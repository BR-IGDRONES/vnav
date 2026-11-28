#!/usr/bin/env python3
"""Export ALIKED (dense net, descriptor head) and LightGlue (ALIKED features) to ONNX, fixed shapes.

Run in the EXPORT venv only (/srv/victim/venvs/algo-b-export: torch CPU, lightglue package at commit 5a650c44).
Weights are not in git: they are read from the torch hub cache and copied to MODEL_DIR with a sha256 manifest.

Graphs (opset 17, all fixed shapes so no size constants are baked wrongly):
  aliked_dense_<H>x<W>.onnx : image [1,3,H,W] in [0,1] -> feature [1,128,H,W], score [1,1,H,W]
  aliked_desc_<H>x<W>_k<N>.onnx : feature [1,128,H,W], keypoints_norm [1,N,2] in [-1,1] -> descriptors [1,N,128]
  lightglue_aliked_k<N>.onnx : kpts0/kpts1 [1,N,2] (normalised by image size), desc0/desc1 [1,N,128] -> scores [1,N+1,N+1]
The keypoint selection (NMS, top-N, soft-argmax) is done in numpy by services/vps/onnx_aliked.py.
LightGlue is run with all layers (no early stop, no point pruning): this is the full-depth model, data-independent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys

import torch
from torch import nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from portable_dcn import PortableDeformConv3x3  # noqa: E402

from lightglue import ALIKED, LightGlue  # noqa: E402
from lightglue.aliked import DeformableConv2d  # noqa: E402

HUB_DIR = os.path.expanduser("~/.cache/torch/hub/checkpoints")
DEFAULT_MODEL_DIR = "/srv/victim/models/vnav-matchers"
DENSE_SIZES = [(256, 320), (512, 512)]     # query (H, W) and map-window (H, W); both multiples of 32
NUM_KP = 1024


def replace_dcn(module: nn.Module) -> int:
    n = 0
    for name, child in list(module.named_children()):
        if isinstance(child, DeformableConv2d):
            assert not child.mask, "masked DCN not used by aliked-n16"
            setattr(module, name, PortableDeformConv3x3(child.offset_conv, child.regular_conv))
            n += 1
        else:
            n += replace_dcn(child)
    return n


class Dense(nn.Module):
    def __init__(self, aliked: ALIKED):
        super().__init__()
        self.aliked = aliked

    def forward(self, image):
        feat, score = self.aliked.extract_dense_map(image)
        return feat, score


class Desc(nn.Module):
    def __init__(self, aliked: ALIKED):
        super().__init__()
        self.head = aliked.desc_head

    def forward(self, feat, kpts_norm):
        descs, _ = self.head(feat, kpts_norm)
        return torch.stack(descs)


class LGWrap(nn.Module):
    """Full-depth LightGlue on fixed-size ALIKED inputs; mirrors LightGlue._forward without early stop/pruning."""

    def __init__(self, lg: LightGlue):
        super().__init__()
        self.lg = lg

    def forward(self, kpts0, kpts1, desc0, desc1):
        lg = self.lg
        d0 = lg.input_proj(desc0)
        d1 = lg.input_proj(desc1)
        e0 = lg.posenc(kpts0)
        e1 = lg.posenc(kpts1)
        for i in range(lg.conf.n_layers):
            d0, d1 = lg.transformers[i](d0, d1, e0, e1)
        scores, _ = lg.log_assignment[lg.conf.n_layers - 1](d0, d1)
        return scores


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default=DEFAULT_MODEL_DIR)
    args = ap.parse_args()
    os.makedirs(args.model_dir, exist_ok=True)

    aliked = ALIKED(model_name="aliked-n16", max_num_keypoints=NUM_KP, detection_threshold=-1).eval()
    n = replace_dcn(aliked)
    print(f"replaced {n} deformable convs with portable GridSample version")
    lg = LightGlue(features="aliked").eval()
    lg.conf.depth_confidence = -1
    lg.conf.width_confidence = -1

    manifest = {"graphs": {}, "sources": {}}
    for fname in ["aliked-n16.pth", "aliked_lightglue_v0-1_arxiv.pth"]:
        src = os.path.join(HUB_DIR, fname)
        dst = os.path.join(args.model_dir, fname)
        if not os.path.exists(dst):
            shutil.copy2(src, dst)
        manifest["sources"][fname] = {"sha256": sha256(dst), "bytes": os.path.getsize(dst)}

    opset = 17
    for (h, w) in DENSE_SIZES:
        out = os.path.join(args.model_dir, f"aliked_dense_{h}x{w}.onnx")
        img = torch.rand(1, 3, h, w)
        torch.onnx.export(Dense(aliked).eval(), (img,), out, input_names=["image"],
                          output_names=["feature", "score"], opset_version=opset, dynamo=False)
        manifest["graphs"][os.path.basename(out)] = sha256(out)
        print("wrote", out)

        feat = torch.rand(1, 128, h, w)
        kn = (torch.rand(1, NUM_KP, 2) * 2 - 1)
        out = os.path.join(args.model_dir, f"aliked_desc_{h}x{w}_k{NUM_KP}.onnx")
        torch.onnx.export(Desc(aliked).eval(), (feat, kn), out, input_names=["feature", "keypoints_norm"],
                          output_names=["descriptors"], opset_version=opset, dynamo=False)
        manifest["graphs"][os.path.basename(out)] = sha256(out)
        print("wrote", out)

    k0 = torch.rand(1, NUM_KP, 2) * 2 - 1
    k1 = torch.rand(1, NUM_KP, 2) * 2 - 1
    d0 = torch.rand(1, NUM_KP, 128)
    d1 = torch.rand(1, NUM_KP, 128)
    out = os.path.join(args.model_dir, f"lightglue_aliked_k{NUM_KP}.onnx")
    # dynamo exporter: the TorchScript exporter fails on LightGlue's attention reshapes (rank unknown)
    torch.onnx.export(LGWrap(lg).eval(), (k0, k1, d0, d1), out,
                      input_names=["kpts0", "kpts1", "desc0", "desc1"], output_names=["scores"],
                      opset_version=18, dynamo=True)
    manifest["graphs"][os.path.basename(out)] = sha256(out)
    if os.path.exists(out + ".data"):      # external weights of the LightGlue graph
        manifest["graphs"][os.path.basename(out) + ".data"] = sha256(out + ".data")
    print("wrote", out)

    with open(os.path.join(args.model_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

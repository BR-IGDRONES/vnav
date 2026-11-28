#!/usr/bin/env python3
"""Export XFeat (dense net) and LighterGlue (kornia LightGlue, 6 layers, 64-dim XFeat descriptors) to ONNX, fixed shapes.

Run in the EXPORT venv. Source: verlab/accelerated_features at commit e92685f (Apache-2.0 code; weight licence NOT stated,
see docs/licences.md section 9). Repo cloned to /srv/victim/src/accelerated_features (outside the worktree).
Graphs (opset 17 dense, opset 18 dynamo for LighterGlue):
  xfeat_dense_<H>x<W>.onnx          image [1,1,H,W] (raw 0-255 float) -> feats [1,64,H/8,W/8], logits [1,65,H/8,W/8],
                                     reliability [1,1,H/8,W/8]
  lighterglue_xfeat_k<N>.onnx       kpts0/kpts1 [1,N,2] normalised by image size, desc0/desc1 [1,N,64] -> scores [1,N+1,N+1]
Keypoint selection and descriptor sampling are numpy (services/vps/onnx_xfeat.py), mirroring XFeat.detectAndCompute.
"""
from __future__ import annotations

import os
import sys

import torch

XFEAT_REPO = "/srv/victim/src/accelerated_features"
MODEL_DIR = "/srv/victim/models/vnav-matchers"
DENSE_SIZES = [(256, 320), (512, 512)]
NUM_KP = 1024
sys.path.insert(0, XFEAT_REPO)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "aliked_onnx"))

from modules.xfeat import XFeat  # noqa: E402
from export_aliked import LGWrap  # noqa: E402  (same full-depth LightGlue wrapper)
from kornia.feature.lightglue import LightGlue  # noqa: E402


class Dense(torch.nn.Module):
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, image):
        feats, logits, rel = self.net(image)
        return feats, logits, rel


def load_lighterglue(weights: str) -> LightGlue:
    from modules.lighterglue import LighterGlue
    LightGlue.default_conf = LighterGlue.default_conf_xfeat
    net = LightGlue(None)
    sd = torch.load(weights, map_location="cpu")
    for i in range(net.conf.n_layers):
        sd = {k.replace(f"self_attn.{i}", f"transformers.{i}.self_attn"): v for k, v in sd.items()}
        sd = {k.replace(f"cross_attn.{i}", f"transformers.{i}.cross_attn"): v for k, v in sd.items()}
    sd = {k.replace("matcher.", ""): v for k, v in sd.items()}
    net.load_state_dict(sd, strict=False)
    net.conf.depth_confidence = -1
    net.conf.width_confidence = -1
    return net.eval()


def main() -> None:
    import onnx  # noqa: F401
    from export_aliked import sha256
    xf = XFeat(weights=os.path.join(XFEAT_REPO, "weights", "xfeat.pt"), top_k=NUM_KP).eval()
    dense = Dense(xf.net).eval()
    os.makedirs(MODEL_DIR, exist_ok=True)
    manifest = {"sources": {}, "graphs": {}, "repo_commit": "e92685f"}
    for h, w in DENSE_SIZES:
        out = os.path.join(MODEL_DIR, f"xfeat_dense_{h}x{w}.onnx")
        torch.onnx.export(dense, (torch.rand(1, 1, h, w) * 255,), out, input_names=["image"],
                          output_names=["feats", "logits", "reliability"], opset_version=17, dynamo=False)
        manifest["graphs"][os.path.basename(out)] = sha256(out)
        print("wrote", out)

    lg = load_lighterglue(os.path.join(XFEAT_REPO, "weights", "xfeat-lighterglue.pt"))
    k0 = torch.rand(1, NUM_KP, 2) * 2 - 1
    k1 = torch.rand(1, NUM_KP, 2) * 2 - 1
    d0 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 64), dim=-1)
    d1 = torch.nn.functional.normalize(torch.rand(1, NUM_KP, 64), dim=-1)
    out = os.path.join(MODEL_DIR, f"lighterglue_xfeat_k{NUM_KP}.onnx")
    torch.onnx.export(LGWrap(lg).eval(), (k0, k1, d0, d1), out, input_names=["kpts0", "kpts1", "desc0", "desc1"],
                      output_names=["scores"], opset_version=18, dynamo=True)
    manifest["graphs"][os.path.basename(out)] = sha256(out)
    if os.path.exists(out + ".data"):
        manifest["graphs"][os.path.basename(out) + ".data"] = sha256(out + ".data")
    print("wrote", out)
    import json
    with open(os.path.join(MODEL_DIR, "manifest_xfeat.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()

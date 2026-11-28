#!/usr/bin/env python3
"""Export DINOv2 ViT-S/14 (dinov2_vits14, Apache-2.0 main model, VERIFIED in docs/licences.md section 2) to ONNX, 224x224.
Run in the EXPORT venv (torch). Output: /srv/victim/models/vnav-matchers/dinov2_vits14_224.onnx (outside git).
Input: float32 [1,3,224,224], ImageNet-normalised. Output: CLS embedding [1,384] (not yet L2-normalised; the caller normalises).
Parity: verify_dinov2.py compares ONNX Runtime 1.20.1 against torch."""
import hashlib, json, os, sys
import torch
torch.set_num_threads(3)
OUT = "/srv/victim/models/vnav-matchers/dinov2_vits14_224.onnx"

class Embed(torch.nn.Module):
    def __init__(self, m):
        super().__init__(); self.m = m
    def forward(self, x):
        return self.m(x)

def main():
    m = torch.hub.load("facebookresearch/dinov2", "dinov2_vits14", trust_repo=True).eval()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    torch.onnx.export(Embed(m), (torch.rand(1, 3, 224, 224),), OUT, input_names=["image"], output_names=["embedding"],
                      opset_version=17, dynamo=False)
    h = hashlib.sha256(open(OUT, "rb").read()).hexdigest()
    print("wrote", OUT, "sha256", h, "bytes", os.path.getsize(OUT))
    json.dump({"graph": os.path.basename(OUT), "sha256": h}, open(OUT + ".sha256.json", "w"), indent=2)

if __name__ == "__main__":
    main()

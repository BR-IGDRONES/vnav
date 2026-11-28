"""Portable 3x3 deformable convolution (stride 1, padding 1, no mask) built from grid_sample and a 1x1 contraction.

Why: torch.onnx cannot export torchvision::deform_conv2d for ONNX Runtime. This module computes the same
function (same weights, same offset layout as torchvision) with ONNX-exportable ops (GridSample, Conv, Mul, Add).
Verified against torchvision.ops.deform_conv2d in tests/test_matchers_portable_dcn.py.

Offset layout (torchvision): channel 2k is the row (y) offset and 2k+1 the column (x) offset of kernel tap k,
taps in row-major order. Bilinear sampling uses zero padding outside the image (align_corners=True mapping).
"""
from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import nn


class PortableDeformConv3x3(nn.Module):
    def __init__(self, offset_conv: nn.Conv2d, regular_conv: nn.Conv2d):
        super().__init__()
        assert regular_conv.kernel_size == (3, 3) and regular_conv.stride == (1, 1)
        assert regular_conv.padding == (1, 1) and regular_conv.dilation == (1, 1) and regular_conv.groups == 1
        self.offset_conv = offset_conv
        self.regular_conv = regular_conv
        # 1x1 contraction over the 9 sampled taps: an ordinary Conv (constant weights) so that ONNX Runtime's
        # fusion passes see a standard operator. Weight order: input channel index = k*C + c.
        o, c = regular_conv.weight.shape[:2]
        self.combine = nn.Conv2d(9 * c, o, kernel_size=1, bias=regular_conv.bias is not None)
        with torch.no_grad():
            w2 = regular_conv.weight.reshape(o, c, 9).permute(0, 2, 1).reshape(o, 9 * c, 1, 1)
            self.combine.weight.copy_(w2)
            if regular_conv.bias is not None:
                self.combine.bias.copy_(regular_conv.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, c, h, w = x.shape
        max_offset = max(h, w) / 4.0
        offset = self.offset_conv(x).clamp(-max_offset, max_offset)     # B x 18 x H x W
        dtype = x.dtype
        ys = torch.arange(h, device=x.device, dtype=dtype).view(1, h, 1).expand(b, h, w)
        xs = torch.arange(w, device=x.device, dtype=dtype).view(1, 1, w).expand(b, h, w)
        taps = []
        for k in range(9):
            ky, kx = k // 3 - 1, k % 3 - 1
            py = ys + ky + offset[:, 2 * k]          # sample row, B x H x W
            px = xs + kx + offset[:, 2 * k + 1]      # sample column
            gx = 2.0 * px / max(w - 1, 1) - 1.0      # align_corners=True normalisation
            gy = 2.0 * py / max(h - 1, 1) - 1.0
            grid = torch.stack([gx, gy], dim=-1)     # B x H x W x 2
            taps.append(F.grid_sample(x, grid, mode="bilinear", padding_mode="zeros", align_corners=True))
        cols = torch.cat(taps, dim=1)                # B x 9C x H x W, channel index = k*C + c
        return self.combine(cols)

"""Check the portable deformable conv against torchvision (same weights, same offsets)."""
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "matchers", "aliked_onnx"))

try:                                                    # PyTorch is not in the v2 VPS environment (not installed)
    import torch  # noqa: E402
    import torchvision  # noqa: E402
    from torch import nn  # noqa: E402

    from portable_dcn import PortableDeformConv3x3  # noqa: E402
except ImportError as _ex:  # noqa: E402
    raise unittest.SkipTest(f"PyTorch/torchvision not installed in this environment: {_ex}")


class TestPortableDCN(unittest.TestCase):
    def test_matches_torchvision(self):
        torch.manual_seed(0)
        for (c, o, h, w) in [(8, 16, 17, 23), (16, 16, 32, 32)]:
            off = nn.Conv2d(c, 18, 3, padding=1, bias=True)
            reg = nn.Conv2d(c, o, 3, padding=1, bias=False)
            x = torch.randn(1, c, h, w)
            with torch.no_grad():
                off.weight.mul_(3.0)  # large offsets so sampling is really exercised
                offsets = off(x).clamp(-max(h, w) / 4.0, max(h, w) / 4.0)
                ref = torchvision.ops.deform_conv2d(x, offsets, reg.weight, None, padding=(1, 1))
                mod = PortableDeformConv3x3(off, reg).eval()
                got = mod(x)
            err = (ref - got).abs().max().item()
            self.assertLess(err, 1e-4, f"max abs error {err}")


if __name__ == "__main__":
    unittest.main()

"""Automatic "select the character" inference: SkyTNT's anime-segmentation (ISNet), Apache-2.0.

The network blocks live in blocks.py and are copied unchanged from
https://github.com/SkyTNT/anime-segmentation (model/isnet.py, Apache License 2.0, itself based on
https://github.com/xuebinqin/DIS); only the training losses and the GT encoder were left out, and
ISNetDIS returns just the finest side output. Weights: https://huggingface.co/skytnt/anime-seg
(model.safetensors, Apache-2.0), downloaded on first use and checked against SHA-256.
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from .blocks import RSU4, RSU4F, RSU5, RSU6, RSU7, _upsample_like

SIZE = 1024  # the picture is fitted into a 1024x1024 square; 640 lets more background in


class ISNetDIS(nn.Module):
    def __init__(self, in_ch=3, out_ch=1):
        super().__init__()

        self.conv_in = nn.Conv2d(in_ch, 64, 3, stride=2, padding=1)
        self.pool_in = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage1 = RSU7(64, 32, 64)
        self.pool12 = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage2 = RSU6(64, 32, 128)
        self.pool23 = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage3 = RSU5(128, 64, 256)
        self.pool34 = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage4 = RSU4(256, 128, 512)
        self.pool45 = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage5 = RSU4F(512, 256, 512)
        self.pool56 = nn.MaxPool2d(2, stride=2, ceil_mode=True)

        self.stage6 = RSU4F(512, 256, 512)

        # decoder
        self.stage5d = RSU4F(1024, 256, 512)
        self.stage4d = RSU4(1024, 128, 256)
        self.stage3d = RSU5(512, 64, 128)
        self.stage2d = RSU6(256, 32, 64)
        self.stage1d = RSU7(128, 16, 64)

        self.side1 = nn.Conv2d(64, out_ch, 3, padding=1)
        self.side2 = nn.Conv2d(64, out_ch, 3, padding=1)
        self.side3 = nn.Conv2d(128, out_ch, 3, padding=1)
        self.side4 = nn.Conv2d(256, out_ch, 3, padding=1)
        self.side5 = nn.Conv2d(512, out_ch, 3, padding=1)
        self.side6 = nn.Conv2d(512, out_ch, 3, padding=1)

    def forward(self, x):
        hxin = self.conv_in(x)
        hx1 = self.stage1(hxin)
        hx2 = self.stage2(self.pool12(hx1))
        hx3 = self.stage3(self.pool23(hx2))
        hx4 = self.stage4(self.pool34(hx3))
        hx5 = self.stage5(self.pool45(hx4))
        hx6 = self.stage6(self.pool56(hx5))
        hx5d = self.stage5d(torch.cat((_upsample_like(hx6, hx5), hx5), 1))
        hx4d = self.stage4d(torch.cat((_upsample_like(hx5d, hx4), hx4), 1))
        hx3d = self.stage3d(torch.cat((_upsample_like(hx4d, hx3), hx3), 1))
        hx2d = self.stage2d(torch.cat((_upsample_like(hx3d, hx2), hx2), 1))
        hx1d = self.stage1d(torch.cat((_upsample_like(hx2d, hx1), hx1), 1))
        return _upsample_like(
            self.side1(hx1d), x
        )  # the finest side output (what the original inference uses)


def load(path, device):
    from safetensors.torch import load_file  # comes with spandrel

    sd = load_file(str(path))
    net = ISNetDIS()
    net.load_state_dict({k[4:]: v for k, v in sd.items() if k.startswith("net.")})
    return net.to(device).eval()


def character_mask(net, rgb, device, size=SIZE):
    """rgb: HxWx3 float32 array in [0, 1]. Returns HxW float32 in [0, 1]: how sure the pixel is the character."""
    H, W = rgb.shape[:2]
    h, w = (size, max(1, round(size * W / H))) if H > W else (max(1, round(size * H / W)), size)
    ph, pw = size - h, size - w
    t = torch.from_numpy(rgb).permute(2, 0, 1)[None].to(device)
    x = torch.zeros(1, 3, size, size, device=device)
    x[:, :, ph // 2 : ph // 2 + h, pw // 2 : pw // 2 + w] = F.interpolate(
        t, (h, w), mode="bilinear", align_corners=False, antialias=True
    )
    with torch.no_grad():
        p = net(x).sigmoid()[:, :, ph // 2 : ph // 2 + h, pw // 2 : pw // 2 + w]
        p = F.interpolate(p, (H, W), mode="bilinear", align_corners=False)
    return p[0, 0].clamp(0, 1).cpu().numpy()

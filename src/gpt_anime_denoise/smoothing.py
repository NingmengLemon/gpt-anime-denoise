"""L0 gradient minimisation smoothing (Xu et al. 2011)."""

from __future__ import annotations

import numpy as np
import torch

from .cancellation import StopCheck, check_cancelled
from .device import clear_cache, is_oom


def l0_smooth(
    img: np.ndarray,
    lam: float,
    kappa: float = 2.0,
    beta_max: float = 1e5,
    device: str = "cpu",
    stop: StopCheck = None,
) -> np.ndarray:
    """L0 gradient minimization (Xu et al. 2011) on an HxWx3 float image in [0, 1].

    Flattens small ripples inside flat colour areas while keeping lines and colour edges; invents no new detail.
    On a CUDA device it runs the same float64 maths with torch.fft (~30x faster, identical 8-bit output); on MPS,
    which has no float64, it runs in float32 and a few pixels may differ from the CPU result by 1-2 levels.
    stop: optional callable checked every iteration; when it returns True, Cancelled is raised.
    """
    if str(device).startswith(("cuda", "mps")):
        try:
            return _l0_torch(img, lam, kappa, beta_max, device, stop)
        except Exception as err:
            if not is_oom(err):
                raise
            clear_cache(device)  # very large image: fall back to the CPU path
    state = img.astype(np.float64)
    height, width, _ = state.shape
    fx = np.zeros((height, width))
    fx[0, 0], fx[0, -1] = -1, 1
    fy = np.zeros((height, width))
    fy[0, 0], fy[-1, 0] = -1, 1
    otf = np.abs(np.fft.fft2(fx)) ** 2 + np.abs(np.fft.fft2(fy)) ** 2
    spectrum = np.fft.fft2(state, axes=(0, 1))
    beta = 2 * lam
    while beta < beta_max:
        check_cancelled(stop)
        h = np.roll(state, -1, 1) - state
        v = np.roll(state, -1, 0) - state
        target = (h**2 + v**2).sum(2) < lam / beta
        h[target] = 0
        v[target] = 0
        div = (np.roll(h, 1, 1) - h) + (np.roll(v, 1, 0) - v)
        state = np.real(
            np.fft.ifft2(
                (spectrum + beta * np.fft.fft2(div, axes=(0, 1))) / (1 + beta * otf)[..., None],
                axes=(0, 1),
            )
        )
        beta *= kappa
    return state.clip(0, 1)


def _l0_torch(
    img: np.ndarray,
    lam: float,
    kappa: float,
    beta_max: float,
    device: str,
    stop: StopCheck = None,
) -> np.ndarray:
    dtype = (
        torch.float32 if str(device).startswith("mps") else torch.float64
    )  # Metal has no float64
    state = (
        torch.from_numpy(np.ascontiguousarray(img, np.float64))
        .to(device=device, dtype=dtype)
        .permute(2, 0, 1)
    )  # 3,H,W
    _, height, width = state.shape
    fx = torch.zeros(height, width, dtype=dtype, device=device)
    fx[0, 0], fx[0, -1] = -1, 1
    fy = torch.zeros(height, width, dtype=dtype, device=device)
    fy[0, 0], fy[-1, 0] = -1, 1
    otf = torch.fft.fft2(fx).abs() ** 2 + torch.fft.fft2(fy).abs() ** 2
    spectrum = torch.fft.fft2(state)
    beta = 2 * lam
    while beta < beta_max:
        check_cancelled(stop)
        h = torch.roll(state, -1, 2) - state
        v = torch.roll(state, -1, 1) - state
        target = (h**2 + v**2).sum(0, keepdim=True) < lam / beta
        h = h.masked_fill(target, 0)
        v = v.masked_fill(target, 0)
        div = (torch.roll(h, 1, 2) - h) + (torch.roll(v, 1, 1) - v)
        state = torch.fft.ifft2((spectrum + beta * torch.fft.fft2(div)) / (1 + beta * otf)).real
        beta *= kappa
    out = state.clamp(0, 1).permute(1, 2, 0).cpu().numpy()
    del state, spectrum, otf
    return out

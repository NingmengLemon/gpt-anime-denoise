"""Memory-bounded super-resolution with Real-ESRGAN and other spandrel models."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import numpy as np
import torch
from PIL import Image

from .cancellation import StopCheck, check_cancelled
from .constants import DOWN
from .device import clear_cache, free_bytes, is_oom

# Full FP32 convolutions: with cuDNN's default TF32, the rounding depends on the input shape and 92 stacked layers
# amplify it (up to 3 levels vs the CPU result, 17 between band shapes). Without TF32 a banded pass equals a
# whole-image pass exactly and the GPU matches the CPU to within 1 level, for ~0.1 s more per image.
torch.backends.cudnn.allow_tf32 = False

# Exact memory-bounded super-resolution. Not tiling with guessed borders: every band carries enough real
# neighbour rows for the layers it runs, so each output pixel sees exactly the inputs a whole-image pass would.
# Measured on a 614x922 input: the trunk peaks at 1.8 GB, the two 3x3 convs at 4x size peak at 8.7 GB (2.2 GB
# input + 2.2 GB output + cuDNN workspace). So the trunk runs whole whenever it fits, the 4x tail runs in bands.
HEAD_HALO = 96  # input rows: the trunk stacks ~92 3x3 convs (6 RRDB x 3 RDB x 5 + first/last conv)
TAIL_HALO = 3  # input rows: the tail is 4 3x3 convs around two nearest 2x upsamples (needs 2)
HEAD_BYTES = 3500  # per input pixel for the trunk (1.8 GB / 0.57 MP, plus headroom)
TAIL_BYTES = (
    16000  # per input pixel of a tail band (64 channels at 4x: input + output + conv workspace)
)


def _upscale_whole(model: Any, im: Image.Image, device: str) -> Image.Image:
    tensor = torch.from_numpy(np.asarray(im, np.float32) / 255).permute(2, 0, 1)[None].to(device)
    with torch.no_grad():
        output = model(tensor).clamp(0, 1)[0].permute(1, 2, 0).cpu().numpy()
    return Image.fromarray((output * 255 + 0.5).astype(np.uint8))


def _rrdb_split(model: Any) -> tuple[torch.nn.Module, torch.nn.Module] | None:
    """(trunk, tail) of a plain RRDB ESRGAN, split at its first upsample; None for other architectures."""
    seq = getattr(model, "model", None)
    if getattr(model, "shuffle_factor", None) or not isinstance(seq, torch.nn.Sequential):
        return None
    upsamples = [i for i, module in enumerate(seq) if isinstance(module, torch.nn.Upsample)]
    return (seq[: upsamples[0]], seq[upsamples[0] :]) if upsamples else None


def _bands(n: int, step: int, halo: int):
    for r0 in range(0, n, step):
        r1 = min(n, r0 + step)
        yield r0, r1, max(0, r0 - halo), min(n, r1 + halo)


def _run_bands(
    fn: Callable[[int, int, int, int], None],
    n: int,
    budget: float,
    per_row: float,
    halo: int,
    stop: StopCheck,
    device: str = "cpu",
) -> None:
    """Call fn(r0, r1, a, b) over exact bands sized to the memory budget; on out-of-memory, halve and redo."""
    rows = max(8, int(budget / max(per_row, 1)) - 2 * halo)
    while True:
        try:
            for r0, r1, a, b in _bands(n, rows, halo):
                check_cancelled(stop)
                fn(r0, r1, a, b)
            return
        except Exception as err:
            if not is_oom(err):
                raise
            clear_cache(device)
            if rows <= 8:
                raise
            rows = max(8, rows // 2)


def upscale(model: Any, im: Image.Image, device: str, stop: StopCheck = None) -> Image.Image:
    """Super-resolve with the result of a single whole-image pass but bounded GPU memory / RAM (see above)."""
    split = _rrdb_split(model)
    if split is None:  # other models (APISR, CUGAN in --all): whole image
        return _upscale_whole(model, im, device)
    trunk, tail = split
    width, height = im.size
    x = torch.from_numpy(np.asarray(im, np.float32) / 255).permute(2, 0, 1)[None]
    with torch.no_grad():
        budget = free_bytes(device) * 0.6
        features: torch.Tensor
        if height * width * HEAD_BYTES <= budget:
            features = trunk(x.to(device))
        else:  # very large image: trunk in exact bands, features gathered on the CPU
            features = torch.empty((1, 64, height, width), dtype=torch.float32)

            def head_band(feat: torch.Tensor, r0: int, r1: int, a: int, b: int) -> None:
                feat[:, :, r0:r1] = trunk(x[:, :, a:b].to(device))[:, :, r0 - a : r1 - a].cpu()

            _run_bands(
                partial(head_band, features),
                height,
                budget,
                width * HEAD_BYTES,
                HEAD_HALO,
                stop,
                device,
            )
        out: dict[str, np.ndarray] = {}

        def tail_band(feat: torch.Tensor, r0: int, r1: int, a: int, b: int) -> None:
            y = tail(feat[:, :, a:b].to(device)).clamp_(0, 1)
            scale = y.shape[2] // (b - a)
            if "img" not in out:
                out["img"] = np.empty((height * scale, width * scale, 3), np.uint8)
            y = y[0, :, (r0 - a) * scale : (r1 - a) * scale].permute(1, 2, 0).cpu().numpy()
            out["img"][r0 * scale : r1 * scale] = (y * 255 + 0.5).astype(np.uint8)

        _run_bands(
            partial(tail_band, features),
            height,
            free_bytes(device) * 0.6,
            width * TAIL_BYTES,
            TAIL_HALO,
            stop,
            device,
        )
    del features
    clear_cache(device)
    return Image.fromarray(out["img"])


def sr_at(
    model: Any,
    src: Image.Image,
    device: str,
    stop: StopCheck = None,
    down: float = DOWN,
) -> Image.Image:
    """Downscale (box filter averages the fine texture away), upscale with the model, resize back to the input size."""
    width, height = src.size
    small = src.resize((round(width * down), round(height * down)), Image.Resampling.BOX)
    return upscale(model, small, device, stop=stop).resize(
        (width, height), Image.Resampling.LANCZOS
    )

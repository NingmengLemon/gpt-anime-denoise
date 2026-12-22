"""Denoising pipeline and comparison sheet generation."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .cancellation import StopCheck
from .constants import DOWN, L0, LABELS, SHEET_ORDER
from .image import to_arr, to_img
from .smoothing import l0_smooth
from .upscale import sr_at, upscale


def run(
    src: Image.Image,
    methods: Iterable[str],
    models: dict[str, Any],
    device: str,
    lam: float = L0,
    down: float = DOWN,
    stop: StopCheck = None,
) -> dict[str, Image.Image]:
    width, height = src.size
    out: dict[str, Image.Image] = {}
    cache: dict[str, Image.Image] = {}
    for method in methods:
        if method.startswith("l0_"):
            out[method] = to_img(
                l0_smooth(to_arr(src), float(method[3:]), device=device, stop=stop)
            )
        elif method == "apisr":
            out[method] = upscale(models["apisr"], src, device, stop=stop).resize(
                (width, height), Image.Resampling.LANCZOS
            )
        else:
            key = method.split("60")[0]
            if key not in cache:
                cache[key] = sr_at(models[key], src, device, stop=stop, down=down)
            use_l0 = method.endswith("_l0") and lam > 0  # --l0 0 skips L0, as the web app does
            out[method] = (
                to_img(l0_smooth(to_arr(cache[key]), lam, device=device, stop=stop))
                if use_l0
                else cache[key]
            )
    return out


def sheet(src: Image.Image, results: dict[str, Image.Image], path: Any, lam: float = L0) -> None:
    items = [("original", src)] + [(key, results[key]) for key in SHEET_ORDER[1:]]
    width, height = src.size
    gap, top, cols = 20, max(40, width // 18), 4
    image = Image.new("RGB", (cols * (width + gap) - gap, 2 * (height + top + gap)), (60, 60, 60))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", top // 2)
    except OSError:
        try:
            font = ImageFont.truetype("arial.ttf", top // 2)
        except OSError:
            font = ImageFont.load_default()
    for index, (key, item) in enumerate(items):
        x, y = (index % cols) * (width + gap), (index // cols) * (height + top + gap)
        image.paste(item, (x, y + top))
        draw.text((x + 12, y + top // 5), LABELS[key].format(lam=lam), fill="white", font=font)
    image.save(path)

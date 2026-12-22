"""Image processing service shared by the Streamlit UI."""

from __future__ import annotations

import hashlib
import io
import re
import tempfile
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from .. import device as devices
from .. import image as images
from ..constants import DOWN, L0, MODELS_DIR
from ..models import fetch, load_model, model_path
from ..smoothing import l0_smooth
from ..upscale import sr_at
from . import config

Image.MAX_IMAGE_PIXELS = config.MAX_PIXELS * 2

DEVICE = devices.default_device()
DEVICE_NAME = devices.device_label(DEVICE)
GPU_NOTE = devices.GPU_NOTE

_lock = threading.Lock()
_models: dict[str, Any] = {}
_sr_cache: OrderedDict[tuple[str, float], Image.Image] = OrderedDict()
_SR_CACHE_SIZE = 8

StageCallback = Callable[[str], None] | None


@dataclass(frozen=True)
class ProcessResult:
    png: bytes
    width: int
    height: int
    has_alpha: bool
    elapsed: float
    cached: bool
    mask_share: float | None = None


def _notify(on_stage: StageCallback, text: str) -> None:
    if on_stage is not None:
        on_stage(text)


def denoise_model_ready() -> bool:
    return model_path("esrgan", MODELS_DIR) is not None


def subject_model_ready() -> bool:
    return model_path("animeseg", MODELS_DIR) is not None


def get_model(key: str) -> Any:
    if key not in _models:
        _models[key] = load_model(key, MODELS_DIR, DEVICE)
    return _models[key]


def get_segmenter() -> Any:
    """The anime character segmenter, downloaded (~195 MB, SHA-256 checked) the first time it is asked for."""
    if "animeseg" not in _models:
        from ..segmentation import load as load_segmenter

        _models["animeseg"] = load_segmenter(fetch("animeseg", MODELS_DIR), DEVICE)
    return _models["animeseg"]


def decode(data: bytes) -> tuple[Image.Image, Image.Image | None, bytes | None]:
    """Size / animation checks, then open_image: (rgb, alpha or None, icc or None)."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            if getattr(im, "is_animated", False):
                raise ValueError("请使用静态图片；动图请先导出要处理的那一帧")
            if im.width * im.height > config.MAX_PIXELS:
                raise ValueError(
                    f"图片太大（{im.width}×{im.height}，{im.width * im.height / 1e4:.0f} 万像素），"
                    "超过 1 亿像素，请先缩小"
                )
            if min(im.size) < 16:
                raise ValueError("图片至少要 16×16")
        return images.open_image(io.BytesIO(data))
    except UnidentifiedImageError:
        raise ValueError("读不出这张图，支持 PNG、JPEG、WebP、BMP、GIF、TIFF、AVIF") from None
    except Image.DecompressionBombError:
        raise ValueError("图片太大，超过 1 亿像素，请先缩小") from None
    except OSError:
        raise ValueError("图片文件不完整或已损坏，无法读取，请换一张图重试") from None


def normalize(data: bytes) -> tuple[bytes, tuple[int, int], bool]:
    """The source as the server sees it, as PNG: the UI shows exactly these pixels."""
    rgb, alpha, icc = decode(data)
    buf = io.BytesIO()
    images.save_png(rgb, buf, alpha, icc, compress_level=1)
    return buf.getvalue(), rgb.size, alpha is not None


def blend_original(
    denoised: Image.Image, original: Image.Image, weights: np.ndarray
) -> Image.Image:
    """Blend the original image over the denoised one; weights is HxW in [0, 1]."""
    if weights.shape[:2] != (denoised.height, denoised.width):
        raise ValueError("mask size does not match the image size")
    dst = np.asarray(denoised.convert("RGB"), dtype=np.float32)
    src = np.asarray(original.convert("RGB"), dtype=np.float32)
    alpha = weights[..., None].astype(np.float32)
    mixed = dst + (src - dst) * alpha
    return Image.fromarray(np.clip(mixed + 0.5, 0, 255).astype(np.uint8))


def _subject_weights(
    source: Image.Image,
    alpha: Image.Image | None,
    protect_mode: str,
    strength: float,
) -> tuple[np.ndarray, float]:
    from ..segmentation import character_mask

    net = get_segmenter()
    mask = np.asarray(
        character_mask(net, images.to_arr(source).astype("float32"), DEVICE),
        dtype=np.float32,
    )
    if alpha is not None:
        mask *= np.asarray(alpha, dtype=np.float32) / 255.0
    share = float(mask.mean())
    mask = np.where(mask < 0.15, 0.0, mask).astype(np.float32)  # below ~15 % is background noise
    if protect_mode == "background":
        mask = 1.0 - mask
    mask *= float(strength)
    return mask, share


def process(
    data: bytes,
    *,
    down: float = DOWN,
    lam: float = L0,
    protect_mode: str = "none",
    protect_strength: float = 0.9,
    on_stage: StageCallback = None,
) -> ProcessResult:
    _notify(on_stage, "读取图片")
    source, alpha, icc = decode(data)
    key = (hashlib.sha1(data).hexdigest(), round(down, 4))
    with _lock:  # one image at a time on the GPU
        started = time.time()
        try:
            sr = _sr_cache.get(key)
            cached = sr is not None
            if cached:
                _sr_cache.move_to_end(key)
                _notify(on_stage, "复用超分结果")
            else:
                if "esrgan" not in _models:
                    _notify(on_stage, "加载去噪模型（首次使用约 18 MB）")
                model = get_model("esrgan")
                _notify(on_stage, f"预缩 {round(down * 100)}% · 动漫超分重建")
                sr = sr_at(model, source, DEVICE, down=down)
                _sr_cache[key] = sr  # kept even if a later step fails: a retry reuses it
                while len(_sr_cache) > _SR_CACHE_SIZE:
                    _sr_cache.popitem(last=False)
            _notify(on_stage, "L0 平滑 · 压平细碎纹理")
            result = (
                images.to_img(l0_smooth(images.to_arr(sr), lam, device=DEVICE))
                if lam > 0
                else sr.copy()
            )
            share: float | None = None
            if protect_mode != "none":
                if "animeseg" not in _models:
                    _notify(on_stage, "加载人物识别模型（首次使用约 195 MB）")
                _notify(on_stage, "识别人物并混合保留区域")
                weights, share = _subject_weights(source, alpha, protect_mode, protect_strength)
                result = blend_original(result, source, weights)
            _notify(on_stage, "整理结果")
            buf = io.BytesIO()
            images.save_png(result, buf, alpha, icc, compress_level=1)
            elapsed = time.time() - started
            png = buf.getvalue()
        finally:
            devices.clear_cache(DEVICE)
    return ProcessResult(
        png=png,
        width=source.width,
        height=source.height,
        has_alpha=alpha is not None,
        elapsed=elapsed,
        cached=cached,
        mask_share=share,
    )


def safe_name(name: str) -> str:
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(name).stem).strip(" .")[:90] or "image"
    return stem + ".png"


def _format_l0(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


def output_name(
    source_name: str,
    down: float,
    lam: float,
    protect_mode: str,
    protect_strength: float = 0.9,
) -> str:
    tag = ""
    if abs(down - DOWN) > 1e-9 or abs(lam - L0) > 1e-9:
        tag += f"_s{round(down * 100)}_l0-{_format_l0(lam)}"
    if protect_mode != "none":
        tag += f"_protect-{protect_mode}-{round(protect_strength * 100)}"
    return safe_name(Path(source_name).stem + "_denoise" + tag + ".png")


def save_output(name: str, data: bytes, folder: Path | None = None) -> Path:
    target_dir = Path(folder) if folder is not None else config.OUTPUT
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / safe_name(name)
    with tempfile.NamedTemporaryFile(
        "wb", dir=target_dir, prefix=".denoise-", suffix=".tmp", delete=False
    ) as handle:
        handle.write(data)
        tmp = Path(handle.name)
    try:
        tmp.replace(target)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return target

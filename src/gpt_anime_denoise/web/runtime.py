"""Model state and CPU/GPU work for the local web app."""

from __future__ import annotations

import hashlib
import io
import threading
import time
from collections import OrderedDict
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from .. import device as devices
from .. import image as images
from ..cancellation import Cancelled, check_cancelled
from ..constants import L0, MODELS_DIR
from ..models import fetch, load_model, model_path
from ..smoothing import l0_smooth
from ..upscale import sr_at
from .config import MAX_PIXELS

Image.MAX_IMAGE_PIXELS = MAX_PIXELS * 2

DEVICE = devices.default_device()
DEVICE_NAME = devices.device_label(DEVICE)
GPU_NOTE = devices.GPU_NOTE

lock = threading.Lock()
models: dict[str, Any] = {}
progress: dict[str, Any] = {"busy": False, "stage": "", "started": 0.0, "job": ""}
cancelled: set[str] = (
    set()
)  # job ids the page gave up on; checked between steps and inside the L0 loop
sr_cache: OrderedDict[tuple[str, float], Image.Image] = OrderedDict()
SR_CACHE_SIZE = 8


def stage(text: str) -> None:
    progress["stage"] = text


def segment_ready() -> bool:
    return model_path("animeseg", MODELS_DIR) is not None


def get_model(key: str) -> Any:
    if key not in models:
        stage("首次使用：加载模型（第一次会自动下载约 18 MB）")
        # a failed download raises models.DownloadError, whose message names the URL and the folder for a manual copy
        models[key] = load_model(key, MODELS_DIR, DEVICE)
    return models[key]


def get_segmenter() -> Any:
    """The anime character segmenter, downloaded (~195 MB, SHA-256 checked) the first time it is asked for."""
    if "animeseg" not in models:
        from ..segmentation import load as load_segmenter

        stage("首次使用：下载人物识别模型（约 195 MB，只下载一次）")
        models["animeseg"] = load_segmenter(fetch("animeseg", MODELS_DIR), DEVICE)
    return models["animeseg"]


def segment(data: bytes) -> tuple[bytes, float]:
    """PNG (8-bit grey) of how likely each pixel belongs to a character; transparent pixels count as background."""
    from ..segmentation import character_mask

    source, alpha, _ = decode(data)
    with lock:  # one model on the GPU at a time
        progress.update(busy=True, started=time.time(), job="")
        try:
            net = get_segmenter()
            stage("识别人物")
            mask = character_mask(net, images.to_arr(source).astype("float32"), DEVICE)
        finally:
            progress.update(busy=False, stage="", job="")
            devices.clear_cache(DEVICE)
    if alpha is not None:
        mask = mask * (np.asarray(alpha, np.float32) / 255)
    buf = io.BytesIO()
    Image.fromarray((mask * 255 + 0.5).astype("uint8"), "L").save(buf, "PNG", compress_level=1)
    return buf.getvalue(), float(mask.mean())


def decode(data: bytes) -> tuple[Image.Image, Image.Image | None, bytes | None]:
    """Size / animation checks, then open_image: (rgb, alpha or None, icc or None)."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            if getattr(im, "is_animated", False):
                raise ValueError("请使用静态图片；动图请先导出要处理的那一帧")
            if im.width * im.height > MAX_PIXELS:
                raise ValueError(
                    f"图片太大（{im.width}×{im.height}，{im.width * im.height / 1e4:.0f} 万像素），"
                    "超过 1 亿像素，浏览器无法显示和编辑，请先缩小"
                )
            if min(im.size) < 16:
                raise ValueError("图片至少要 16×16")
        return images.open_image(io.BytesIO(data))
    except UnidentifiedImageError:
        raise ValueError("读不出这张图，支持 PNG、JPEG、WebP、BMP、GIF、TIFF、AVIF") from None
    except Image.DecompressionBombError:
        raise ValueError("图片太大，超过 1 亿像素，请先缩小") from None


def normalize(data: bytes) -> tuple[bytes, tuple[int, int], bool]:
    """The source as the server sees it, as PNG: the page shows and blends exactly these pixels."""
    rgb, alpha, icc = decode(data)
    buf = io.BytesIO()
    images.save_png(rgb, buf, alpha, icc, compress_level=1)
    return buf.getvalue(), rgb.size, alpha is not None


def process(
    data: bytes, down: float, lam: float, job: str = ""
) -> tuple[bytes, float, tuple[int, int], bool, bool]:
    source, alpha, icc = decode(data)
    key = (hashlib.sha1(data).hexdigest(), round(down, 4))
    stop = (lambda: job in cancelled) if job else None
    with lock:  # one image at a time on the GPU
        check_cancelled(stop)  # cancelled while waiting for the previous image
        progress.update(busy=True, started=time.time(), job=job)
        try:
            started = time.time()
            sr = sr_cache.get(key)
            cached = sr is not None
            if cached:
                sr_cache.move_to_end(key)
                stage("复用超分结果")
            else:
                model = get_model("esrgan")
                stage(f"预缩 {round(down * 100)}% · 动漫超分重建")
                sr = sr_at(model, source, DEVICE, stop, down=down)
                sr_cache[key] = sr  # kept even if L0 is cancelled next: the re-run will reuse it
                while len(sr_cache) > SR_CACHE_SIZE:
                    sr_cache.popitem(last=False)
            check_cancelled(stop)
            stage("L0 平滑 · 压平细碎纹理")
            out = (
                images.to_img(l0_smooth(images.to_arr(sr), lam, device=DEVICE, stop=stop))
                if lam > 0
                else sr.copy()
            )
            devices.clear_cache(DEVICE)
            stage("整理结果")
            elapsed = time.time() - started
            buf = io.BytesIO()
            # local transfer only: fast encode matters more than size
            images.save_png(out, buf, alpha, icc, compress_level=1)
        finally:
            progress.update(busy=False, stage="", job="")
            cancelled.discard(job)
            devices.clear_cache(DEVICE)
    return buf.getvalue(), elapsed, source.size, cached, alpha is not None


__all__ = [
    "DEVICE",
    "DEVICE_NAME",
    "GPU_NOTE",
    "L0",
    "SR_CACHE_SIZE",
    "Cancelled",
    "cancelled",
    "decode",
    "get_model",
    "get_segmenter",
    "lock",
    "models",
    "normalize",
    "process",
    "progress",
    "segment",
    "segment_ready",
    "sr_cache",
    "stage",
]

"""Image decoding, encoding and pixel conversion helpers."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

IMAGE_EXTS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".jfif",
    ".webp",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
    ".avif",
    ".tga",
)


def to_arr(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("RGB"), np.float64) / 255


def to_img(a: np.ndarray) -> Image.Image:
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8))


def open_image(
    src: str | Path | io.BytesIO,
) -> tuple[Image.Image, Image.Image | None, bytes | None]:
    """Open an image the way a viewer shows it; returns (rgb, alpha or None, icc profile bytes or None).

    EXIF rotation is applied, 16-bit / 32-bit greyscale is scaled to 8-bit (a plain convert would clip it to white),
    CMYK is converted through its embedded profile when it has one, and transparency is kept separately.
    The ICC profile is returned only for RGB sources, where it still describes the pixel values.
    """
    im = Image.open(src)
    im.load()
    im = ImageOps.exif_transpose(im)
    icc = im.info.get("icc_profile")
    mode = im.mode
    if mode in ("I;16", "I;16B", "I;16L", "I;16N", "I", "F"):
        a = np.asarray(im, np.float64)
        scale = 257.0 if a.max() > 255 else 1.0
        im = Image.fromarray(np.clip(a / scale + 0.5, 0, 255).astype(np.uint8), "L")
    alpha = None
    if im.mode in ("RGBA", "LA", "PA", "La", "RGBa") or "transparency" in im.info:
        alpha = im.convert("RGBA").getchannel("A")
        if alpha.getextrema() != (255, 255):  # only keep alpha that is actually used
            pass
        else:
            alpha = None
    if im.mode == "CMYK" and icc:
        try:
            converted = ImageCms.profileToProfile(
                im,
                ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
            if converted is not None:
                im = converted
        except Exception:
            pass
    if mode not in ("RGB", "RGBA", "RGBX", "P"):
        icc = None  # a grey or CMYK profile does not describe the RGB we produce
    return im.convert("RGB"), alpha, icc


def save_png(
    im: Image.Image,
    path: str | Path | io.BytesIO,
    alpha: Image.Image | None = None,
    icc: bytes | None = None,
    **kw: object,
) -> None:
    """Save as PNG with the source's alpha and colour profile put back."""
    if alpha is not None:
        im = im.copy()
        im.putalpha(alpha)
    if icc:
        kw["icc_profile"] = icc
    im.save(path, "PNG", **kw)

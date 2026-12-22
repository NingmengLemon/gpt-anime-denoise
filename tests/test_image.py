import io

import numpy as np
import pytest
from PIL import Image

from gpt_anime_denoise.image import open_image, save_png, to_arr, to_img


def test_rgb_round_trip() -> None:
    array = np.linspace(0.0, 1.0, 8 * 8 * 3).reshape(8, 8, 3)
    buffer = io.BytesIO()
    to_img(array).save(buffer, "PNG")
    buffer.seek(0)
    rgb, alpha, icc = open_image(buffer)
    assert rgb.size == (8, 8)
    assert alpha is None
    assert icc is None
    np.testing.assert_allclose(to_arr(rgb), array, atol=1.0 / 255)


def test_transparency_is_preserved_when_it_is_used() -> None:
    source = Image.new("RGBA", (4, 4), (255, 0, 0, 128))
    buffer = io.BytesIO()
    source.save(buffer, "PNG")
    buffer.seek(0)
    rgb, alpha, _ = open_image(buffer)
    assert alpha is not None
    out = io.BytesIO()
    save_png(rgb, out, alpha)
    out.seek(0)
    with Image.open(out) as reopened:
        assert reopened.mode == "RGBA"
        pixel = reopened.getpixel((0, 0))
        assert isinstance(pixel, tuple)
        assert pixel[3] == 128


def test_opaque_alpha_is_dropped() -> None:
    buffer = io.BytesIO()
    Image.new("RGBA", (4, 4), (255, 0, 0, 255)).save(buffer, "PNG")
    buffer.seek(0)
    _, alpha, _ = open_image(buffer)
    assert alpha is None


def test_16_bit_greyscale_is_scaled_to_8_bit() -> None:
    array = np.full((4, 4), 65535, dtype=np.uint16)
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, "PNG")
    buffer.seek(0)
    rgb, alpha, icc = open_image(buffer)
    assert rgb.getpixel((0, 0)) == (255, 255, 255)
    assert alpha is None
    assert icc is None


def test_invalid_image_raises() -> None:
    with pytest.raises(Image.UnidentifiedImageError):
        open_image(io.BytesIO(b"not an image"))

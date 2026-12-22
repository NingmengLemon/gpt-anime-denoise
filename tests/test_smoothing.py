import numpy as np
import pytest

from gpt_anime_denoise.cancellation import Cancelled
from gpt_anime_denoise.smoothing import l0_smooth


def test_cpu_l0_smooth_keeps_shape_and_range() -> None:
    rng = np.random.default_rng(0)
    image = rng.random((32, 32, 3))
    result = l0_smooth(image, 0.001)
    assert result.shape == image.shape
    assert result.min() >= 0
    assert result.max() <= 1


def test_stop_callback_cancels_the_loop() -> None:
    image = np.zeros((16, 16, 3), dtype=np.float64)
    with pytest.raises(Cancelled):
        l0_smooth(image, 0.001, stop=lambda: True)

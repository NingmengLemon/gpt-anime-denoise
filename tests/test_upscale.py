import torch
from PIL import Image

from gpt_anime_denoise import upscale as upscale_module
from gpt_anime_denoise.upscale import upscale


class ToyRRDB(torch.nn.Module):
    """A tiny RRDB-shaped network: a trunk convolution, two 2x upsamples and a tail convolution."""

    def __init__(self) -> None:
        super().__init__()
        self.model = torch.nn.Sequential(
            torch.nn.Conv2d(3, 64, 3, padding=1),
            torch.nn.Upsample(scale_factor=2, mode="nearest"),
            torch.nn.Conv2d(64, 64, 3, padding=1),
            torch.nn.Upsample(scale_factor=2, mode="nearest"),
            torch.nn.Conv2d(64, 3, 3, padding=1),
        )


def test_banded_path_matches_output_size(monkeypatch) -> None:
    monkeypatch.setattr(upscale_module, "free_bytes", lambda device: 0.0)
    source = Image.new("RGB", (16, 16), (10, 20, 30))
    result = upscale(ToyRRDB().eval(), source, "cpu")
    assert result.size == (64, 64)

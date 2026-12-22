import torch

from gpt_anime_denoise.segmentation import ISNetDIS


def test_isnet_returns_the_input_spatial_size() -> None:
    network = ISNetDIS().eval()
    with torch.no_grad():
        output = network(torch.zeros(1, 3, 64, 64))
    assert output.shape == (1, 1, 64, 64)

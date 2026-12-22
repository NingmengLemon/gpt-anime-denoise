import argparse

import pytest

from gpt_anime_denoise.cli import build_parser, l0_strength


@pytest.mark.parametrize(("text", "expected"), [("0", 0.0), ("0.001", 0.001), ("2", 2.0)])
def test_l0_strength_accepts_non_negative_finite_values(text: str, expected: float) -> None:
    assert l0_strength(text) == expected


@pytest.mark.parametrize("text", ["-0.1", "nan", "inf"])
def test_l0_strength_rejects_invalid_values(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        l0_strength(text)


def test_parser_defaults_to_the_recommended_method() -> None:
    args = build_parser().parse_args(["image.png"])
    assert args.method == "esrgan60_l0"
    assert args.l0 == pytest.approx(0.001)
    assert args.device is None

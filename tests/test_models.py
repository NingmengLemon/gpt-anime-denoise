from pathlib import Path

import pytest

from gpt_anime_denoise.constants import MODELS
from gpt_anime_denoise.models import DownloadError, fetch, manual_hint, model_path


def test_model_path_finds_a_file_in_a_custom_folder(tmp_path: Path) -> None:
    name = MODELS["esrgan"][0]
    target = tmp_path / name
    target.write_bytes(b"placeholder")
    assert model_path("esrgan", tmp_path) == target


def test_model_path_returns_none_when_missing(tmp_path: Path) -> None:
    assert model_path("esrgan", tmp_path) is None


def test_fetch_rejects_a_bad_hash_without_network(tmp_path: Path) -> None:
    name = MODELS["esrgan"][0]
    (tmp_path / name).write_bytes(b"not the real model")
    with pytest.raises(DownloadError, match="SHA-256"):
        fetch("esrgan", tmp_path)


def test_manual_hint_names_the_file_and_folder(tmp_path: Path) -> None:
    hint = manual_hint("esrgan", tmp_path)
    assert MODELS["esrgan"][0] in hint
    assert str(tmp_path.resolve()) in hint

"""Configuration for the Streamlit web app."""

from __future__ import annotations

import os
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

from ..constants import PROJECT_ROOT

APP_TITLE = "Anime Denoise"
PORT = 7865

WEB_PACKAGE = "gpt_anime_denoise.web"
APP_RESOURCE: Traversable = resources.files(WEB_PACKAGE).joinpath("app.py")
_ICON_RESOURCE: Traversable = resources.files(f"{WEB_PACKAGE}.assets").joinpath("icon.ico")


def icon_bytes() -> bytes:
    """The application icon, read through importlib.resources so wheels zip-safe too."""
    return _ICON_RESOURCE.read_bytes()


OUTPUT = Path(os.environ.get("ANIME_DENOISE_OUTPUT") or str(PROJECT_ROOT / "outputs"))

# Size guidance, in pixels (file size says little: the same image is a few MB as JPEG and tens of MB as PNG).
RECOMMEND_PIXELS = 10_000_000
WARN_PIXELS = 25_000_000
MAX_PIXELS = 100_000_000

PRESETS: dict[str, dict[str, float]] = {
    "轻柔": {"down": 0.80, "l0": 0.0006},
    "推荐": {"down": 0.60, "l0": 0.001},
    "强力": {"down": 0.45, "l0": 0.0018},
}

PROTECT_MODES: dict[str, str] = {
    "关闭": "none",
    "保护人物（只去背景）": "character",
    "保护背景（只去人物）": "background",
}

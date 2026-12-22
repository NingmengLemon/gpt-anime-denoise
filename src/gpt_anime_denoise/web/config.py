"""Configuration for the Streamlit web app."""

from __future__ import annotations

import os
from pathlib import Path

from ..constants import PROJECT_ROOT

APP_TITLE = "Anime Denoise"
PORT = 7865

WEB_DIR = Path(__file__).resolve().parent
APP_SCRIPT = WEB_DIR / "app.py"
ICON = WEB_DIR / "icon.ico"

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

"""Constants for the local web app that do not require importing torch or PIL."""

from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path

from ..constants import PROJECT_ROOT

APP_ID = "anime-denoise"
PORT = 7865  # fixed, so a second launch just reopens the running app

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = (WEB_DIR / "static").resolve()
PAGE = STATIC_DIR / "index.html"
ICON = STATIC_DIR / "icon.ico"

OUTPUT = Path(os.environ.get("ANIME_DENOISE_OUTPUT") or str(PROJECT_ROOT / "outputs"))
MAX_BYTES = 1024 * 1024 * 1024  # a safety net only; the real limit is MAX_PIXELS
DRAIN_MAX = 2 * 1024 * 1024 * 1024  # an oversized upload up to this size is read and dropped

# Size guidance, in pixels (file size says little: the same image is a few MB as JPEG and tens of MB as PNG).
# Up to RECOMMEND_PIXELS: GPT output sizes, a few seconds. Above it the page notes it; above WARN_PIXELS it warns
# (measured on an RTX 5080 16 GB: 24 MP 25 s, 47 MP 6 min because L0 no longer fits on the GPU), but still processes.
# MAX_PIXELS is a hard limit only because the page keeps several full-size canvases and browsers give up beyond it.
RECOMMEND_PIXELS = 10_000_000
WARN_PIXELS = 25_000_000
MAX_PIXELS = 100_000_000

TOKEN = secrets.token_urlsafe(24)  # injected into the page; every POST must carry it


def _compute_version() -> str:
    """Fingerprint of the backend code: a launch replaces a running copy whose code is older."""
    package_dir = Path(__file__).resolve().parents[1]
    digest = hashlib.sha1()
    for path in sorted(package_dir.rglob("*.py")):
        digest.update(path.relative_to(package_dir).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


VERSION = _compute_version()

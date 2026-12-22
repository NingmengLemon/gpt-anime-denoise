"""Compatibility entry point: run with ``uv run python denoise_app.py`` or ``uv run gpt-anime-denoise-app``."""

from gpt_anime_denoise.web.launcher import main

if __name__ == "__main__":
    main()

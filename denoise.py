"""Compatibility entry point: run with ``uv run python denoise.py`` or use ``uv run gpt-anime-denoise``."""

from gpt_anime_denoise.cli import main

if __name__ == "__main__":
    main()

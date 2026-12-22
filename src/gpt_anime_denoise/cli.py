"""Command-line interface for removing GPT-flavoured noise from images.

Default method (recommended): downscale to 60% -> Real-ESRGAN x4plus anime 6B -> resize back -> L0 smoothing 0.001.
With an NVIDIA GPU both steps run on it (about 2 s for a 1.6 MP image); without one everything runs on the CPU.

  uv run gpt-anime-denoise image.png [more.png ...]            # default method only
  uv run gpt-anime-denoise image.png --all                      # all 7 candidates + a 4x2 comparison sheet
  uv run gpt-anime-denoise ./folder --out ./cleaned             # every image in a folder
  uv run gpt-anime-denoise image.png --l0 0.002                 # stronger L0 (0.001 is only the recommended value)

Outputs keep the input size. Models are downloaded on first use into --models (default: the models folder next to
the project; copies already in ~/.cache/gpt-anime-denoise from older versions are used as they are).
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from .constants import L0, METHODS, MODELS_DIR
from .device import default_device
from .image import IMAGE_EXTS, open_image, save_png
from .models import DownloadError, load_model
from .pipeline import run, sheet


def l0_strength(text: str) -> float:
    """--l0 value. 0 skips L0; below 0 the L0 loop would never end (beta keeps doubling away from beta_max)."""
    lam = float(text)
    if not math.isfinite(lam) or lam < 0:  # also rejects nan and inf
        raise argparse.ArgumentTypeError(
            f"must be a finite number, 0 or more (0 skips L0), got {text}"
        )
    return lam


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("inputs", nargs="+", help="images or folders")
    parser.add_argument("--out", help="output folder (default: <image folder>/<stem>_denoise)")
    parser.add_argument(
        "--all", action="store_true", help="write all 7 candidates and a comparison sheet"
    )
    parser.add_argument("--method", default="esrgan60_l0", choices=METHODS)
    parser.add_argument(
        "--l0",
        type=l0_strength,
        default=L0,
        help="L0 strength for the *_l0 methods (default 0.001; try 0.0005-0.002; 0 skips L0)",
    )
    parser.add_argument("--models", default=str(MODELS_DIR))
    parser.add_argument("--device", choices=["cuda", "mps", "cpu"], default=None)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    device = args.device or default_device()

    files: list[Path] = []
    for path in map(Path, args.inputs):
        if path.is_dir():
            files += sorted(item for item in path.iterdir() if item.suffix.lower() in IMAGE_EXTS)
        else:
            files.append(path)
    methods = METHODS if args.all else [args.method]
    needed = {m.split("60")[0] if "60" in m else m for m in methods if not m.startswith("l0_")}
    try:
        models = {key: load_model(key, Path(args.models), device) for key in sorted(needed)}
    except DownloadError as error:
        raise SystemExit(str(error)) from None

    for path in files:
        source, alpha, icc = open_image(path)
        out = Path(args.out) if args.out else path.parent / f"{path.stem}_denoise"
        out.mkdir(parents=True, exist_ok=True)
        results = run(source, methods, models, device, args.l0)
        for key, image in results.items():
            save_png(image, out / f"{path.stem}_{key}.png", alpha, icc)
        if args.all:
            sheet(source, results, out / f"{path.stem}_sheet.png", args.l0)
        print(f"{path} -> {out}", flush=True)


if __name__ == "__main__":
    main()

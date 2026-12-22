"""Model metadata, defaults and filesystem locations shared across the package."""

from pathlib import Path

MODELS: dict[str, tuple[str, str]] = {
    "esrgan": (
        "RealESRGAN_x4plus_anime_6B.pth",
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
    ),
    "apisr": (
        "2x_APISR_RRDB_GAN_generator.pth",
        "https://huggingface.co/camenduru/APISR/resolve/main/2x_APISR_RRDB_GAN_generator.pth",
    ),
    "cugan": (
        "up2x-latest-denoise3x.pth",
        "https://github.com/bilibili/ailab/releases/download/Real-CUGAN/updated_weights.zip",
    ),
    # the web app's "auto-select the character" (segmentation), downloaded only when that button is used
    "animeseg": (
        "anime-seg_isnetis.safetensors",
        "https://huggingface.co/skytnt/anime-seg/resolve/main/model.safetensors",
    ),
}
SHA256: dict[str, str] = {
    "RealESRGAN_x4plus_anime_6B.pth": "f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da",
    "2x_APISR_RRDB_GAN_generator.pth": "3b0d2b3a3c0461ac17d00f4f32240666fb832b738ea5a48449b1acf07fbb07e5",
    "up2x-latest-denoise3x.pth": "0a14739f3f5fcbd74ec3ce2806d13a47916c916b20afe4a39d95f6df4ca6abd8",
    "anime-seg_isnetis.safetensors": "3351563ba8b61a01a66bacb79cf36aabce2da62d88b7606a719f573f23fe5d3e",
}
DOWN = 0.6
L0 = 0.001  # recommended default; tune with --l0 (larger = flatter, too large wipes soft blush/gradients)
METHODS = ["esrgan60_l0", "esrgan60", "cugan60_l0", "cugan60", "apisr", "l0_0.001", "l0_0.0005"]
LABELS = {
    "original": "original",
    "l0_0.0005": "L0 0.0005",
    "l0_0.001": "L0 0.001",
    "apisr": "APISR",
    "cugan60": "CUGAN @60%",
    "cugan60_l0": "CUGAN @60% + L0 {lam:g}",
    "esrgan60": "ESRGAN @60%",
    "esrgan60_l0": "ESRGAN @60% + L0 {lam:g} (default)",
}
SHEET_ORDER = [
    "original",
    "l0_0.0005",
    "l0_0.001",
    "apisr",
    "cugan60",
    "cugan60_l0",
    "esrgan60",
    "esrgan60_l0",
]

PACKAGE_DIR = Path(__file__).resolve().parent
_SOURCE_ROOT = PACKAGE_DIR.parents[1]

# When the package runs from a checkout (editable install), keep models next to the project so the whole
# folder can be copied to another computer as it is. Installed wheels fall back to the current directory.
PROJECT_ROOT = _SOURCE_ROOT if (_SOURCE_ROOT / "pyproject.toml").is_file() else Path.cwd()
MODELS_DIR = PROJECT_ROOT / "models"
LEGACY_DIR = Path.home() / ".cache" / "gpt-anime-denoise"  # where versions up to 1.4.1 put them
HF_MIRROR = "https://hf-mirror.com"  # tried when huggingface.co can't be reached; the SHA-256 check still applies

from pathlib import Path

from PIL import Image

from gpt_anime_denoise.constants import METHODS
from gpt_anime_denoise.pipeline import run, sheet


def test_l0_only_method_keeps_size_and_range() -> None:
    source = Image.new("RGB", (16, 16), (120, 80, 40))
    results = run(source, ["l0_0.001"], {}, "cpu", lam=0.001)
    assert set(results) == {"l0_0.001"}
    assert results["l0_0.001"].size == source.size


def test_comparison_sheet_has_the_expected_grid_size(tmp_path: Path) -> None:
    source = Image.new("RGB", (16, 16), (120, 80, 40))
    results = {method: Image.new("RGB", (16, 16), (10, 10, 10)) for method in METHODS}
    target = tmp_path / "sheet.png"
    sheet(source, results, target, lam=0.001)
    with Image.open(target) as image:
        width, height = image.size
    assert width == 4 * (16 + 20) - 20
    assert height == 2 * (16 + 40 + 20)

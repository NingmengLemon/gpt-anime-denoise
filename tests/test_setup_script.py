import subprocess
import sys
from pathlib import Path


def test_setup_script_declares_pep723_metadata() -> None:
    script = Path(__file__).resolve().parents[1] / "scripts" / "setup_env.py"
    text = script.read_text(encoding="utf-8")
    assert text.startswith("# /// script\n")
    assert "requires-python" in text
    assert "dependencies = []" in text


def test_setup_script_help_does_not_need_a_network() -> None:
    script = Path(__file__).resolve().parents[1] / "scripts" / "setup_env.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0
    assert "uv sync" in result.stdout

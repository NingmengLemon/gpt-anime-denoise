import io
import threading
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image
from streamlit.testing.v1 import AppTest

from gpt_anime_denoise.web import config, launcher, service

APP = resources.files("gpt_anime_denoise.web").joinpath("app.py")


def _png(
    size: tuple[int, int], mode: str = "RGB", color: tuple[float, ...] = (10, 20, 30)
) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, "PNG")
    return buffer.getvalue()


class ToyRRDB(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.model = torch.nn.Sequential(
            torch.nn.Conv2d(3, 64, 3, padding=1),
            torch.nn.Upsample(scale_factor=2, mode="nearest"),
            torch.nn.Conv2d(64, 64, 3, padding=1),
            torch.nn.Upsample(scale_factor=2, mode="nearest"),
            torch.nn.Conv2d(64, 3, 3, padding=1),
        )


def test_decode_rejects_small_and_unreadable_images() -> None:
    with pytest.raises(ValueError, match="16×16"):
        service.decode(_png((8, 8)))
    with pytest.raises(ValueError, match="读不出"):
        service.decode(b"not an image")


def test_decode_rejects_a_truncated_image() -> None:
    valid = _png((64, 64))
    with pytest.raises(ValueError, match=r"不完整|损坏"):
        service.decode(valid[: len(valid) // 2])


def test_normalize_returns_png_and_reports_alpha() -> None:
    data, size, has_alpha = service.normalize(_png((16, 16), "RGBA", (10, 20, 30, 128)))
    assert data.startswith(b"\x89PNG")
    assert size == (16, 16)
    assert has_alpha is True


def test_packaged_icon_is_read_through_importlib_resources() -> None:
    assert config.icon_bytes().startswith(b"\x00\x00\x01\x00")


def test_blend_original_uses_per_pixel_weights() -> None:
    denoised = Image.new("RGB", (2, 2), (0, 0, 255))
    original = Image.new("RGB", (2, 2), (255, 0, 0))
    weights = np.array([[0.0, 1.0], [0.5, 0.0]], dtype=np.float32)
    mixed = np.asarray(service.blend_original(denoised, original, weights))
    assert mixed[0, 0].tolist() == [0, 0, 255]
    assert mixed[0, 1].tolist() == [255, 0, 0]
    assert mixed[1, 0].tolist() == [128, 0, 128]
    assert mixed[1, 1].tolist() == [0, 0, 255]


@pytest.mark.parametrize(
    ("source", "down", "lam", "protect", "expected"),
    [
        ("photo.png", 0.6, 0.001, "none", "photo_denoise.png"),
        ("photo.png", 0.8, 0.0006, "none", "photo_denoise_s80_l0-0.0006.png"),
        ("a/b.png", 0.6, 0.001, "character", "b_denoise_protect-character-90.png"),
        ("photo.png", 0.6, 0.001, "background", "photo_denoise_protect-background-90.png"),
    ],
)
def test_output_name(source: str, down: float, lam: float, protect: str, expected: str) -> None:
    assert service.output_name(source, down, lam, protect) == expected


def test_output_name_includes_protect_strength() -> None:
    assert (
        service.output_name("photo.png", 0.6, 0.001, "character", 0.5)
        == "photo_denoise_protect-character-50.png"
    )


def test_subject_weights_threshold_direction_and_strength(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mask = np.array([[0.1, 0.2], [0.5, 0.9]], dtype=np.float32)
    monkeypatch.setattr("gpt_anime_denoise.segmentation.character_mask", lambda *args: mask)
    monkeypatch.setattr(service, "get_segmenter", lambda: object())
    source = Image.new("RGB", (2, 2))

    weights, share = service._subject_weights(source, None, "character", 0.9)
    assert share == pytest.approx(0.425)
    np.testing.assert_allclose(weights, [[0.0, 0.18], [0.45, 0.81]], rtol=1e-6, atol=1e-6)

    weights, _ = service._subject_weights(source, None, "background", 0.9)
    np.testing.assert_allclose(weights, [[0.9, 0.72], [0.45, 0.09]], rtol=1e-6, atol=1e-6)


def test_save_output_writes_the_png(tmp_path: Path) -> None:
    target = service.save_output("photo.png", b"png-bytes", tmp_path)
    assert target == tmp_path / "photo.png"
    assert target.read_bytes() == b"png-bytes"


def test_process_caches_super_resolution_without_a_real_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = ToyRRDB().eval()
    monkeypatch.setattr(service, "_models", {"esrgan": model})
    monkeypatch.setattr(service, "_sr_cache", OrderedDict())
    monkeypatch.setattr(service, "DEVICE", "cpu")
    data = _png((16, 16))
    first = service.process(data, down=0.6, lam=0.0)
    assert first.png.startswith(b"\x89PNG")
    assert (first.width, first.height) == (16, 16)
    assert first.cached is False
    second = service.process(data, down=0.6, lam=0.001)
    assert second.cached is True


def test_streamlit_app_renders_without_exceptions() -> None:
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    assert not app.exception
    assert app.title[0].value == "Anime Denoise"
    assert app.file_uploader
    assert "推荐" in app.radio[0].options
    assert "自定义" in app.radio[0].options
    assert "保护人物（只去背景）" in app.selectbox[0].options


def test_streamlit_app_custom_preset_shows_sliders() -> None:
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    app.radio[0].set_value("自定义").run()
    assert not app.exception
    assert [slider.label for slider in app.slider] == ["预缩比例", "L0 平滑"]


def test_streamlit_app_processes_an_uploaded_image(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data = _png((16, 16))
    result_png = _png((16, 16), "RGB", (40, 50, 60))
    calls: list[tuple[object, ...]] = []

    def fake_process(payload: bytes, **kwargs: object) -> service.ProcessResult:
        calls.append(
            (
                payload,
                kwargs["down"],
                kwargs["lam"],
                kwargs["protect_mode"],
                kwargs["protect_strength"],
            )
        )
        return service.ProcessResult(
            png=result_png,
            width=16,
            height=16,
            has_alpha=False,
            elapsed=0.5,
            cached=False,
        )

    saved = tmp_path / "smoke_denoise.png"
    monkeypatch.setattr(service, "process", fake_process)
    monkeypatch.setattr(service, "save_output", lambda name, png, folder: saved)
    monkeypatch.setattr(config, "OUTPUT", tmp_path)

    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    app.file_uploader[0].set_value(("smoke.png", data, "image/png"))
    app.run()
    assert not app.exception
    button = next(button for button in app.button if button.label == "开始去噪")
    button.click().run()
    assert not app.exception
    assert len(calls) == 1
    assert calls[0][1:] == (0.6, 0.001, "none", 1.0)
    assert any("已自动保存到" in item.value for item in app.success)


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b"ok" if self.path == launcher.HEALTH_PATH else b"missing"
        self.send_response(200 if body == b"ok" else 404)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


def test_launcher_detects_a_running_streamlit_server() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert launcher.server_ready(server.server_port, timeout=2)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_launcher_opens_the_browser_when_the_server_is_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(launcher, "server_ready", lambda port, timeout=0.5: True)
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: opened.append(url))
    launcher.open_browser_when_ready("http://127.0.0.1:7865/", 7865, timeout=1)
    assert opened == ["http://127.0.0.1:7865/"]

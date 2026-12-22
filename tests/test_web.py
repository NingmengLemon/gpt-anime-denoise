import io
import json
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image

from gpt_anime_denoise.web import config, runtime
from gpt_anime_denoise.web.server import Handler, Server, safe_name

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def test_static_assets_referenced_by_the_page_exist() -> None:
    html = config.PAGE.read_text(encoding="utf-8")
    references = re.findall(r'(?:src|href)="(/static/[^"]+)"', html)
    assert references
    for reference in references:
        assert (config.STATIC_DIR / reference.removeprefix("/static/")).is_file(), reference
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    assert not re.search(r"\son\w+\s*=", html)


def test_version_is_a_short_fingerprint() -> None:
    assert len(config.VERSION) == 12
    assert config.VERSION.isalnum()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("photo.png", "photo.png"),
        ("photo:1?.png", "photo_1_.png"),
        ("   .png", "image.png"),
    ],
)
def test_safe_name(raw: str, expected: str) -> None:
    assert safe_name(raw) == expected


def _png(
    size: tuple[int, int], mode: str = "RGB", color: tuple[float, ...] = (10, 20, 30)
) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, "PNG")
    return buffer.getvalue()


def test_decode_rejects_small_and_unreadable_images() -> None:
    with pytest.raises(ValueError, match="16×16"):
        runtime.decode(_png((8, 8)))
    with pytest.raises(ValueError, match="读不出"):
        runtime.decode(b"not an image")


def test_normalize_returns_png_and_reports_alpha() -> None:
    data, size, has_alpha = runtime.normalize(_png((16, 16), "RGBA", (10, 20, 30, 128)))
    assert data.startswith(b"\x89PNG")
    assert size == (16, 16)
    assert has_alpha is True


@pytest.fixture
def server() -> Iterator[tuple[Server, str]]:
    instance = Server(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        yield instance, f"http://127.0.0.1:{instance.server_port}"
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join(timeout=5)


def test_page_and_static_assets_are_served(server: tuple[Server, str]) -> None:
    _, base_url = server
    with OPENER.open(f"{base_url}/") as response:
        page = response.read().decode()
        assert config.TOKEN in page
        assert "__TOKEN__" not in page
        assert "Content-Security-Policy" in response.headers
        assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    with OPENER.open(f"{base_url}/static/js/core.js") as response:
        assert response.status == 200
        assert b"ad-token" in response.read()
    with OPENER.open(f"{base_url}/static/app.css") as response:
        assert response.status == 200


def test_api_info_describes_the_app(server: tuple[Server, str]) -> None:
    _, base_url = server
    with OPENER.open(f"{base_url}/api/info") as response:
        info = json.load(response)
    assert info["app"] == "anime-denoise"
    assert info["version"] == config.VERSION
    assert info["seg_ready"] in (True, False)


def test_static_path_traversal_is_rejected(server: tuple[Server, str]) -> None:
    _, base_url = server
    with pytest.raises(urllib.error.HTTPError) as raised:
        OPENER.open(f"{base_url}/static/../config.py")
    assert raised.value.code == 404
    with pytest.raises(urllib.error.HTTPError) as raised:
        OPENER.open(f"{base_url}/static/index.html")
    assert raised.value.code == 404


def test_post_without_token_is_rejected(server: tuple[Server, str]) -> None:
    _, base_url = server
    request = urllib.request.Request(f"{base_url}/api/save", data=_png((16, 16)), method="POST")
    with pytest.raises(urllib.error.HTTPError) as raised:
        OPENER.open(request)
    assert raised.value.code == 403


def test_save_writes_the_png_to_the_output_folder(
    server: tuple[Server, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, base_url = server
    monkeypatch.setattr(config, "OUTPUT", tmp_path)
    request = urllib.request.Request(
        f"{base_url}/api/save?name=test.png",
        data=_png((16, 16)),
        headers={"X-Token": config.TOKEN},
        method="POST",
    )
    with OPENER.open(request) as response:
        payload = json.load(response)
    assert payload["file"] == "test.png"
    assert (tmp_path / "test.png").read_bytes().startswith(b"\x89PNG")


def test_convert_returns_a_normalized_png(server: tuple[Server, str]) -> None:
    _, base_url = server
    request = urllib.request.Request(
        f"{base_url}/api/convert",
        data=_png((16, 16), "RGBA", (10, 20, 30, 128)),
        headers={"X-Token": config.TOKEN},
        method="POST",
    )
    with OPENER.open(request) as response:
        assert response.read().startswith(b"\x89PNG")
        assert response.headers["X-Size"] == "16x16"
        assert response.headers["X-Alpha"] == "1"

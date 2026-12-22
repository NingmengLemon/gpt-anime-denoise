"""Model download, SHA-256 verification and loading."""

from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from .constants import HF_MIRROR, LEGACY_DIR, MODELS, MODELS_DIR, SHA256

_verified: set[Path] = set()  # model files whose SHA-256 was checked in this run


class DownloadError(RuntimeError):
    """A model could not be downloaded; the message says where to get it by hand and where to put it."""


def model_path(key: str, folder: str | Path = MODELS_DIR) -> Path | None:
    """The model file if it is already there (in folder, or for the default folder also the old ~/.cache), else None."""
    name = MODELS[key][0]
    folder_path = Path(folder)
    directories = [folder_path]
    if folder_path.resolve() == MODELS_DIR.resolve():
        directories.append(LEGACY_DIR)
    for directory in directories:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def manual_hint(key: str, folder: str | Path = MODELS_DIR) -> str:
    name, url = MODELS[key]
    if url.endswith(".zip"):
        what = f"下载 {url}，把压缩包里的 {name} 放进"
    elif url.rsplit("/", 1)[1] != name:
        what = f"下载 {url}，改名为 {name} 放进"
    else:
        what = f"下载 {url} 放进"
    mirror = (
        f"（打不开可以用镜像 {url.replace('https://huggingface.co', HF_MIRROR)}）"
        if url.startswith("https://huggingface.co/")
        else ""
    )
    return f"可以手动{what} {Path(folder).resolve()} 文件夹{mirror}，再重试。"


def fetch(key: str, folder: str | Path = MODELS_DIR) -> Path:
    name, url = MODELS[key]
    found = model_path(key, folder)
    if found:
        # also a file the user put there by hand: check it once per run (~0.3 s for the largest)
        if found not in _verified:
            digest = hashlib.sha256()
            with open(found, "rb") as file:
                for block in iter(lambda: file.read(1 << 22), b""):
                    digest.update(block)
            if digest.hexdigest() != SHA256[name]:
                raise DownloadError(
                    f"{found} 不是正确的模型文件（SHA-256 不符，可能没下载完整或下错了文件）。"
                    f"请删掉它重试；{manual_hint(key, folder)}"
                )
            _verified.add(found)
        return found
    folder_path = Path(folder)
    folder_path.mkdir(parents=True, exist_ok=True)
    urls = [url]
    if url.startswith("https://huggingface.co/"):
        urls.append(url.replace("https://huggingface.co", HF_MIRROR))
    errors: list[str] = []
    for candidate_url in urls:
        print(f"downloading {name} from {candidate_url} ...", flush=True)
        try:
            # timeout applies to each network read, so a dead connection fails instead of hanging; urllib uses the
            # HTTP(S)_PROXY variables or, on Windows, the system proxy
            with urllib.request.urlopen(
                urllib.request.Request(candidate_url, headers={"User-Agent": "gpt-anime-denoise"}),
                timeout=60,
            ) as response:
                data = response.read()
            if candidate_url.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    data = archive.read(next(n for n in archive.namelist() if n.endswith(name)))
        except Exception as error:
            errors.append(f"{candidate_url.split('/')[2]}：{error}")
            continue
        if hashlib.sha256(data).hexdigest() != SHA256[name]:
            errors.append(
                f"{candidate_url.split('/')[2]}：下载的文件校验不符（不完整或被替换），没有保存"
            )
            continue
        tmp = folder_path / (name + ".part")
        tmp.write_bytes(data)
        tmp.replace(folder_path / name)
        return folder_path / name
    raise DownloadError(
        f"模型 {name} 下载失败（{'；'.join(errors)}）。{manual_hint(key, folder_path)}"
    )


def load_model(key: str, folder: str | Path, device: str) -> Any:
    import spandrel

    loaded = spandrel.ModelLoader().load_from_file(str(fetch(key, folder)))
    return loaded.model.to(device).eval()

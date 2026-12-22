"""HTTP server and request handlers for the local web app."""

from __future__ import annotations

import io
import json
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from PIL import Image

from ..cancellation import Cancelled
from ..constants import L0
from . import config, runtime

CSP = (
    "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
)


def safe_name(name: str) -> str:
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(name).stem).strip(" .")[:90] or "image"
    return stem + ".png"


def reveal(path: Path) -> None:
    if os.name == "nt":
        if path.is_file():
            # Explorer wants /select,"<path>". A list argument quotes the whole switch once the path has a space,
            # and Explorer then opens Documents instead. Windows paths cannot contain a double quote.
            subprocess.Popen(f'explorer /select,"{path}"')
        else:
            os.startfile(path.parent if not path.is_dir() else path)
    else:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, str(path if path.is_dir() else path.parent)])


def _static_file(relative: str) -> Path | None:
    candidate = (config.STATIC_DIR / relative).resolve()
    if not candidate.is_relative_to(config.STATIC_DIR) or not candidate.is_file():
        return None
    if candidate.suffix.lower() == ".html":  # only the token-injected page at "/" serves HTML
        return None
    return candidate


def _content_type(path: Path) -> str:
    if path.suffix == ".js":
        return "text/javascript; charset=utf-8"
    if path.suffix == ".css":
        return "text/css; charset=utf-8"
    if path.suffix == ".html":
        return "text/html; charset=utf-8"
    guessed = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"{guessed}; charset=utf-8" if guessed.startswith("text/") else guessed


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def _send(
        self,
        code: int,
        body: bytes,
        ctype: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.close_connection:
            self.send_header("Connection", "close")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _json(self, obj: object, code: int = 200) -> None:
        self._send(
            code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8"
        )

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            page = config.PAGE.read_bytes().replace(b"__TOKEN__", config.TOKEN.encode())
            self._send(200, page, "text/html; charset=utf-8", {"Content-Security-Policy": CSP})
        elif path == "/favicon.ico" and config.ICON.is_file():
            self._send(200, config.ICON.read_bytes(), "image/x-icon")
        elif path == "/api/info":
            self._json(
                {
                    "app": config.APP_ID,
                    "version": config.VERSION,
                    "pid": os.getpid(),
                    "busy": runtime.progress["busy"],
                    "device": runtime.DEVICE_NAME,
                    "gpu_note": runtime.GPU_NOTE,
                    "down": 0.6,
                    "l0": L0,
                    "output": str(config.OUTPUT),
                    "max_bytes": config.MAX_BYTES,
                    "pixels": {
                        "recommend": config.RECOMMEND_PIXELS,
                        "warn": config.WARN_PIXELS,
                        "max": config.MAX_PIXELS,
                    },
                    "seg_ready": runtime.segment_ready(),
                }
            )
        elif path == "/api/progress":
            snapshot = dict(runtime.progress)
            snapshot["elapsed"] = (
                round(time.time() - snapshot["started"], 1) if snapshot["busy"] else 0
            )
            self._json(snapshot)
        elif path.startswith("/static/"):
            target = _static_file(unquote(path[len("/static/") :]))
            if target is None:
                self._send(404, b"not found", "text/plain")
                return
            self._send(200, target.read_bytes(), _content_type(target))
        else:
            self._send(404, b"not found", "text/plain")

    def _allowed(self) -> bool:
        origin = self.headers.get("Origin")
        port = getattr(self.server, "server_port", 0)
        good_origin = origin is None or re.fullmatch(
            rf"http://(127\.0\.0\.1|localhost):{port}", origin
        )
        return bool(good_origin) and secrets.compare_digest(
            self.headers.get("X-Token", ""), config.TOKEN
        )

    def _discard(self) -> None:
        # Read an unwanted request body before answering: a reply sent while the body is still arriving makes
        # Windows reset the connection, and the browser then shows only "Failed to fetch" instead of our message.
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length > config.DRAIN_MAX:
            # not worth reading; answer and close, the page checks the size before sending anyway
            self.close_connection = True
            return
        while length > 0:
            chunk = self.rfile.read(min(length, 1 << 20))
            if not chunk:
                break
            length -= len(chunk)

    def _body(self, limit: int = config.MAX_BYTES) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if not 0 < length <= limit:
            self._discard()
            raise ValueError(
                "图片为空"
                if length <= 0
                else f"图片 {length / 2**20:.0f} MB，超过工具 {limit // 2**20} MB 的上限，请先压缩或裁小再试"
            )
        return self.rfile.read(length)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if not self._allowed():
            self._discard()
            self._json({"error": "页面已过期，请刷新或重新打开工具"}, 403)
            return
        try:
            if parsed.path == "/api/denoise":
                down = min(max(float(query.get("down", ["0.6"])[0]), 0.1), 1.0)
                lam = min(max(float(query.get("l0", [str(L0)])[0]), 0.0), 0.05)
                job = query.get("job", [""])[0][:64]
                try:
                    png, elapsed, (width, height), cached, has_alpha = runtime.process(
                        self._body(), down, lam, job
                    )
                except Cancelled:
                    self._json({"cancelled": True}, 409)
                    return
                self._send(
                    200,
                    png,
                    "image/png",
                    {
                        "X-Elapsed": f"{elapsed:.1f}",
                        "X-Device": runtime.DEVICE_NAME,
                        "X-Size": f"{width}x{height}",
                        "X-SR-Cached": "1" if cached else "0",
                        "X-Alpha": "1" if has_alpha else "0",
                    },
                )
                return
            if parsed.path == "/api/segment":
                png, share = runtime.segment(self._body())
                self._send(200, png, "image/png", {"X-Share": f"{share:.4f}"})
                return
            if parsed.path == "/api/convert":
                png, (width, height), has_alpha = runtime.normalize(self._body())
                self._send(
                    200,
                    png,
                    "image/png",
                    {"X-Size": f"{width}x{height}", "X-Alpha": "1" if has_alpha else "0"},
                )
                return
            if parsed.path == "/api/cancel":
                job = query.get("job", [""])[0][:64]
                if job:
                    runtime.cancelled.add(job)
                    if len(runtime.cancelled) > 200:  # stale ids of jobs that never arrived
                        runtime.cancelled.clear()
                self._json({"ok": True, "running": runtime.progress["job"] == job})
                return
            if parsed.path == "/api/save":
                data = self._body()
                with Image.open(io.BytesIO(data)) as image:
                    if image.format != "PNG":
                        raise ValueError("只能保存 PNG")
                name = safe_name(query.get("name", ["image.png"])[0])
                config.OUTPUT.mkdir(parents=True, exist_ok=True)
                tmp = config.OUTPUT / (name + ".tmp")
                tmp.write_bytes(data)
                tmp.replace(config.OUTPUT / name)
                self._json({"file": name, "dir": str(config.OUTPUT)})
                return
            if parsed.path == "/api/reveal":
                config.OUTPUT.mkdir(parents=True, exist_ok=True)
                name = query.get("name", [""])[0]
                reveal(config.OUTPUT / safe_name(name) if name else config.OUTPUT)
                self._json({"ok": True})
                return
            if parsed.path == "/api/quit":
                self._json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            self._json({"error": "没有这个操作"}, 404)
        except ValueError as error:
            self._json({"error": str(error)}, 400)
        except Exception as error:
            self._json({"error": str(error)}, 500)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows reuse would let two copies share the port

    def server_bind(self) -> None:
        import socket

        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

"""Fast launcher for the local web app, plus the windowless entry point used by the batch file."""

from __future__ import annotations

import json
import os
import signal
import sys
import tempfile
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from . import config

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def running_info() -> dict[str, Any] | None:
    try:
        return json.loads(
            OPENER.open(f"http://127.0.0.1:{config.PORT}/api/info", timeout=1.5).read()
        )
    except Exception:
        return None


def _open_browser() -> None:
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{config.PORT}/")


def _replace_old_instance() -> bool:
    """Return True when an existing app copy serves this launch and no new server is needed."""
    info = running_info()
    if info and info.get("app") == config.APP_ID:
        if info.get("version") == config.VERSION or info.get("busy"):
            _open_browser()
            return True
        try:  # outdated copy from before an update: replace it
            os.kill(int(info["pid"]), signal.SIGTERM)
            time.sleep(0.8)
        except Exception:
            pass
    elif (
        info and "device" in info and "app" not in info
    ):  # first app version (no pid, quit had no token)
        try:
            OPENER.open(
                urllib.request.Request(
                    f"http://127.0.0.1:{config.PORT}/api/quit", data=b"", method="POST"
                ),
                timeout=2,
            )
            time.sleep(0.8)
        except Exception:
            pass
    return False


def serve() -> None:
    # Check for an existing copy before importing the slow torch stack.
    if _replace_old_instance():
        return
    from .server import Handler, Server

    try:
        server = Server(("127.0.0.1", config.PORT), Handler)
    except (
        OSError
    ):  # started at the same moment as another copy, or the port is taken by something else
        if running_info():
            _open_browser()
            return
        server = Server(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(
        f"Anime Denoise running at {url}  ({runtime_label()}, outputs -> {config.OUTPUT})",
        flush=True,
    )
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()


def runtime_label() -> str:
    from .runtime import DEVICE_NAME

    return DEVICE_NAME


def _show_error(title: str, text: str) -> None:
    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)
    else:
        print(f"{title}\n{text}", file=sys.stderr)


def launch_windowless() -> int:
    """Start the web app in this (windowless pythonw) process; keep a log and show a message box on failure."""
    log = Path(tempfile.gettempdir()) / f"anime-denoise-{os.getpid()}.log"
    file = open(log, "w", encoding="utf-8", buffering=1)
    old_stdout, old_stderr = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = file
    code = 0
    try:
        serve()
    except SystemExit as error:
        if error.code not in (None, 0):
            if not isinstance(error.code, int):
                print(error.code)
            code = error.code if isinstance(error.code, int) else 1
    except BaseException:
        traceback.print_exc()
        code = 1
    finally:
        if code:
            print(f"exit code {code}")
        file.close()
        sys.stdout, sys.stderr = old_stdout, old_stderr
    if code:
        tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-15:])
        _show_error(
            "去噪工具启动失败",
            f"{tail}\n\n完整日志：{log}\n\n看不懂的话，可以把这段信息发到 "
            "https://github.com/CXP-2024/gpt-anime-denoise/issues",
        )
    else:
        log.unlink(missing_ok=True)
    return code


def main() -> None:
    if sys.argv[1:] == ["--launch"]:
        raise SystemExit(launch_windowless())
    serve()


if __name__ == "__main__":
    main()

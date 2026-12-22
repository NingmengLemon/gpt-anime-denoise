"""Console entry point that starts the Streamlit web app."""

from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from contextlib import ExitStack
from importlib import resources

from . import config

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
HEALTH_PATH = "/_stcore/health"


def server_ready(port: int = config.PORT, timeout: float = 0.5) -> bool:
    try:
        with OPENER.open(f"http://127.0.0.1:{port}{HEALTH_PATH}", timeout=timeout) as response:
            return response.status == 200 and response.read().strip() == b"ok"
    except Exception:
        return False


def port_in_use(port: int = config.PORT) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def open_browser_when_ready(url: str, port: int, timeout: float = 60.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server_ready(port):
            webbrowser.open(url)
            return
        time.sleep(0.25)


def main() -> None:
    url = f"http://127.0.0.1:{config.PORT}/"
    if server_ready(config.PORT):
        print(f"Anime Denoise 已在运行：{url}", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        return
    if port_in_use(config.PORT):
        raise SystemExit(
            f"端口 {config.PORT} 已被其他程序占用，请先关闭它，"
            "或修改 web/config.py 与 .streamlit/config.toml 里的端口后再试。"
        )

    import streamlit as st

    if "--no-browser" not in sys.argv:
        threading.Thread(
            target=open_browser_when_ready,
            args=(url, config.PORT),
            daemon=True,
        ).start()
    options = {
        "browser.gatherUsageStats": False,
        "server.address": "127.0.0.1",
        "server.headless": True,
        "server.maxUploadSize": 1024,
        "server.port": config.PORT,
    }
    with ExitStack() as stack:
        script_path = stack.enter_context(resources.as_file(config.APP_RESOURCE))
        st.App(str(script_path)).run(config=options)


if __name__ == "__main__":
    main()

"""Console entry point that starts the Streamlit web app."""

from __future__ import annotations

import sys

from . import config


def main() -> None:
    import streamlit as st

    options = {
        "browser.gatherUsageStats": False,
        "server.address": "127.0.0.1",
        "server.headless": "--no-browser" in sys.argv,
        "server.maxUploadSize": 1024,
        "server.port": config.PORT,
    }
    st.App(str(config.APP_SCRIPT)).run(config=options)


if __name__ == "__main__":
    main()

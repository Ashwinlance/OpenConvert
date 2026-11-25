"""`openconvert-server` entry point."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .settings import Settings


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="openconvert-server")
    ap.add_argument("--host", default="127.0.0.1", help="bind address (default: localhost only)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--static", type=Path, help="built web UI directory (apps/web/dist)")
    a = ap.parse_args(argv)
    overrides = {}
    if a.data_dir:
        overrides["data_dir"] = a.data_dir
    if a.static:
        overrides["static_dir"] = a.static
    settings = Settings.from_env(**overrides)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    import uvicorn

    from .app import create_app
    uvicorn.run(create_app(settings), host=a.host, port=a.port, log_level="info", proxy_headers=False)


if __name__ == "__main__":
    main()

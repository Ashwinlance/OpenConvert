"""Desktop sidecar entry point (frozen with PyInstaller).

    openconvert-sidecar --host 127.0.0.1 --port N --data-dir DIR   -> local server for the Tauri window
    openconvert-sidecar --openconvert-worker                        -> one sandboxed engine task (internal)

The Tauri shell passes the per-launch token and the Host allow-list through environment
variables, never on the command line (other local users could read process arguments).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def _exit_with_parent(pid: str | None) -> None:
    """If the desktop app dies without stopping us (crash, task kill), stop too: no orphan server."""
    if not pid or not pid.isdigit():
        return
    import threading

    def watch() -> None:
        if os.name == "nt":
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            handle = k32.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
            if handle:
                k32.WaitForSingleObject(handle, 0xFFFFFFFF)          # until the parent exits
        else:
            import time
            while True:
                try:
                    os.kill(int(pid), 0)
                except OSError:
                    break
                time.sleep(2)
        os._exit(0)  # workers die with us (Job Object kill-on-close / process group)

    threading.Thread(target=watch, name="oc-parent-watch", daemon=True).start()


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--openconvert-worker":
        from openconvert.worker import main as worker_main
        sys.exit(worker_main())

    bundle = _bundle_dir()
    # Bundled, pinned FFmpeg (ADR-007). PyInstaller keeps the source file name (e.g. ffmpeg-win-x86_64-v7.1.exe).
    bundled = sorted((bundle / "engines").glob("ffmpeg*"))
    if bundled and bundled[0].is_file():
        os.environ.setdefault("OPENCONVERT_FFMPEG", str(bundled[0]))
    web = bundle / "web"
    if (web / "index.html").is_file():
        os.environ.setdefault("OPENCONVERT_SERVER_STATIC_DIR", str(web))
    os.environ.setdefault("OPENCONVERT_SERVER_DESKTOP", "1")
    _exit_with_parent(os.environ.get("OPENCONVERT_PARENT_PID"))

    from openconvert_server.__main__ import main as serve
    serve(sys.argv[1:])


if __name__ == "__main__":
    main()

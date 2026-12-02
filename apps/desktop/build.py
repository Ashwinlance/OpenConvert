"""Build the OpenConvert desktop app.

    python apps/desktop/build.py sidecar        # freeze the Python server (PyInstaller)
    python apps/desktop/build.py app            # build the Tauri shell + bundle the sidecar
    python apps/desktop/build.py all

Everything is built under a SHORT work directory (default %TEMP%\\ocd, override with
OC_DESKTOP_WORK) because Windows' 260-character path limit breaks PyInstaller/Cargo inside
deep checkouts. Results are copied to <repo>/dist/desktop/.
Prerequisites: Python with the core/server deps + PyInstaller, Node (for the UI + Tauri CLI),
Rust (rustup) and, on Windows, the MSVC C++ Build Tools.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "apps" / "desktop"
WORK = Path(os.environ.get("OC_DESKTOP_WORK", Path(os.environ.get("TEMP", "/tmp")) / "ocd"))
OUT = ROOT / "dist" / "desktop"
EXE = ".exe" if os.name == "nt" else ""


def sh(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})}, check=True, shell=(os.name == "nt" and cmd[0] in ("npm", "npx")))


def ffmpeg_dir() -> Path:
    return Path(os.environ.get("OC_FFMPEG_DIR", ROOT / "build" / "ffmpeg-win64"))


def bundled_ffmpeg() -> str:
    """The FFmpeg binary to bundle.

    Default: our reproducible source build (infrastructure/ffmpeg), whose complete Corresponding
    Source we can publish. Its SHA-256 must match the BUILDINFO.txt written by that build.
    OC_FFMPEG_SOURCE=imageio bundles the third-party imageio-ffmpeg/gyan.dev binary instead: for
    development only, because its Corresponding Source is not available
    (docs/release/FFMPEG_SOURCE_DISTRIBUTION.md).
    """
    if os.environ.get("OC_FFMPEG_SOURCE", "selfbuilt") == "imageio":
        import imageio_ffmpeg
        print("WARNING: bundling the third-party imageio-ffmpeg binary: NOT for distribution "
              "(Corresponding Source unavailable)", flush=True)
        return imageio_ffmpeg.get_ffmpeg_exe()
    import hashlib
    exe = ffmpeg_dir() / "ffmpeg.exe"
    info = ffmpeg_dir() / "BUILDINFO.txt"
    if not (exe.exists() and info.exists()):
        raise SystemExit(f"{exe} not found: build it first (infrastructure/ffmpeg/README.md), "
                         "or set OC_FFMPEG_SOURCE=imageio for a development build")
    want = next(line.split(":", 1)[1].strip() for line in info.read_text(encoding="utf-8").splitlines()
                if line.startswith("ffmpeg.exe sha256:"))
    got = hashlib.sha256(exe.read_bytes()).hexdigest()
    if got != want:
        raise SystemExit(f"{exe} does not match its BUILDINFO.txt ({got} != {want})")
    return str(exe)


def build_sidecar() -> Path:
    # The sidecar bundles whatever engines are importable here; PDFium (pypdfium2) is part of the desktop
    # app, so a build without it must fail instead of shipping silently without PDF rendering
    # (found by hosted CI run 46678772334).
    import importlib.util
    if importlib.util.find_spec("pypdfium2") is None:
        raise SystemExit("pypdfium2 is not installed: python -m pip install pypdfium2==4.30.0")
    web = ROOT / "apps" / "web" / "dist"
    if not (web / "index.html").exists():
        sh(["npm", "run", "build"], cwd=ROOT / "apps" / "web")
    ffmpeg = bundled_ffmpeg()
    src = WORK / "sidecar-src"
    shutil.rmtree(src, ignore_errors=True)
    shutil.copytree(DESKTOP / "sidecar", src)
    # import paths: our packages from source (short copies to avoid long paths)
    for name, pkg in (("core", ROOT / "packages" / "core" / "src"), ("server", ROOT / "apps" / "server" / "src")):
        shutil.copytree(pkg, src / "pkgs" / name, ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    env = {"OC_WEB_DIST": str(web), "OC_FFMPEG": ffmpeg,
           "PYTHONPATH": os.pathsep.join([str(src / "pkgs" / "core"), str(src / "pkgs" / "server")])}
    sh([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", str(WORK / "sidecar-dist"),
        "--workpath", str(WORK / "sidecar-build"), "openconvert-sidecar.spec"], cwd=src, env=env)
    out = WORK / "sidecar-dist" / "openconvert-sidecar"
    print("sidecar:", out)
    return out


def start_github_mirror() -> str:
    """Local caching mirror for the bundler's tool downloads (NSIS etc. from github.com).

    Tauri's bundler verifies TLS against a built-in root list, which fails behind TLS-inspecting
    antivirus/proxies. Python verifies against the OS certificate store instead (what the user's
    browser trusts), so we fetch through it — verification stays ON — and hand the files to the
    bundler over loopback via TAURI_BUNDLER_TOOLS_GITHUB_MIRROR.
    """
    import http.server
    import threading
    import urllib.request

    cache = WORK / "github-mirror"

    cache.mkdir(parents=True, exist_ok=True)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(cache), **kw)

        def do_GET(self):  # noqa: N802
            rel = self.path.split("?", 1)[0].lstrip("/")
            # The bundler sends either "<path>" or the full original URL as the path.
            if rel.startswith(("https://", "https:/")):
                rel = rel.split("/", 2)[2] if rel.startswith("https://") else rel.split("/", 1)[1]
                host, _, rel = rel.partition("/")
                if host != "github.com":
                    self.send_error(403, "only github.com is mirrored")
                    return
            if ".." in rel.split("/"):
                self.send_error(400)
                return
            dst = cache / rel
            if not dst.exists():
                try:
                    with urllib.request.urlopen(f"https://github.com/{rel}", timeout=120) as r:  # noqa: S310
                        data = r.read()
                except Exception as e:  # noqa: BLE001
                    self.send_error(502, str(e)[:100])
                    return
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(data)
            self.path = "/" + rel          # serve the cached file with the standard, well-tested handler
            super().do_GET()

        def log_message(self, fmt, *args):
            print("mirror:", fmt % args, flush=True)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}"


def build_app() -> Path:
    cargo_bin = Path.home() / ".cargo" / "bin"
    env = {"PATH": f"{cargo_bin}{os.pathsep}{os.environ['PATH']}", "CARGO_TARGET_DIR": str(WORK / "target")}
    if os.environ.get("OC_GITHUB_MIRROR", "1") == "1":
        env["TAURI_BUNDLER_TOOLS_GITHUB_MIRROR"] = start_github_mirror()
    proj = WORK / "app"
    shutil.rmtree(proj, ignore_errors=True)
    shutil.copytree(DESKTOP, proj, ignore=shutil.ignore_patterns("node_modules", "target", "sidecar", "build.py", "dist"))
    side = WORK / "sidecar-dist" / "openconvert-sidecar"
    if not side.exists():
        raise SystemExit("build the sidecar first: python apps/desktop/build.py sidecar")
    shutil.copytree(side, proj / "src-tauri" / "sidecar")
    # licence texts + notices + source offer, inventoried from this exact build (M5)
    subprocess.run([sys.executable, str(ROOT / "infrastructure" / "licenses" / "collect_desktop.py")], check=True)
    shutil.copytree(ROOT / "build" / "licenses", proj / "src-tauri" / "licenses")
    sh(["npm", "ci", "--no-audit", "--no-fund"], cwd=proj, env=env)
    sh(["npx", "tauri", "build", "--ci"], cwd=proj, env=env)
    bundle = WORK / "target" / "release" / "bundle"
    OUT.mkdir(parents=True, exist_ok=True)
    for f in bundle.rglob("*"):
        if f.suffix.lower() in (".exe", ".msi", ".deb", ".appimage", ".dmg") and f.is_file():
            shutil.copy2(f, OUT / f.name)
            print("installer:", OUT / f.name)
    return OUT


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    WORK.mkdir(parents=True, exist_ok=True)
    if what in ("sidecar", "all"):
        build_sidecar()
    if what in ("app", "all"):
        build_app()

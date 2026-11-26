# PyInstaller spec for the desktop sidecar (onedir: fast start, no self-extraction to %TEMP%).
# Built by apps/desktop/build.py, which sets OC_WEB_DIST and OC_FFMPEG.
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

hidden = (collect_submodules("openconvert") + collect_submodules("openconvert_server")
          + collect_submodules("uvicorn") + ["pypdf", "cryptography"])
datas, binaries = [], []
for pkg in ("pypdfium2", "pypdfium2_raw"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h

web = os.environ["OC_WEB_DIST"]
datas.append((web, "web"))
binaries.append((os.environ["OC_FFMPEG"], "engines"))

a = Analysis(["oc_sidecar.py"], pathex=[], binaries=binaries, datas=datas, hiddenimports=hidden,
             # cv2/imageio*: picked up from the build machine's environment (OpenCV 138 MB; a second
             # copy of FFmpeg in the dev-only imageio_ffmpeg fallback) - the bundled engines/ffmpeg is used.
             # M5 hardening: test/packaging tools and uvicorn extras that OpenConvert never uses
             excludes=["tkinter", "matplotlib", "numpy", "pytest", "_pytest", "IPython", "cv2", "imageio", "imageio_ffmpeg",
                       "setuptools", "pkg_resources", "dotenv", "websockets", "wsproto", "watchfiles", "more_itertools"],
             noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="openconvert-sidecar", console=False,
          upx=False, disable_windowed_traceback=True)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="openconvert-sidecar")

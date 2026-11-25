"""Shared fixtures. Every test file is generated here — no third-party content in the repo."""
from __future__ import annotations

import io
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from openconvert.policy import Policy
from openconvert.registry import Registry
from openconvert.runner import Request, Runner


@pytest.fixture(scope="session")
def registry() -> Registry:
    return Registry.build()


@pytest.fixture(scope="session")
def ffmpeg_exe(registry) -> str:
    info = registry.engines["ffmpeg"]
    if not info.available:
        pytest.skip(f"modern FFmpeg not available: {info.reason}")
    return info.features["exe"]


@pytest.fixture()
def runner(registry, tmp_path) -> Runner:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    return Runner(registry, Policy(task_timeout_s=120, concurrency=2), scratch_root=scratch)


@pytest.fixture()
def run(runner, tmp_path):
    """run(operation, inputs, target=None, **options) -> Job"""
    def _run(operation, inputs, target=None, **options):
        inputs = inputs if isinstance(inputs, list) else [inputs]
        return runner.run(Request(operation, inputs, target, options), tmp_path / "out")
    return _run


# ------------------------------------------------------------------ media generators
@pytest.fixture(scope="session")
def assets(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("assets")


@pytest.fixture(scope="session")
def png_rgba(assets) -> Path:
    im = Image.new("RGBA", (640, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(640):
        d.line([(x, 0), (x, 480)], fill=(x % 256, (x * 3) % 256, 200, 255 if x < 500 else 90))
    d.ellipse((160, 120, 480, 360), fill=(57, 214, 197, 255))
    p = assets / "gradient.png"
    im.save(p)
    return p


@pytest.fixture(scope="session")
def jpg_exif(assets) -> Path:
    exif = Image.Exif()
    exif[0x010F] = "OpenConvertTestCamera"
    exif[0x0112] = 6  # orientation: rotate 90 CW on display
    p = assets / "photo.jpg"
    Image.new("RGB", (300, 200), (200, 80, 40)).save(p, "JPEG", exif=exif, quality=95)
    return p


@pytest.fixture(scope="session")
def gif_anim(assets) -> Path:
    frames = [Image.new("RGB", (120, 80), (i * 50, 255 - i * 50, 90)) for i in range(5)]
    p = assets / "anim.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=100, loop=0)
    return p


def make_pdf(path: Path, pages: int) -> Path:
    ims = [Image.new("RGB", (595, 842), (20 * i % 255, 120, 200)) for i in range(pages)]
    ims[0].save(path, "PDF", save_all=True, append_images=ims[1:], resolution=72)
    return path


@pytest.fixture(scope="session")
def pdf3(assets) -> Path:
    return make_pdf(assets / "three.pdf", 3)


@pytest.fixture(scope="session")
def pdf2(assets) -> Path:
    return make_pdf(assets / "two.pdf", 2)


def _ff(exe: str, *args: str) -> None:
    subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", *args], check=True, timeout=120)


@pytest.fixture(scope="session")
def video(assets, ffmpeg_exe) -> Path:
    p = assets / "clip.mp4"
    _ff(ffmpeg_exe, "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(p))
    return p


@pytest.fixture(scope="session")
def silent_video(assets, ffmpeg_exe) -> Path:
    p = assets / "silent.mp4"
    _ff(ffmpeg_exe, "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=2",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(p))
    return p


@pytest.fixture(scope="session")
def wav(assets, ffmpeg_exe) -> Path:
    p = assets / "tone.wav"
    _ff(ffmpeg_exe, "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100:duration=5", "-ac", "2", str(p))
    return p


@pytest.fixture(scope="session")
def zip_ok(assets) -> Path:
    p = assets / "bundle.zip"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("docs/readme.txt", "hello OpenConvert\n" * 50)
        zf.writestr("data/numbers.csv", "\n".join(map(str, range(1000))))
        zf.writestr("empty/", "")
    return p


@pytest.fixture(scope="session")
def tar_ok(assets) -> Path:
    p = assets / "bundle.tar"
    with tarfile.open(p, "w") as tf:
        data = b"tar member\n" * 10
        ti = tarfile.TarInfo("a/b.txt")
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    return p

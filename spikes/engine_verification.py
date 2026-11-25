"""Phase 1 engine verification spike.

Generates its own synthetic test files (no third-party content), runs real
conversions through each locally available engine, verifies each output by
re-opening / decoding it, and writes machine-readable results.

This is research code, not product code. It exists to back the claims in
docs/research/open-source-engine-research.md with executed evidence.

Usage:  python -I spikes/engine_verification.py [output_dir]
"""
from __future__ import annotations

import io
import json
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

RESULTS: list[dict] = []


def record(engine, operation, src, dst, ok, detail="", started=None):
    RESULTS.append({
        "engine": engine,
        "operation": operation,
        "input": src.name if isinstance(src, Path) else str(src),
        "input_bytes": src.stat().st_size if isinstance(src, Path) and src.exists() else None,
        "output": dst.name if isinstance(dst, Path) else str(dst),
        "output_bytes": dst.stat().st_size if isinstance(dst, Path) and dst.exists() else None,
        "ok": bool(ok),
        "detail": detail,
        "seconds": round(time.perf_counter() - started, 3) if started else None,
    })
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {engine:8} {operation:32} {detail}")


# --------------------------------------------------------------------------- Pillow
def pillow_spikes(work: Path):
    from PIL import Image, ImageDraw, features

    src = work / "gradient.png"
    img = Image.new("RGBA", (1200, 800))
    d = ImageDraw.Draw(img)
    for x in range(1200):
        d.line([(x, 0), (x, 800)], fill=(x % 256, (x * 3) % 256, 200, 255 if x < 900 else 120))
    d.ellipse((300, 200, 900, 600), fill=(57, 214, 197, 255))
    img.save(src)

    targets = {"jpg": "JPEG", "webp": "WEBP", "tiff": "TIFF", "bmp": "BMP", "gif": "GIF", "ico": "ICO"}
    if features.check("avif"):
        targets["avif"] = "AVIF"
    for ext, fmt in targets.items():
        dst = work / f"gradient.{ext}"
        t = time.perf_counter()
        try:
            im = Image.open(src)
            if fmt in ("JPEG", "BMP"):
                # formats without alpha: flatten onto white, as a real converter must
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.getchannel("A"))
                im = bg
            save_kw = {"sizes": [(256, 256), (48, 48), (16, 16)]} if fmt == "ICO" else {}
            im.save(dst, fmt, **save_kw)
            with Image.open(dst) as out:
                out.load()
                ok = out.format == fmt and (fmt == "ICO" or out.size == (1200, 800))
                record("pillow", f"png->{ext}", src, dst, ok, f"{out.format} {out.size} {out.mode}", t)
        except Exception as e:  # noqa: BLE001 - spike records every failure
            record("pillow", f"png->{ext}", src, dst, False, repr(e), t)

    # quality/compression control actually changes output size
    sizes = {}
    rgb = Image.open(src).convert("RGB")
    for q in (95, 60, 25):
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=q, optimize=True)
        sizes[q] = buf.tell()
    record("pillow", "jpeg quality 95/60/25", src, "memory", sizes[95] > sizes[60] > sizes[25], str(sizes))

    # resize keeping aspect ratio
    t = time.perf_counter()
    dst = work / "gradient_w600.png"
    im = Image.open(src)
    im.thumbnail((600, 10_000), Image.Resampling.LANCZOS)
    im.save(dst)
    with Image.open(dst) as out:
        record("pillow", "resize width=600 keep-aspect", src, dst, out.size == (600, 400), str(out.size), t)

    # metadata strip: EXIF written then removed
    t = time.perf_counter()
    exif = Image.Exif()
    exif[0x010F] = "OpenConvertTestCamera"  # Make
    with_exif = work / "exif.jpg"
    rgb.save(with_exif, "JPEG", exif=exif)
    stripped = work / "exif_stripped.jpg"
    Image.open(with_exif).save(stripped, "JPEG")  # no exif kw -> dropped
    had = bool(Image.open(with_exif).getexif())
    has = bool(Image.open(stripped).getexif())
    record("pillow", "strip EXIF metadata", with_exif, stripped, had and not has, f"before={had} after={has}", t)

    # decompression-bomb guard is active by default
    t = time.perf_counter()
    old = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = 400_000  # 960k px > 2x limit -> error
        try:
            Image.open(src).load()
            record("pillow", "decompression-bomb guard", src, "-", False, "no warning raised", t)
        except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
            record("pillow", "decompression-bomb guard", src, "-", True, type(e).__name__, t)
    finally:
        Image.MAX_IMAGE_PIXELS = old
    import warnings  # noqa: F401  (documented: warning at >MAX, error at >2*MAX)
    return src


# --------------------------------------------------------------------------- FFmpeg
def ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def run(cmd, timeout=180):
    # argument list, never shell=True: untrusted names can never become shell syntax
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe(exe, path: Path):
    """Decode the whole file to null; return (ok, duration_s, stream summary)."""
    p = run([exe, "-hide_banner", "-v", "error", "-i", str(path), "-f", "null", "-"])
    info = run([exe, "-hide_banner", "-i", str(path)])  # exits 1 (no output) but prints info
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info.stderr)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None
    streams = re.findall(r"Stream #\S+: (Video|Audio): (\w+)", info.stderr)
    # some encoders (x265 in FFmpeg 4.x) print info lines; only real decode errors fail the check
    clean = not re.search(r"(?i)error|invalid|corrupt|missing", p.stderr)
    return p.returncode == 0 and clean, dur, streams


def ffmpeg_spikes(work: Path):
    exe = ffmpeg_exe()
    if not exe:
        record("ffmpeg", "locate binary", "-", "-", False, "ffmpeg not found")
        return
    ver = run([exe, "-version"]).stdout.splitlines()[0]
    record("ffmpeg", "locate binary", "-", "-", True, ver)

    src = work / "source.mp4"
    t = time.perf_counter()
    p = run([exe, "-y", "-hide_banner", "-v", "error",
             "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=6",
             "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-shortest", str(src)])
    ok, dur, streams = probe(exe, src) if p.returncode == 0 else (False, None, [])
    record("ffmpeg", "generate 720p30 6s test video", "lavfi", src, ok, f"dur={dur} {streams}", t)
    if not ok:
        return

    video_jobs = {
        "mp4->webm (vp9/opus)": ("out.webm", ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "35", "-deadline", "realtime",
                                              "-cpu-used", "8", "-c:a", "libopus"]),
        "mp4->mkv (h265/aac)": ("out.mkv", ["-c:v", "libx265", "-preset", "ultrafast", "-crf", "28", "-c:a", "copy"]),
        "mp4->mov (stream copy)": ("out.mov", ["-c", "copy"]),
        "mp4->avi (mpeg4/mp3)": ("out.avi", ["-c:v", "mpeg4", "-q:v", "5", "-c:a", "libmp3lame"]),
        "compress crf28 + 480p": ("small.mp4", ["-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
                                               "-c:a", "aac", "-b:a", "96k"]),
        "fps 30->15": ("fps15.mp4", ["-r", "15", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "copy"]),
        "trim 1.0s..3.5s": ("trim.mp4", ["-ss", "1.0", "-to", "3.5", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac"]),
        "video->gif (palette)": ("out.gif", ["-vf", "fps=10,scale=320:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                                             "-an"]),
    }
    for name, (out, args) in video_jobs.items():
        dst = work / out
        t = time.perf_counter()
        p = run([exe, "-y", "-hide_banner", "-v", "error", "-i", str(src), *args, str(dst)])
        okp, dur2, st2 = probe(exe, dst) if p.returncode == 0 else (False, None, [])
        detail = f"dur={dur2} {st2}" if p.returncode == 0 else p.stderr[-300:]
        if name.startswith("compress"):
            okp = okp and dst.stat().st_size < src.stat().st_size
            detail += f" size {src.stat().st_size}->{dst.stat().st_size}"
        if name.startswith("trim"):
            okp = okp and dur2 is not None and abs(dur2 - 2.5) < 0.2
        record("ffmpeg", name, src, dst, okp, detail, t)

    audio_jobs = {
        "extract mp3 192k": ("a.mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]),
        "extract wav 44.1k stereo": ("a.wav", ["-vn", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2"]),
        "extract flac": ("a.flac", ["-vn", "-c:a", "flac"]),
        "extract ogg vorbis": ("a.ogg", ["-vn", "-c:a", "libvorbis", "-q:a", "5"]),
        "extract m4a aac 128k": ("a.m4a", ["-vn", "-c:a", "aac", "-b:a", "128k"]),
        "extract opus mono 64k": ("a.opus", ["-vn", "-c:a", "libopus", "-b:a", "64k", "-ac", "1"]),
        "loudnorm EBU R128": ("norm.mp3", ["-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "libmp3lame", "-b:a", "128k"]),
    }
    for name, (out, args) in audio_jobs.items():
        dst = work / out
        t = time.perf_counter()
        p = run([exe, "-y", "-hide_banner", "-v", "error", "-i", str(src), *args, str(dst)])
        okp, dur2, st2 = probe(exe, dst) if p.returncode == 0 else (False, None, [])
        okp = okp and dur2 is not None and abs(dur2 - 6.0) < 0.3
        record("ffmpeg", name, src, dst, okp, f"dur={dur2} {st2}" if p.returncode == 0 else p.stderr[-300:], t)

    # corrupted input must fail cleanly (non-zero exit), not hang or produce output
    bad = work / "corrupt.mp4"
    bad.write_bytes(src.read_bytes()[:2048] + b"\x00" * 4096)
    dst = work / "corrupt_out.mp3"
    t = time.perf_counter()
    p = run([exe, "-y", "-hide_banner", "-v", "error", "-i", str(bad), "-vn", str(dst)], timeout=30)
    produced = dst.exists() and dst.stat().st_size > 0
    record("ffmpeg", "corrupted input rejected", bad, dst, p.returncode != 0 and not produced,
           f"exit={p.returncode} produced={produced}", t)


# --------------------------------------------------------------------------- pypdf
def pdf_spikes(work: Path, png: Path):
    from PIL import Image
    from pypdf import PdfReader, PdfWriter

    t = time.perf_counter()
    pages = []
    for color in [(16, 24, 39), (57, 214, 197), (96, 165, 250)]:
        pages.append(Image.new("RGB", (1240, 1754), color))
    src = work / "three_pages.pdf"
    pages[0].save(src, "PDF", save_all=True, append_images=pages[1:], resolution=150)
    n = len(PdfReader(src).pages)
    record("pillow", "images->pdf (3 pages)", png, src, n == 3, f"pages={n}", t)

    t = time.perf_counter()
    merged = work / "merged.pdf"
    w = PdfWriter()
    for f in (src, src):
        w.append(str(f))
    w.write(merged)
    n = len(PdfReader(merged).pages)
    record("pypdf", "merge 3+3 pages", src, merged, n == 6, f"pages={n}", t)

    t = time.perf_counter()
    ok = True
    for i, page in enumerate(PdfReader(src).pages):
        w = PdfWriter()
        w.add_page(page)
        out = work / f"split_{i + 1}.pdf"
        w.write(out)
        ok &= len(PdfReader(out).pages) == 1
    record("pypdf", "split into single pages", src, "split_*.pdf", ok, "3 files", t)

    t = time.perf_counter()
    rotated = work / "rotated.pdf"
    w = PdfWriter(clone_from=str(src))
    w.pages[1].rotate(90)
    w.write(rotated)
    rot = [p.rotation for p in PdfReader(rotated).pages]
    record("pypdf", "rotate page 2 by 90", src, rotated, rot == [0, 90, 0], str(rot), t)

    t = time.perf_counter()
    extracted = work / "pages_1_3.pdf"
    r = PdfReader(src)
    w = PdfWriter()
    for i in (0, 2):
        w.add_page(r.pages[i])
    w.write(extracted)
    record("pypdf", "extract pages 1,3", src, extracted, len(PdfReader(extracted).pages) == 2, "", t)

    t = time.perf_counter()
    locked = work / "locked.pdf"
    w = PdfWriter(clone_from=str(src))
    try:
        w.encrypt(user_password="test-pass", owner_password=None, algorithm="AES-256")
    except Exception as e:  # noqa: BLE001  (AES needs the 'cryptography' package)
        record("pypdf", "protect AES-256 + unlock w/ password", src, locked, False, repr(e), t)
        return
    w.write(locked)
    r = PdfReader(locked)
    enc = r.is_encrypted
    try:
        has_crypto = r.decrypt("test-pass") != 0
        detail = f"encrypted={enc} decrypt={has_crypto}"
    except Exception as e:  # noqa: BLE001  (AES needs the 'cryptography' package)
        has_crypto, detail = False, f"encrypted={enc} decrypt failed: {e!r}"
    record("pypdf", "protect AES-256 + unlock w/ password", src, locked, enc and has_crypto, detail, t)


# --------------------------------------------------------------------------- archives (stdlib)
def archive_spikes(work: Path):
    t = time.perf_counter()
    z = work / "sample.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("docs/readme.txt", "hello OpenConvert\n" * 200)
        zf.writestr("data/numbers.csv", "\n".join(str(i) for i in range(5000)))
    tgz = work / "sample.tar.gz"
    with zipfile.ZipFile(z) as zf, tarfile.open(tgz, "w:gz") as tf:
        for info in zf.infolist():
            data = zf.read(info)
            ti = tarfile.TarInfo(info.filename)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
    with tarfile.open(tgz) as tf:
        names = sorted(tf.getnames())
    record("stdlib", "zip->tar.gz", z, tgz, names == ["data/numbers.csv", "docs/readme.txt"], str(names), t)

    # path traversal: a hostile member name must be detected before extraction
    t = time.perf_counter()
    evil = work / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../../escape.txt", "x")
        zf.writestr("ok.txt", "y")
    dest = (work / "extract").resolve()
    bad = [i.filename for i in zipfile.ZipFile(evil).infolist()
           if not (dest / i.filename).resolve().is_relative_to(dest)]
    record("stdlib", "detect zip path traversal", evil, "-", bad == ["../../escape.txt"], f"rejected={bad}", t)

    # zip bomb heuristic: compression ratio and total expanded size from headers
    t = time.perf_counter()
    bomb = work / "ratio.zip"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("zeros.bin", b"\0" * 50_000_000)
    infos = zipfile.ZipFile(bomb).infolist()
    total = sum(i.file_size for i in infos)
    ratio = total / max(1, sum(i.compress_size for i in infos))
    record("stdlib", "detect high-ratio archive (bomb)", bomb, "-", ratio > 100,
           f"declared={total} ratio={ratio:.0f}x (policy limit 100x)", t)


# --------------------------------------------------------------------------- signatures
def signature_spike(work: Path):
    sigs = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"%PDF-": "pdf", b"PK\x03\x04": "zip",
            b"GIF8": "gif", b"\x1f\x8b": "gzip", b"RIFF": "riff(wav/webp/avi)"}

    def sniff(p: Path):
        head = p.read_bytes()[:16]
        for s, n in sigs.items():
            if head.startswith(s):
                return n
        if head[4:8] == b"ftyp":
            return "isobmff(mp4/mov/m4a/avif/heic)"
        return "unknown"

    t = time.perf_counter()
    disguised = work / "actually_png.pdf"
    disguised.write_bytes((work / "gradient.png").read_bytes())
    got = {p.name: sniff(p) for p in [work / "gradient.png", work / "three_pages.pdf", work / "sample.zip",
                                       work / "source.mp4", disguised] if p.exists()}
    ok = got.get("actually_png.pdf") == "png" and got.get("three_pages.pdf") == "pdf"
    record("stdlib", "magic-byte sniff beats extension", disguised, "-", ok, json.dumps(got), t)


def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/testing/results")
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="oc-spike-") as tmp:
        work = Path(tmp)
        png = pillow_spikes(work)
        ffmpeg_spikes(work)
        pdf_spikes(work, png)
        archive_spikes(work)
        signature_spike(work)
    summary = {
        "host": {"os": platform.platform(), "python": platform.python_version(), "machine": platform.machine()},
        "passed": sum(r["ok"] for r in RESULTS),
        "failed": sum(not r["ok"] for r in RESULTS),
        "results": RESULTS,
    }
    (out_dir / "engine-verification.json").write_text(json.dumps(summary, indent=2))
    print(f"\n{summary['passed']} passed, {summary['failed']} failed -> {out_dir / 'engine-verification.json'}")
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())

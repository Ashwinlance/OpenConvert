"""Unit tests: formats, options, registry matching, page parsing, state machine, FFmpeg argv."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from openconvert import errors as E
from openconvert import formats
from openconvert.engines.base import TaskSpec
from openconvert.engines.ffmpeg import FfmpegAdapter, parse_version
from openconvert.engines.pdf_ops import parse_pages
from openconvert.errors import ConversionError
from openconvert.options import schema, validate
from openconvert.policy import Policy
from openconvert.runner import Job, Request, State


# ------------------------------------------------------------------ formats
@pytest.mark.parametrize("data,expected", [
    (b"\x89PNG\r\n\x1a\n" + b"\0" * 20, "png"),
    (b"\xff\xd8\xff\xe0" + b"\0" * 20, "jpg"),
    (b"GIF89a" + b"\0" * 20, "gif"),
    (b"%PDF-1.7\n" + b"\0" * 20, "pdf"),
    (b"RIFF\0\0\0\0WEBPVP8 " + b"\0" * 20, "webp"),
    (b"RIFF\0\0\0\0WAVEfmt " + b"\0" * 20, "wav"),
    (b"RIFF\0\0\0\0AVI LIST" + b"\0" * 20, "avi"),
    (b"\0\0\0\x1cftypavif" + b"\0" * 20, "avif"),
    (b"\0\0\0\x18ftypheic" + b"\0" * 20, "heic"),
    (b"\0\0\0\x14ftypqt  " + b"\0" * 20, "mov"),
    (b"\0\0\0\x20ftypisom" + b"\0" * 28, "mp4"),
    (b"\x1a\x45\xdf\xa3\x01\0\0\0\x42\x82\x84webm" + b"\0" * 20, "webm"),
    (b"\x1a\x45\xdf\xa3\x01\0\0\0\x42\x82\x88matroska" + b"\0" * 20, "mkv"),
    (b"fLaC" + b"\0" * 20, "flac"),
    (b"ID3\x04" + b"\0" * 20, "mp3"),
    (b"OggS" + b"\0" * 24 + b"OpusHead" + b"\0" * 8, "opus"),
    (b"7z\xbc\xaf\x27\x1c" + b"\0" * 20, "7z"),
    (b"Rar!\x1a\x07\x01\x00" + b"\0" * 20, "rar"),
    (b"#EXTM3U\nhttp://169.254.169.254/latest\n", "txt"),  # playlist = text, never a media input
    (b"hello world, plain text", "txt"),
    (bytes(range(256)) * 4, None),                          # binary garbage stays unknown
    (b"{\\rtf1\\ansi hi}", "rtf"),
    (b"\0" * 60 + b"BOOKMOBI" + b"\0" * 20, "mobi"),
    (b'<?xml version="1.0"?><FictionBook>', "fb2"),
])
def test_sniff(tmp_path, data, expected):
    p = tmp_path / "f.bin"
    p.write_bytes(data)
    assert formats.sniff(p) == expected


def test_sniff_uses_original_name_only_as_tiebreak(tmp_path, png_rgba):
    """Stored uploads/staged inputs have no extension; the original name must still break ties (M3 bug)."""
    stored = tmp_path / "in0"                      # how the runner/server store files
    stored.write_bytes(b"name,qty\nalpha,3\n")
    assert formats.sniff(stored) == "txt"
    assert formats.sniff(stored, "table.csv") == "csv"
    m4a = tmp_path / "in1"
    m4a.write_bytes(b"\0\0\0\x20ftypisom" + b"\0" * 28)
    assert formats.sniff(m4a, "song.m4a") == "m4a" and formats.sniff(m4a, "clip.mov") == "mov"
    stored.write_bytes(png_rgba.read_bytes())
    assert formats.sniff(stored, "table.csv") == "png"   # content still wins over the name


def test_sniff_ignores_extension(tmp_path, png_rgba):
    disguised = tmp_path / "invoice.pdf"
    disguised.write_bytes(png_rgba.read_bytes())
    assert formats.sniff(disguised) == "png"


def test_sniff_office_and_epub_inside_zip(tmp_path):
    import zipfile
    docx = tmp_path / "x.zip"
    with zipfile.ZipFile(docx, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w/>")
    assert formats.sniff(docx) == "docx"
    epub = tmp_path / "y.zip"
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
    assert formats.sniff(epub) == "epub"


@pytest.mark.parametrize("name,stem", [
    ("../../etc/passwd", "passwd"),
    ("C:\\Windows\\evil.exe", "evil"),
    ("a;rm -rf $(whoami).png", "a_rm -rf _whoami"),
    ("....", "file"),
    ("photo.tar.gz", "photo"),
    ("x" * 300 + ".jpg", "x" * 80),
    ("CON.png", "CON_"),
    ("nul.tar.gz", "nul_"),
    ("com1.report.pdf", "com1.report_"),
])
def test_safe_stem(name, stem):
    assert formats.safe_stem(name) == stem


def test_canonical_aliases():
    assert formats.canonical("JPEG") == "jpg"
    assert formats.canonical(".tif") == "tiff"
    assert formats.canonical("nope") is None


# ------------------------------------------------------------------ options
S = schema(q={"type": "integer", "minimum": 1, "maximum": 100, "default": 90},
           mode={"type": "string", "enum": ["a", "b"], "default": "a"},
           flag={"type": "boolean", "default": False},
           pw={"type": "string", "pattern": ".{1,8}"}) | {"required": ["pw"]}


def test_options_defaults_and_coercion():
    assert validate(S, {"q": "75", "flag": "yes", "pw": "x"}) == {"q": 75, "mode": "a", "flag": True, "pw": "x"}


@pytest.mark.parametrize("values", [
    {"q": 0, "pw": "x"}, {"q": 101, "pw": "x"}, {"q": "abc", "pw": "x"}, {"q": True, "pw": "x"},
    {"mode": "-f lavfi", "pw": "x"}, {"unknown": 1, "pw": "x"}, {"q": 50}, {"pw": "123456789"},
    {"flag": "maybe", "pw": "x"},
])
def test_options_rejected(values):
    with pytest.raises(ConversionError) as ei:
        validate(S, values)
    assert ei.value.code == E.INVALID_OPTIONS


# ------------------------------------------------------------------ registry
def test_registry_find(registry):
    cap, tgt = registry.find("convert", ["png"], "webp")
    assert cap.engine == "pillow" and tgt == "webp"
    cap, tgt = registry.find("compress", ["jpg"], None)
    assert tgt == "jpg"
    cap, tgt = registry.find("merge", ["pdf", "pdf"], None)
    assert cap.engine == "pypdf" and tgt == "pdf"


@pytest.mark.parametrize("op,fmts,target,code", [
    ("convert", ["png"], "docx", E.UNSUPPORTED_PAIR),
    ("rotate", ["png"], None, E.FORMAT_MISMATCH),
    ("merge", ["pdf"], None, E.INVALID_OPTIONS),
    ("teleport", ["png"], None, E.UNSUPPORTED_PAIR),
    ("rotate", ["pdf", "pdf"], None, E.INVALID_OPTIONS),
])
def test_registry_errors(registry, op, fmts, target, code):
    with pytest.raises(ConversionError) as ei:
        registry.find(op, fmts, target)
    assert ei.value.code == code


def test_capability_options_are_valid_schemas(registry):
    for c in registry.capabilities:
        try:
            validate(c.options, {})
        except ConversionError as e:
            assert e.code == E.INVALID_OPTIONS and "required" in e.message  # only required fields may fail


# ------------------------------------------------------------------ pages
def test_parse_pages():
    assert parse_pages("all", 5) == [0, 1, 2, 3, 4]
    assert parse_pages("1-2, 4", 5) == [0, 1, 3]
    assert parse_pages("4-", 5) == [3, 4]
    assert parse_pages("2,2,1", 5) == [1, 0]
    for bad in ("0", "6", "3-2", ","):
        with pytest.raises(ConversionError):
            parse_pages(bad, 5)


# ------------------------------------------------------------------ state machine
def test_illegal_transition():
    j = Job("x", Request("convert", [Path("a")]))
    with pytest.raises(RuntimeError):
        j.to(State.COMPLETED)


def test_summary_masks_passwords():
    j = Job("x", Request("protect", [Path("a")]))
    j.options = {"password": "hunter2"}
    assert "hunter2" not in json.dumps(j.summary(), default=str)


def test_policy_from_env():
    p = Policy.from_env({"OPENCONVERT_TASK_MEMORY_MB": "512", "OPENCONVERT_ARCHIVE_MAX_RATIO": "50"})
    assert p.task_memory_mb == 512 and p.archive_max_ratio == 50.0


# ------------------------------------------------------------------ ffmpeg argv
@pytest.mark.parametrize("banner,major", [
    ("ffmpeg version 7.1-essentials_build-www.gyan.dev Copyright", 7),
    ("ffmpeg version n6.1.1 Copyright", 6),
    ("ffmpeg version 4.2.2 Copyright", 4),
    ("ffmpeg version N-112233-gabcdef Copyright", 99),
])
def test_ffmpeg_version_parse(banner, major):
    assert parse_version(banner)[1] == major


def _task(**kw):
    base = dict(engine="ffmpeg", operation="convert", inputs=["in0.mp4"], input_formats=["mp4"],
                input_names=["a.mp4"], target="webm", options={}, out_dir="o", out_stem="a")
    base.update(kw)
    return TaskSpec(**base)


def test_ffmpeg_argv_hardening():
    ad = FfmpegAdapter(exe="ffmpeg")
    argv, _ = ad.build_argv(_task(options={"video_codec": "auto", "crf": 30}), Path("s/in0.mp4"),
                            Path("o/a.webm"), True, 4.0)
    assert argv[argv.index("-protocol_whitelist") + 1] == "file,pipe"
    assert "file:" + str(Path("s/in0.mp4")) in argv
    assert "-map_metadata" in argv
    assert "libvpx-vp9" in argv and "libopus" in argv


def test_ffmpeg_rejects_codec_container_mismatch():
    ad = FfmpegAdapter(exe="ffmpeg")
    with pytest.raises(ConversionError) as ei:
        ad.build_argv(_task(options={"video_codec": "h264"}), Path("i"), Path("o"), True, 4.0)
    assert ei.value.code == E.INVALID_OPTIONS


def test_ffmpeg_rejects_bad_trim():
    ad = FfmpegAdapter(exe="ffmpeg")
    with pytest.raises(ConversionError):
        ad.build_argv(_task(target="mp3", options={"start": 5, "end": 2}), Path("i"), Path("o"), True, 10.0)
    with pytest.raises(ConversionError):
        ad.build_argv(_task(target="mp3", options={"start": 50}), Path("i"), Path("o"), True, 10.0)


# ------------------------------------------------------------------ static safety rule
def test_no_shell_true_anywhere():
    """ADR-004: no subprocess call in the product may use a shell."""
    root = Path(__file__).resolve().parents[2] / "packages"
    offenders = []
    for py in root.rglob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "shell" and not (isinstance(kw.value, ast.Constant) and kw.value.value is False):
                        offenders.append(f"{py.name}:{node.lineno}")
                fn = getattr(node.func, "attr", getattr(node.func, "id", ""))
                if fn in ("system", "popen") and getattr(getattr(node.func, "value", None), "id", "") == "os":
                    offenders.append(f"{py.name}:{node.lineno} os.{fn}")
    assert not offenders, offenders

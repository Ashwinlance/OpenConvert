"""Real RAR extraction against libarchive's public fixtures (tests/fixtures/rar, BSD-2-Clause),
plus malformed/hostile archive cases and graceful behaviour when the engine is missing.

Expected contents were established independently with `7z l -slt` (see docs/release).
RAR tests skip where 7-Zip with the RAR codec is not installed (Windows host); they run in
the Docker test image.
"""
from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import pytest
from openconvert import errors as E
from openconvert.engines import sevenzip as sevenzip_mod
from openconvert.engines.archive import ArchiveAdapter
from openconvert.engines.sevenzip import SevenZipAdapter
from openconvert.errors import ConversionError
from openconvert.registry import Registry
from openconvert.runner import State

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "rar"


@pytest.fixture()
def rar(registry):
    info = registry.engines["7zip"]
    if not info.available or not info.features.get("rar"):
        pytest.skip(f"7-Zip with RAR support not available: {info.reason or 'no RAR codec'}")


def ok(job):
    assert job.state == State.COMPLETED, (job.error_code, job.error)
    return job.outputs[0]


def tree(root: Path) -> dict[str, int]:
    return {p.relative_to(root).as_posix(): p.stat().st_size for p in root.rglob("*") if p.is_file()}


def no_links(root: Path) -> bool:
    return not any(p.is_symlink() for p in root.rglob("*"))


# ------------------------------------------------------------------ valid archives
@pytest.mark.parametrize("name,expected", [
    ("test_read_format_rar5_stored.rar", {"helloworld.txt": 29}),
    ("test_read_format_rar5_compressed.rar", {"test.bin": 1200}),
    ("test_read_format_rar5_blake2.rar", {"cebula.txt": 814}),
    ("test_read_format_rar5_multiple_files.rar", None),
    ("test_read_format_rar5_multiple_files_solid.rar", None),
    ("test_read_format_rar5_stored_manyfiles.rar", None),
    ("test_read_format_rar5_win32.rar", None),
    ("test_read_format_rar_unicode.rar", None),
    ("test_read_format_rar_subblock.rar", {"test.txt": 20}),
])
def test_rar_extracts(rar, run, name, expected):
    out = ok(run("extract", FIX / name, "directory"))
    files = tree(out.path)
    assert files and no_links(out.path)
    if expected:
        assert files == expected
    assert out.observed["members"] == len(files)


def test_rar5_stored_content(rar, run):
    out = ok(run("extract", FIX / "test_read_format_rar5_stored.rar", "directory"))
    assert (out.path / "helloworld.txt").read_bytes().startswith(b"hello")


def test_rar_to_zip_and_7z(rar, run):
    z = ok(run("convert", FIX / "test_read_format_rar5_multiple_files.rar", "zip"))
    with zipfile.ZipFile(z.path) as zf:
        names = sorted(zf.namelist())
        assert names[:3] == ["test1.bin", "test2.bin", "test3.bin"]
        assert all(len(zf.read(n)) == 4096 for n in names[:3])
    s = ok(run("convert", FIX / "test_read_format_rar5_compressed.rar", "7z"))
    assert s.observed["members"] == 1


def test_disguised_rar_detected_by_content(rar, run, tmp_path):
    fake = tmp_path / "holiday-photos.zip"
    fake.write_bytes((FIX / "test_read_format_rar5_stored.rar").read_bytes())
    job = run("extract", fake, "directory")
    assert job.inputs[0].detected == "rar" and job.state == State.COMPLETED


# ------------------------------------------------------------------ links (must never reach disk)
@pytest.mark.parametrize("name", ["test_read_format_rar5_symlink.rar", "test_read_format_rar5_hardlink.rar"])
def test_rar5_links_rejected_before_extraction(rar, run, name):
    job = run("extract", FIX / name, "directory")
    assert job.state == State.FAILED and job.error_code == E.UNSAFE_ARCHIVE and not job.outputs


def test_rar4_unflagged_symlink_never_becomes_a_link(rar, run):
    """7-Zip's listing does NOT mark the RAR4 'testlink' entry as a link (verified in M5).
    Whatever 7-Zip does on extraction, no symlink may survive into the output."""
    job = run("extract", FIX / "test_read_format_rar.rar", "directory")
    if job.state == State.COMPLETED:
        out = job.outputs[0].path
        assert no_links(out)
        assert (out / "testlink").is_file()           # stored as a plain file, not a link
    else:
        assert job.error_code == E.UNSAFE_ARCHIVE and not job.outputs


# ------------------------------------------------------------------ encryption
@pytest.mark.parametrize("name", ["test_read_format_rar_encryption_data.rar",
                                  "test_read_format_rar_encryption_header.rar",
                                  "test_read_format_rar_encryption_partially.rar"])
def test_rar_encryption(rar, run, name):
    job = run("extract", FIX / name, "directory")
    assert job.error_code == E.PASSWORD_REQUIRED and not job.outputs
    job = run("extract", FIX / name, "directory", password="definitely-wrong")
    assert job.error_code == E.WRONG_PASSWORD and not job.outputs
    assert "definitely-wrong" not in str(job.summary())


# ------------------------------------------------------------------ malformed
def test_truncated_rar5_fails_cleanly(rar, run):
    job = run("extract", FIX / "test_read_format_rar5_truncated_huff.rar", "directory")
    assert job.state == State.FAILED and job.error_code == E.INPUT_CORRUPT and not job.outputs


def test_rar_without_end_marker(rar, run):
    job = run("extract", FIX / "test_read_format_rar_noeof.rar", "directory")
    assert job.state in (State.COMPLETED, State.FAILED)
    if job.state == State.COMPLETED:
        assert tree(job.outputs[0].path) == {"test.txt": 20}
    else:
        assert job.error_code == E.INPUT_CORRUPT and not job.outputs


def test_garbage_after_rar_signature(rar, run, tmp_path):
    bad = tmp_path / "bad.rar"
    bad.write_bytes(b"Rar!\x1a\x07\x01\x00" + os.urandom(4000))
    job = run("extract", bad, "directory")
    assert job.state == State.FAILED and job.error_code == E.INPUT_CORRUPT and not job.outputs


# ------------------------------------------------------------------ unexpected contents (all engines)
def test_nested_archive_is_not_recursively_extracted(run, tmp_path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as zf:
        zf.writestr("deep/secret.txt", "x" * 100)
    outer = tmp_path / "outer.zip"
    with zipfile.ZipFile(outer, "w") as zf:
        zf.writestr("inner.zip", inner.getvalue())
        zf.writestr("run-me.exe", b"MZ\x90\x00" + b"\0" * 60)   # stored as inert bytes, never executed
    out = ok(run("extract", outer, "directory"))
    assert sorted(tree(out.path)) == ["inner.zip", "run-me.exe"]
    assert not (out.path / "deep").exists()


def test_zip_with_duplicate_member_names(run, tmp_path):
    z = tmp_path / "dup.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("same.txt", "first")
        zf.writestr("same.txt", "second")
    job = run("extract", z, "directory")
    assert job.state == State.FAILED and not job.outputs      # never silently overwrite


def test_zip_member_with_backslash_traversal(run, tmp_path):
    z = tmp_path / "win.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("..\\..\\evil.txt", "x")
    job = run("extract", z, "directory")
    assert job.error_code == E.UNSAFE_ARCHIVE and not job.outputs


# ------------------------------------------------------------------ missing engine
def test_missing_7zip_is_reported_gracefully(monkeypatch, tmp_path):
    monkeypatch.setattr(sevenzip_mod, "find_exe", lambda *a, **k: None)
    reg = Registry.build([ArchiveAdapter(), SevenZipAdapter()])
    info = reg.engines["7zip"]
    assert not info.available and "not installed" in info.reason
    with pytest.raises(ConversionError) as ei:
        reg.find("extract", ["rar"], "directory")
    assert ei.value.code == E.FORMAT_MISMATCH            # RAR is simply not offered; nothing crashes
    assert "rar" not in reg.targets("zip").get("convert", [])


def test_rar_probe_requires_a_decoder_not_just_the_format():
    """M5 regression: Debian's DFSG 7zip lists the RAR *format* but has no RAR *codecs*."""
    from openconvert.engines.sevenzip import rar_decoder_available
    formats_only = ("Formats:\n 0 K  Rar      rar r00   R a r ! 1A 07 00\n 0 K  Rar5     rar r00\n"
                    "\nCodecs:\n 0 D     21 LZMA2\n 0 D 30101 LZMA\n\nHashers:\n 4 CRC32\n")
    with_codecs = formats_only.replace(" 0 D 30101 LZMA\n", " 0 D 30101 LZMA\n 0 D 40301 Rar1\n 0 D 40305 Rar5\n")
    assert rar_decoder_available(formats_only) is False
    assert rar_decoder_available(with_codecs) is True
    assert rar_decoder_available("") is False

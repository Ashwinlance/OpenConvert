"""In-process tests of the worker-side modules (pillow_ops, pdf_ops, archive_ops, worker, cli).

Production always runs these inside the sandboxed subprocess; here they are called
directly so their branches are exercised and measured by coverage.
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from openconvert import cli, worker
from openconvert import errors as E
from openconvert.engines import archive_ops, pdf_ops, pillow_ops
from openconvert.errors import ConversionError
from openconvert.policy import Policy

P = Policy()
NOP = lambda f: None  # noqa: E731


def req(op, inputs, fmts, target, out, **options):
    out.mkdir(exist_ok=True)
    return {"operation": op, "inputs": [str(i) for i in inputs], "input_formats": fmts,
            "input_names": [Path(i).name for i in inputs], "target": target, "options": options,
            "out_dir": str(out), "out_stem": "o"}


# ------------------------------------------------------------------ pillow_ops
def test_pillow_ops_paths(png_rgba, jpg_exif, gif_anim, tmp_path):
    base = dict(quality=80, width=0, height=0, fit="contain", background="#000000", auto_orient=True,
                strip_metadata=True, keep_animation=True)
    for target in ("jpg", "gif", "png", "tiff", "ico", "bmp", "webp"):
        r = pillow_ops.run(req("convert", [png_rgba], ["png"], target, tmp_path / target, **base), P, NOP)
        o = r["outputs"][0]
        pillow_ops.verify({"path": o["path"], "fmt": o["fmt"], "expect": o["expect"]}, P, NOP)
    r = pillow_ops.run(req("compress", [jpg_exif], ["jpg"], "jpg", tmp_path / "c", **{**base, "height": 50}), P, NOP)
    assert r["outputs"][0]["expect"]["size"] == [33, 50]  # orientation applied first: 200x300 -> 33x50
    r = pillow_ops.run(req("convert", [gif_anim], ["gif"], "gif", tmp_path / "g", **base), P, NOP)
    assert r["outputs"][0]["expect"]["frames"] == 5
    r = pillow_ops.run(req("images-to-pdf", [png_rgba, jpg_exif], ["png", "jpg"], "pdf", tmp_path / "p", dpi=100), P, NOP)
    o = r["outputs"][0]
    assert pillow_ops.verify({"path": o["path"], "fmt": "pdf", "expect": o["expect"]}, P, NOP)["observed"]["pages"] == 2


def test_pillow_verify_detects_mismatch(png_rgba):
    with pytest.raises(ConversionError) as ei:
        pillow_ops.verify({"path": str(png_rgba), "fmt": "png", "expect": {"size": [1, 1]}}, P, NOP)
    assert ei.value.code == E.OUTPUT_INVALID
    with pytest.raises(ConversionError):
        pillow_ops.verify({"path": str(png_rgba), "fmt": "png", "expect": {"format": "JPEG"}}, P, NOP)


def test_pillow_verify_detects_leftover_metadata(jpg_exif):
    with pytest.raises(ConversionError) as ei:
        pillow_ops.verify({"path": str(jpg_exif), "fmt": "jpg", "expect": {"no_exif": True}}, P, NOP)
    assert "Make" in ei.value.message


def test_pillow_verify_unreadable(tmp_path):
    bad = tmp_path / "x.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\nnope")
    with pytest.raises(ConversionError):
        pillow_ops.verify({"path": str(bad), "fmt": "png", "expect": {}}, P, NOP)


# ------------------------------------------------------------------ pdf_ops
def test_pdf_ops_paths(pdf3, pdf2, tmp_path):
    def go(op, inputs, **o):
        out = pdf_ops.run(req(op, inputs, ["pdf"] * len(inputs), "pdf", tmp_path / op, **o), P, NOP)["outputs"]
        for x in out:
            pdf_ops.verify({"path": x["path"], "fmt": "pdf", "expect": x["expect"]}, P, NOP)
        return out
    assert go("merge", [pdf3, pdf2])[0]["expect"]["pages"] == 5
    assert len(go("split", [pdf3], mode="each")) == 3
    assert len(go("split", [pdf3], mode="ranges", ranges="1;2-3")) == 2
    assert go("rotate", [pdf3], angle=180, pages="1-2")[0]["expect"]["rotations"] == [180, 180, 0]
    assert go("extract-pages", [pdf3], pages="2")[0]["expect"]["pages"] == 1
    assert go("remove-pages", [pdf3], pages="2")[0]["expect"]["pages"] == 2
    locked = go("protect", [pdf3], password="pw")[0]["path"]
    out = pdf_ops.run(req("unlock", [locked], ["pdf"], "pdf", tmp_path / "u", password="pw"), P, NOP)["outputs"][0]
    pdf_ops.verify({"path": out["path"], "fmt": "pdf", "expect": out["expect"]}, P, NOP)
    with pytest.raises(ConversionError) as ei:
        pdf_ops.run(req("split", [pdf3], ["pdf"], "pdf", tmp_path / "x", mode="ranges", ranges=""), P, NOP)
    assert ei.value.code == E.INVALID_OPTIONS
    with pytest.raises(ConversionError):
        pdf_ops.run(req("dance", [pdf3], ["pdf"], "pdf", tmp_path / "d"), P, NOP)


def test_pdf_verify_mismatches(pdf3, tmp_path):
    for expect in ({"pages": 9}, {"encrypted": True}, {"rotations": [90, 0, 0]}):
        with pytest.raises(ConversionError) as ei:
            pdf_ops.verify({"path": str(pdf3), "fmt": "pdf", "expect": expect}, P, NOP)
        assert ei.value.code == E.OUTPUT_INVALID
    junk = tmp_path / "j.pdf"
    junk.write_bytes(b"%PDF-1.4\ngarbage")
    with pytest.raises(ConversionError):
        pdf_ops.verify({"path": str(junk), "fmt": "pdf", "expect": {"pages": 1}}, P, NOP)


def test_pdf_corrupt_input(tmp_path):
    junk = tmp_path / "j.pdf"
    junk.write_bytes(b"%PDF-1.4\n" + b"\0" * 50)
    with pytest.raises(ConversionError) as ei:
        pdf_ops.run(req("rotate", [junk], ["pdf"], "pdf", tmp_path / "o", angle=90, pages="all"), P, NOP)
    assert ei.value.code in (E.INPUT_CORRUPT, E.ENGINE_FAILED)


# ------------------------------------------------------------------ archive_ops
def test_archive_ops_paths(zip_ok, tar_ok, png_rgba, tmp_path):
    for src, fmt in ((zip_ok, "zip"), (tar_ok, "tar")):
        for target in ("zip", "tar", "tgz"):
            o = archive_ops.run(req("convert", [src], [fmt], target, tmp_path / f"{fmt}{target}"), P, NOP)["outputs"][0]
            archive_ops.verify({"path": o["path"], "fmt": target, "expect": o["expect"]}, P, NOP)
    o = archive_ops.run(req("extract", [zip_ok], ["zip"], "directory", tmp_path / "x"), P, NOP)["outputs"][0]
    archive_ops.verify({"path": o["path"], "fmt": "directory", "expect": o["expect"]}, P, NOP)
    o = archive_ops.run(req("archive", [png_rgba, png_rgba], ["png", "png"], "tar", tmp_path / "a"), P, NOP)["outputs"][0]
    assert o["expect"]["members"] == ["gradient-1.png", "gradient.png"]
    with pytest.raises(ConversionError):
        archive_ops.verify({"path": o["path"], "fmt": "tar", "expect": {"members": ["nope"]}}, P, NOP)


def test_archive_encrypted_and_corrupt(tmp_path):
    z = tmp_path / "enc.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("a.txt", "x")
    raw = bytearray(z.read_bytes())
    raw[6] |= 0x1                         # local header: encrypted flag
    cd = raw.rfind(b"PK\x01\x02")
    raw[cd + 8] |= 0x1                    # central directory: encrypted flag
    z.write_bytes(bytes(raw))
    with pytest.raises(ConversionError) as ei:
        archive_ops.run(req("extract", [z], ["zip"], "directory", tmp_path / "o"), P, NOP)
    assert ei.value.code == E.PASSWORD_REQUIRED
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"PK\x03\x04garbage")
    with pytest.raises(ConversionError) as ei:
        archive_ops.run(req("extract", [bad], ["zip"], "directory", tmp_path / "o2"), P, NOP)
    assert ei.value.code == E.INPUT_CORRUPT
    badtar = tmp_path / "bad.tar"
    badtar.write_bytes(b"\0" * 100 + b"ustar" + b"\x01" * 600)
    with pytest.raises(ConversionError):
        archive_ops.run(req("extract", [badtar], ["tar"], "directory", tmp_path / "o3"), P, NOP)


def test_member_size_lie_detected(tmp_path):
    src = io.BytesIO(b"x" * 100)
    with pytest.raises(ConversionError):
        archive_ops._copy_limited(src, io.BytesIO(), declared=10, budget=[10_000])


# ------------------------------------------------------------------ worker entry point
def _worker(monkeypatch, payload: dict) -> dict:
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode())))
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    worker.main()
    line = [x for x in buf.getvalue().splitlines() if x.startswith("@@RESULT ")][-1]
    return json.loads(line[9:])


def test_worker_main(monkeypatch, pdf3, tmp_path):
    from dataclasses import asdict
    pol = asdict(Policy())
    ok = _worker(monkeypatch, {"policy": pol, "kind": "pdf", "action": "run",
                               **req("rotate", [pdf3], ["pdf"], "pdf", tmp_path / "w", angle=90, pages="all")})
    assert ok["outputs"]
    err = _worker(monkeypatch, {"policy": pol, "kind": "pdf", "action": "run",
                                **req("extract-pages", [pdf3], ["pdf"], "pdf", tmp_path / "w2", pages="9")})
    assert err["error"] == E.INVALID_OPTIONS
    boom = _worker(monkeypatch, {"policy": pol, "kind": "nope", "action": "run"})
    assert boom["error"] == E.ENGINE_FAILED
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"not an image")
    bad = _worker(monkeypatch, {"policy": pol, "kind": "pillow", "action": "run",
                                **req("convert", [junk], ["png"], "jpg", tmp_path / "w3")})
    assert bad["error"] == E.INPUT_CORRUPT
    progress_buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", progress_buf)
    worker.progress(1.7)
    assert progress_buf.getvalue().strip() == "@@PROGRESS 1.0000"


# ------------------------------------------------------------------ CLI
def test_cli(png_rgba, pdf3, pdf2, tmp_path, capsys):
    assert cli.main(["engines"]) == 0
    assert "pillow" in capsys.readouterr().out
    assert cli.main(["tools"]) == 0 and "merge" in capsys.readouterr().out
    assert cli.main(["tools", "--json"]) == 0 and json.loads(capsys.readouterr().out)
    assert cli.main(["info", str(png_rgba)]) == 0
    assert json.loads(capsys.readouterr().out)["detected"] == "png"
    unknown = tmp_path / "u.bin"
    unknown.write_bytes(b"???")
    assert cli.main(["info", str(unknown)]) == 2
    capsys.readouterr()
    out = tmp_path / "o"
    assert cli.main(["convert", str(png_rgba), "--to", "webp", "--opt", "quality=50", "-o", str(out)]) == 0
    assert "OK" in capsys.readouterr().out and (out / "gradient.webp").exists()
    assert cli.main(["run", "merge", str(pdf3), str(pdf2), "-o", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["state"] == "completed"
    assert cli.main(["convert", str(png_rgba), str(png_rgba), "--to", "jpg", "-o", str(out)]) == 0
    capsys.readouterr()
    assert cli.main(["convert", str(png_rgba), "--to", "docx", "-o", str(out)]) == 1
    assert "FAIL" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["convert", str(png_rgba), "--to", "jpg", "--opt", "novalue"])

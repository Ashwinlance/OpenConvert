"""Real-engine tests for the M3 engines: LibreOffice, Ghostscript, qpdf, PDFium, Calibre, OCRmyPDF, 7-Zip.

Every test skips (with the probe's reason) when its engine is not installed, so the suite
runs everywhere; the Docker test image has all of them, which is where these are verified.
All fixtures are generated here — no third-party documents.
"""
from __future__ import annotations

import io
import subprocess
import zipfile
from pathlib import Path

import pytest
from openconvert import errors as E
from openconvert import formats
from openconvert.runner import State
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter


def need(registry, engine):
    info = registry.engines[engine]
    if not info.available:
        pytest.skip(f"{engine}: {info.reason}")
    return info


def ok(job):
    assert job.state == State.COMPLETED, (job.error_code, job.error)
    return job.outputs


def pdf_text(path: Path) -> str:
    return " ".join((p.extract_text() or "") for p in PdfReader(path).pages)


# ------------------------------------------------------------------ fixtures (hand-built, minimal, valid)
def make_docx(path: Path, paragraphs: list[str]) -> Path:
    body = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paragraphs)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",
                   '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   f"<w:body>{body}</w:body></w:document>")
    return path


def make_epub(path: Path, title: str, chapter_text: str) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")  # first and stored, per spec
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf",
                   '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" unique-identifier="id" version="2.0">'
                   '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + title + '</dc:title>'
                   '<dc:language>en</dc:language><dc:identifier id="id">urn:uuid:12345678-1234-1234-1234-123456789abc</dc:identifier></metadata>'
                   '<manifest><item id="c1" href="c1.xhtml" media-type="application/xhtml+xml"/>'
                   '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/></manifest>'
                   '<spine toc="ncx"><itemref idref="c1"/></spine></package>')
        z.writestr("OEBPS/toc.ncx",
                   '<?xml version="1.0"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head/>'
                   f'<docTitle><text>{title}</text></docTitle><navMap><navPoint id="n1" playOrder="1">'
                   '<navLabel><text>Chapter 1</text></navLabel><content src="c1.xhtml"/></navPoint></navMap></ncx>')
        z.writestr("OEBPS/c1.xhtml",
                   '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>c1</title></head>'
                   f"<body><h1>Chapter 1</h1><p>{chapter_text}</p></body></html>")
    return path


@pytest.fixture()
def docx(tmp_path):
    return make_docx(tmp_path / "report.docx", ["OpenConvert test document", "Second paragraph"])


@pytest.fixture()
def epub(tmp_path):
    return make_epub(tmp_path / "book.epub", "OpenConvert Book", "It was a bright cold day in the test suite.")


@pytest.fixture()
def heavy_pdf(tmp_path):
    """A PDF dominated by a large photographic-noise image (compressible by downsampling)."""
    import random
    random.seed(7)
    im = Image.effect_noise((2400, 2400), 60).convert("RGB")
    d = ImageDraw.Draw(im)
    for _ in range(40):
        x, y = random.randrange(2400), random.randrange(2400)
        d.ellipse((x, y, x + 300, y + 300), fill=(random.randrange(255), 120, 200))
    p = tmp_path / "heavy.pdf"
    im.save(p, "PDF", resolution=300)
    return p


def text_image(path: Path, text: str) -> Path:
    im = Image.new("RGB", (1800, 500), "white")
    d = ImageDraw.Draw(im)
    font = None
    for cand in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(cand).exists():
            font = ImageFont.truetype(cand, 120)
            break
    d.text((60, 160), text, fill="black", font=font or ImageFont.load_default(size=120))
    im.save(path, dpi=(300, 300))
    return path


# ------------------------------------------------------------------ LibreOffice
def test_docx_to_pdf_keeps_text(registry, run, docx):
    need(registry, "libreoffice")
    out = ok(run("convert", docx, "pdf"))[0]
    assert out.observed["pages"] >= 1 and "OpenConvert test document" in pdf_text(out.path)


@pytest.mark.parametrize("target", ["odt", "rtf", "txt", "docx"])
def test_docx_to_other_text_formats(registry, run, docx, target):
    need(registry, "libreoffice")
    out = ok(run("convert", docx, target))[0]
    assert formats.sniff(out.path) == target


def test_text_and_spreadsheet_paths(registry, run, tmp_path):
    need(registry, "libreoffice")
    txt = tmp_path / "notes.txt"
    txt.write_text("<html><img src='http://203.0.113.9/x.png'>Plain words, not HTML</html>\n", encoding="utf-8")
    out = ok(run("convert", txt, "docx"))[0]           # imported as plain text: tags stay literal text
    assert formats.sniff(out.path) == "docx"
    csv = tmp_path / "table.csv"
    csv.write_text("name,qty\nalpha,3\nbeta,7\n", encoding="utf-8")
    xlsx = ok(run("convert", csv, "xlsx"))[0]
    assert formats.sniff(xlsx.path) == "xlsx"
    back = ok(run("convert", xlsx.path, "csv"))[0]
    assert back.path.read_text(encoding="utf-8").splitlines()[:3] == ["name,qty", "alpha,3", "beta,7"]
    assert ok(run("convert", xlsx.path, "pdf"))[0].observed["pages"] >= 1


def test_presentation_roundtrip(registry, run, tmp_path, docx):
    info = need(registry, "libreoffice")
    # Build a real .pptx with LibreOffice itself from a flat ODF presentation (fixture only).
    fodp = tmp_path / "slides.fodp"
    fodp.write_text(
        '<?xml version="1.0" encoding="UTF-8"?><office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
        'office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.presentation"><office:body><office:presentation>'
        '<draw:page draw:name="p1"><draw:frame svg:x="2cm" svg:y="2cm" svg:width="20cm" svg:height="4cm"><draw:text-box>'
        '<text:p>OpenConvert slide one</text:p></draw:text-box></draw:frame></draw:page>'
        '<draw:page draw:name="p2"><draw:frame svg:x="2cm" svg:y="2cm" svg:width="20cm" svg:height="4cm"><draw:text-box>'
        '<text:p>Slide two</text:p></draw:text-box></draw:frame></draw:page>'
        '</office:presentation></office:body></office:document>', encoding="utf-8")
    subprocess.run([info.features["exe"], f"-env:UserInstallation={(tmp_path / 'p').as_uri()}", "--headless",
                    "--convert-to", "pptx", "--outdir", str(tmp_path), str(fodp)], check=True, timeout=180,
                   capture_output=True)
    pptx = tmp_path / "slides.pptx"
    assert formats.sniff(pptx) == "pptx"
    pdf = ok(run("convert", pptx, "pdf"))[0]
    assert pdf.observed["pages"] == 2 and "OpenConvert slide one" in pdf_text(pdf.path)
    assert formats.sniff(ok(run("convert", pptx, "odp"))[0].path) == "odp"


def test_corrupt_docx_fails_cleanly(registry, run, tmp_path):
    need(registry, "libreoffice")
    bad = tmp_path / "broken.docx"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<<<not xml")
    job = run("convert", bad, "pdf")
    assert job.state in (State.FAILED, State.COMPLETED)  # LibreOffice may render an empty page; never a crash
    if job.state == State.FAILED:
        assert job.error_code in (E.INPUT_CORRUPT, E.ENGINE_FAILED, E.OUTPUT_INVALID)


# ------------------------------------------------------------------ Ghostscript / qpdf
def test_ghostscript_compress_smaller_same_pages(registry, run, heavy_pdf):
    need(registry, "ghostscript")
    out = ok(run("compress", heavy_pdf, None, level="screen"))[0]
    assert out.observed["pages"] == 1
    assert out.size < heavy_pdf.stat().st_size * 0.5


def test_ghostscript_never_returns_bigger(registry, run, pdf3):
    need(registry, "ghostscript")
    out = ok(run("compress", pdf3, None, level="prepress"))[0]
    assert out.size <= pdf3.stat().st_size


def test_qpdf_repairs_broken_xref(registry, run, pdf3, tmp_path):
    need(registry, "qpdf")
    raw = pdf3.read_bytes()
    cut = raw.rfind(b"xref")
    damaged = tmp_path / "damaged.pdf"
    damaged.write_bytes(raw[:cut] + b"%% xref table lost\n%%EOF\n")
    out = ok(run("repair", damaged))[0]
    assert len(PdfReader(out.path).pages) == 3


# ------------------------------------------------------------------ PDFium
def test_pdf_to_png_single_page_size(registry, run, pdf3):
    need(registry, "pdfium")
    out = ok(run("convert", pdf3, "png", pages="2", dpi=72))[0]
    assert out.fmt == "png" and out.observed["size"] == [595, 842]


def test_pdf_to_jpg_all_pages_bundled(registry, run, pdf3):
    need(registry, "pdfium")
    out = ok(run("convert", pdf3, "jpg", dpi=96))[0]
    assert out.fmt == "zip"
    with zipfile.ZipFile(out.path) as z:
        names = sorted(z.namelist())
        assert names == ["three-p1.jpg", "three-p2.jpg", "three-p3.jpg"]
        assert Image.open(io.BytesIO(z.read(names[0]))).size == (794, 1123)


def test_pdf_render_password(registry, run, pdf3, tmp_path):
    need(registry, "pdfium")
    w = PdfWriter(clone_from=str(pdf3))
    w.encrypt("pw123", algorithm="AES-256")
    locked = tmp_path / "locked.pdf"
    w.write(locked)
    assert run("convert", locked, "png", pages="1").error_code == E.PASSWORD_REQUIRED
    assert run("convert", locked, "png", pages="1", password="nope").error_code == E.WRONG_PASSWORD
    ok(run("convert", locked, "png", pages="1", password="pw123"))


def test_pdf_render_pixel_limit(registry, runner, pdf3, tmp_path):
    need(registry, "pdfium")
    from dataclasses import replace

    from openconvert.runner import Request, Runner
    small = Runner(registry, replace(runner.policy, max_image_pixels=1_000_000), scratch_root=runner.scratch_root)
    job = small.run(Request("convert", [pdf3], "png", {"dpi": 300, "pages": "1"}), tmp_path / "o")
    assert job.error_code == E.RESOURCE_LIMIT


# ------------------------------------------------------------------ Calibre
@pytest.mark.parametrize("target", ["mobi", "azw3", "pdf", "docx", "txt", "fb2"])
def test_epub_conversions(registry, run, epub, target):
    need(registry, "calibre")
    out = ok(run("convert", epub, target))[0]
    if target == "pdf":
        assert "bright cold day" in pdf_text(out.path)
    elif target == "txt":
        assert "bright cold day" in out.path.read_text(encoding="utf-8")
    else:
        assert formats.sniff(out.path) == target


def test_mobi_back_to_epub(registry, run, epub):
    need(registry, "calibre")
    mobi = ok(run("convert", epub, "mobi"))[0]
    back = ok(run("convert", mobi.path, "epub"))[0]
    assert formats.sniff(back.path) == "epub"


# ------------------------------------------------------------------ OCR
def test_ocr_image_becomes_searchable_pdf(registry, run, tmp_path):
    need(registry, "ocrmypdf")
    img = text_image(tmp_path / "scan.png", "OPENCONVERT 2026")
    out = ok(run("ocr", img, None))[0]
    assert out.observed["text_chars"] > 0
    assert "OPENCONVERT" in pdf_text(out.path).upper()


def test_ocr_pdf_scan(registry, run, tmp_path):
    need(registry, "ocrmypdf")
    img = text_image(tmp_path / "scan.png", "SEARCHABLE TEXT")
    pdf = tmp_path / "scan.pdf"
    Image.open(img).save(pdf, "PDF", resolution=300)
    assert pdf_text(pdf).strip() == ""                      # image-only before
    out = ok(run("ocr", pdf, None))[0]
    assert "SEARCHABLE" in pdf_text(out.path).upper()


# ------------------------------------------------------------------ 7-Zip
def _7z(info, *args, cwd):
    subprocess.run([info.features.get("exe") or "7z", *args], cwd=cwd, check=True, capture_output=True, timeout=120)


@pytest.fixture()
def sevenzip(registry):
    info = need(registry, "7zip")
    # Same lookup as the engine (OPENCONVERT_7Z, PATH, Program Files): a 7-Zip that is not on PATH
    # (e.g. official Windows 7-Zip via OPENCONVERT_7Z) must be found by the test helpers too.
    from openconvert.engines.cli import find_exe
    info.features["exe"] = find_exe("OPENCONVERT_7Z", ("7z", "7zz", "7za"), (r"%ProgramFiles%\7-Zip\7z.exe",))
    return info


def test_zip_to_7z_and_back(registry, run, sevenzip, zip_ok):
    out = ok(run("convert", zip_ok, "7z", level=9))[0]
    assert formats.sniff(out.path) == "7z" and out.observed["members"] == 2
    back = ok(run("convert", out.path, "zip"))[0]
    with zipfile.ZipFile(back.path) as z:
        assert sorted(z.namelist()) == ["data/numbers.csv", "docs/readme.txt"]


def test_extract_7z(registry, run, sevenzip, tmp_path):
    src = tmp_path / "src"
    (src / "a").mkdir(parents=True)
    (src / "a" / "one.txt").write_text("one")
    (src / "two.txt").write_text("two")
    _7z(sevenzip, "a", "-t7z", str(tmp_path / "plain.7z"), ".", cwd=src)
    out = ok(run("extract", tmp_path / "plain.7z", "directory"))[0]
    assert (out.path / "a" / "one.txt").read_text() == "one"


def test_encrypted_7z_and_zip(registry, run, sevenzip, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "secret.txt").write_text("classified")
    _7z(sevenzip, "a", "-t7z", "-pS3cret", "-mhe=on", str(tmp_path / "enc.7z"), ".", cwd=src)
    _7z(sevenzip, "a", "-tzip", "-pS3cret", str(tmp_path / "enc.zip"), ".", cwd=src)
    assert run("extract", tmp_path / "enc.7z", "directory").error_code == E.PASSWORD_REQUIRED
    assert run("extract", tmp_path / "enc.7z", "directory", password="wrong").error_code == E.WRONG_PASSWORD
    out = ok(run("extract", tmp_path / "enc.7z", "directory", password="S3cret"))[0]
    assert (out.path / "secret.txt").read_text() == "classified"
    assert run("extract", tmp_path / "enc.zip", "directory").error_code == E.PASSWORD_REQUIRED  # stdlib path
    out = ok(run("extract-encrypted", tmp_path / "enc.zip", "directory", password="S3cret"))[0]
    assert (out.path / "secret.txt").read_text() == "classified"


def test_7z_with_symlink_rejected(registry, run, sevenzip, tmp_path):
    import os
    src = tmp_path / "src"
    src.mkdir()
    (src / "ok.txt").write_text("x")
    try:
        os.symlink("/etc/passwd", src / "link")
    except (OSError, NotImplementedError):
        pytest.skip("cannot create symlinks here")
    _7z(sevenzip, "a", "-t7z", "-snl", str(tmp_path / "link.7z"), ".", cwd=src)
    job = run("extract", tmp_path / "link.7z", "directory")
    assert job.error_code == E.UNSAFE_ARCHIVE and not job.outputs

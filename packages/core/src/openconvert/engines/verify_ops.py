"""Generic output verification. Runs ONLY inside the sandboxed worker process.

The output of a command-line engine is untrusted too (a compromised engine could
emit anything), so it is re-opened here, in a limited process, by an independent
parser: content sniffing for every format plus a deeper parse where we have one.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

from .. import errors as E
from .. import formats
from ..errors import ConversionError

ZIP_CONTAINERS = {"docx", "xlsx", "pptx", "odt", "ods", "odp", "epub"}
TEXTUAL = {"txt", "csv"}
IMAGES = {"jpg", "png", "webp", "gif", "bmp", "tiff", "avif", "ico"}


def _fail(msg: str):
    raise ConversionError(E.OUTPUT_INVALID, msg)


def _pdf_facts(path: Path, want_text: bool) -> dict:
    from pypdf import PdfReader
    try:
        r = PdfReader(path)
        if r.is_encrypted and r.decrypt("") == 0:
            return {"pages": None, "encrypted": True}
        n = len(r.pages)
        facts = {"pages": n, "encrypted": r.is_encrypted}
        if want_text:
            text = "".join((r.pages[i].extract_text() or "") for i in range(min(n, 5)))
            facts["text_chars"] = len(text.strip())  # a count only: document text never leaves the worker
        return facts
    except Exception as e:  # noqa: BLE001
        _fail(f"PDF does not parse: {e}")


def probe(req: dict, policy, progress) -> dict:
    """Facts about an (untrusted) input file, e.g. page count before compression."""
    if req["fmt"] == "pdf":
        try:
            return _pdf_facts(Path(req["path"]), False)
        except ConversionError:
            return {"pages": None}
    return {}


def verify(req: dict, policy, progress) -> dict:
    path, fmt, expect = Path(req["path"]), req["fmt"], req.get("expect", {})
    if fmt == "directory":
        from . import archive_ops
        return archive_ops.verify(req, policy, progress)
    if not path.is_file() or path.stat().st_size == 0:
        _fail("output is missing or empty")
    obs: dict = {"bytes": path.stat().st_size}

    if fmt in ("zip", "tar", "tgz"):
        from . import archive_ops
        return archive_ops.verify(req, policy, progress)
    if fmt == "pdf":
        facts = _pdf_facts(path, bool(expect.get("has_text") or expect.get("report_text")))
        obs.update(facts)
        if facts.get("pages") is None:
            _fail("output PDF is unreadable or unexpectedly encrypted")
        if "pages" in expect and expect["pages"] is not None and facts["pages"] != expect["pages"]:
            _fail(f"expected {expect['pages']} pages, got {facts['pages']}")
        if facts["pages"] < expect.get("min_pages", 1):
            _fail("output PDF has no pages")
        if expect.get("has_text") and facts.get("text_chars", 0) == 0:
            _fail("OCR produced no text layer")
        return {"observed": {k: v for k, v in obs.items() if k != "bytes"}}
    if fmt in IMAGES:
        from PIL import Image
        try:
            with Image.open(path) as im:
                im.load()
                obs.update(format=im.format, size=list(im.size))
        except Exception as e:  # noqa: BLE001
            _fail(f"image does not open: {e}")
        if "size" in expect and obs["size"] != expect["size"]:
            _fail(f"size {obs['size']} != {expect['size']}")
        return {"observed": obs}

    detected = formats.sniff(path)
    obs["detected"] = detected
    if fmt in TEXTUAL:
        if detected not in TEXTUAL:
            _fail(f"expected text output, content looks like {detected}")
    elif detected != fmt:
        _fail(f"expected {fmt} output, content looks like {detected}")
    if fmt in ZIP_CONTAINERS:
        try:
            with zipfile.ZipFile(path) as zf:
                bad = zf.testzip()
                if bad:
                    _fail(f"CRC error in {bad}")
                obs["entries"] = len(zf.infolist())
        except zipfile.BadZipFile as e:
            _fail(f"container is not a valid ZIP: {e}")
    return {"observed": obs}

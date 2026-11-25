"""pypdf operations. Runs ONLY inside the sandboxed worker process."""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.errors import FileNotDecryptedError, PdfReadError

from .. import errors as E
from ..errors import ConversionError


def parse_pages(spec: str, count: int) -> list[int]:
    """'1-3,5,8-' -> zero-based indices, in order, without duplicates. 'all' -> every page."""
    spec = (spec or "all").replace(" ", "").lower()
    if spec == "all":
        return list(range(count))
    out: list[int] = []
    for part in spec.split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = int(a) if a else 1
            end = int(b) if b else count
        else:
            start = end = int(part)
        if start < 1 or end > count or start > end:
            raise ConversionError(E.INVALID_OPTIONS, f"page range {part!r} outside 1-{count}")
        out.extend(i - 1 for i in range(start, end + 1) if i - 1 not in out)
    if not out:
        raise ConversionError(E.INVALID_OPTIONS, "no pages selected")
    return out


def _reader(path: str, password: str | None = None) -> PdfReader:
    try:
        r = PdfReader(path)
    except PdfReadError as e:
        raise ConversionError(E.INPUT_CORRUPT, f"not a readable PDF: {e}") from None
    if r.is_encrypted:
        if not password:
            # Some PDFs are encrypted with an empty user password (owner-restricted only).
            if r.decrypt("") == 0:
                raise ConversionError(E.PASSWORD_REQUIRED, "PDF is password protected; use the unlock tool")
        elif r.decrypt(password) == 0:
            raise ConversionError(E.WRONG_PASSWORD, "password is incorrect")
    try:
        len(r.pages)
    except FileNotDecryptedError:
        raise ConversionError(E.PASSWORD_REQUIRED, "PDF is password protected") from None
    return r


def run(req: dict, policy, progress) -> dict:
    op, o = req["operation"], req["options"]
    out_dir, stem = Path(req["out_dir"]), req["out_stem"]
    outs = []

    def write(w: PdfWriter, name: str, expect: dict):
        dst = out_dir / name
        with open(dst, "wb") as fh:
            w.write(fh)
        outs.append({"path": str(dst), "fmt": "pdf", "expect": expect})

    if op == "merge":
        w = PdfWriter()
        total = 0
        for i, p in enumerate(req["inputs"]):
            r = _reader(p)
            for page in r.pages:
                w.add_page(page)
            total += len(r.pages)
            progress((i + 1) / len(req["inputs"]))
        write(w, f"{stem}.pdf", {"pages": total})
        return {"outputs": outs}

    if op == "unlock":
        r = _reader(req["inputs"][0], o["password"])
        w = PdfWriter(clone_from=r)
        write(w, f"{stem}.pdf", {"pages": len(r.pages), "encrypted": False})
        return {"outputs": outs}

    r = _reader(req["inputs"][0])
    n = len(r.pages)
    if op == "split":
        if o.get("mode", "each") == "each":
            groups = [[i] for i in range(n)]
        else:
            groups = [parse_pages(part, n) for part in o.get("ranges", "").split(";") if part.strip()]
            if not groups:
                raise ConversionError(E.INVALID_OPTIONS, "ranges required, e.g. '1-3;4-6'")
        width = len(str(len(groups)))
        for gi, idx in enumerate(groups):
            w = PdfWriter()
            for i in idx:
                w.add_page(r.pages[i])
            write(w, f"{stem}-part{gi + 1:0{width}d}.pdf", {"pages": len(idx)})
            progress((gi + 1) / len(groups))
    elif op == "rotate":
        sel = set(parse_pages(o.get("pages", "all"), n))
        w = PdfWriter(clone_from=r)
        for i, page in enumerate(w.pages):
            if i in sel:
                page.rotate(int(o["angle"]))
        expected = [((r.pages[i].rotation + (int(o["angle"]) if i in sel else 0)) % 360) for i in range(n)]
        write(w, f"{stem}.pdf", {"pages": n, "rotations": expected})
    elif op in ("extract-pages", "remove-pages"):
        sel = parse_pages(o["pages"], n)
        keep = sel if op == "extract-pages" else [i for i in range(n) if i not in set(sel)]
        if not keep:
            raise ConversionError(E.INVALID_OPTIONS, "this would remove every page")
        w = PdfWriter()
        for i in keep:
            w.add_page(r.pages[i])
        write(w, f"{stem}.pdf", {"pages": len(keep)})
    elif op == "protect":
        w = PdfWriter(clone_from=r)
        w.encrypt(user_password=o["password"], owner_password=None, algorithm="AES-256")
        write(w, f"{stem}.pdf", {"pages": n, "encrypted": True, "password": o["password"]})
    else:
        raise ConversionError(E.UNSUPPORTED_PAIR, f"unknown pdf operation {op}")
    return {"outputs": outs}


def verify(req: dict, policy, progress) -> dict:
    expect = req["expect"]
    try:
        r = PdfReader(req["path"])
        enc = r.is_encrypted
        if enc:
            if not expect.get("password") or r.decrypt(expect["password"]) == 0:
                raise ConversionError(E.OUTPUT_INVALID, "output is encrypted but cannot be opened with the password")
        n = len(r.pages)
        rotations = [p.rotation % 360 for p in r.pages]
    except ConversionError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ConversionError(E.OUTPUT_INVALID, f"output PDF does not parse: {e}") from None
    if "pages" in expect and n != expect["pages"]:
        raise ConversionError(E.OUTPUT_INVALID, f"expected {expect['pages']} pages, got {n}")
    if "encrypted" in expect and enc != expect["encrypted"]:
        raise ConversionError(E.OUTPUT_INVALID, f"expected encrypted={expect['encrypted']}, got {enc}")
    if "rotations" in expect and rotations != expect["rotations"]:
        raise ConversionError(E.OUTPUT_INVALID, f"rotations {rotations} != {expect['rotations']}")
    return {"observed": {"pages": n, "encrypted": enc}}

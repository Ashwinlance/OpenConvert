"""PDF → image rendering with PDFium (pypdfium2). Runs ONLY inside the sandboxed worker."""
from __future__ import annotations

import zipfile
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from .pdf_ops import parse_pages


def run(req: dict, policy, progress) -> dict:
    import pypdfium2 as pdfium

    o, target = req["options"], req["target"]
    out_dir, stem = Path(req["out_dir"]), req["out_stem"]
    try:
        doc = pdfium.PdfDocument(req["inputs"][0], password=o.get("password") or None)
    except pdfium.PdfiumError as e:
        msg = str(e)
        if "password" in msg.lower():
            raise ConversionError(E.PASSWORD_REQUIRED if not o.get("password") else E.WRONG_PASSWORD, msg) from None
        raise ConversionError(E.INPUT_CORRUPT, f"PDF could not be opened: {msg}") from None
    try:
        n = len(doc)
        sel = parse_pages(o.get("pages", "all"), n)
        scale = int(o.get("dpi", 150)) / 72
        files = []
        for k, i in enumerate(sel):
            page = doc[i]
            w, h = page.get_size()
            if (w * scale) * (h * scale) > policy.max_image_pixels:
                raise ConversionError(E.RESOURCE_LIMIT, f"page {i + 1} at {o.get('dpi')} dpi exceeds the pixel limit")
            img = page.render(scale=scale).to_pil()
            name = f"{stem}-p{i + 1:0{len(str(n))}d}.{target}" if len(sel) > 1 else f"{stem}.{target}"
            dst = out_dir / name
            if target == "jpg":
                img.convert("RGB").save(dst, "JPEG", quality=int(o.get("quality", 90)), optimize=True)
            else:
                img.save(dst, "PNG", optimize=True)
            files.append((dst, list(img.size)))
            progress((k + 1) / len(sel))
    finally:
        doc.close()

    if len(files) > 1 and o.get("bundle", True):
        zpath = out_dir / f"{stem}-pages.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as zf:  # images are already compressed
            for f, _ in files:
                zf.write(f, f.name)
                f.unlink()
        return {"outputs": [{"path": str(zpath), "fmt": "zip", "expect": {"members": sorted(f.name for f, _ in files)}}]}
    return {"outputs": [{"path": str(f), "fmt": target, "expect": {"size": size}} for f, size in files]}

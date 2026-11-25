"""End-to-end smoke test of a running self-hosted stack, over HTTP only (like a real user).

    docker compose up -d
    python infrastructure/compose/smoke_test.py http://127.0.0.1:8765

Generates its own files, converts them through the API (processed by the separate worker
container), downloads the results and checks their bytes. Exit code 0 = all checks passed.
"""
from __future__ import annotations

import io
import sys
import time
import zipfile

import httpx
from PIL import Image

H = {"X-OpenConvert-Request": "1"}


def docx_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                   'Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",
                   '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>")
    return buf.getvalue()


def png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (57, 214, 197)).save(buf, "PNG")
    return buf.getvalue()


def main(base: str) -> int:
    c = httpx.Client(base_url=base, timeout=60)
    failures = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
        failures += 0 if cond else 1

    health = c.get("/api/v1/health").json()
    check("health", health.get("status") == "ok", str(health))
    cfg = c.get("/api/v1/config").json()
    check("API runs no conversions itself", cfg.get("workers") == "external", f"workers={cfg.get('workers')}")
    ui = c.get("/")
    check("web UI served", ui.status_code == 200 and "OpenConvert" in ui.text)

    cases = [
        ("report.docx", docx_bytes("Smoke test document"), "convert", "pdf", b"%PDF-"),
        ("picture.png", png_bytes(), "convert", "webp", b"RIFF"),
        ("report.docx", docx_bytes("Second document"), "convert", "odt", b"PK\x03\x04"),
    ]
    for name, data, op, target, magic in cases:
        t0 = time.time()
        f = c.post("/api/v1/files", content=data, headers={**H, "X-Filename": name}).json()
        job = c.post("/api/v1/jobs", json={"operation": op, "file_ids": [f["id"]], "target": target}, headers=H).json()
        for _ in range(600):
            j = c.get(f"/api/v1/jobs/{job['id']}").json()
            if j["status"] in ("completed", "failed", "rejected", "cancelled"):
                break
            time.sleep(0.2)
        ok = j["status"] == "completed"
        body = c.get(j["outputs"][0]["download_url"]).content if ok else b""
        check(f"{name} -> {target}", ok and body.startswith(magic),
              f"{j['status']} engine={j.get('engine')} {time.time() - t0:.1f}s {j.get('error') or ''}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"))

"""Fetch RAR test fixtures from libarchive's public test suite (BSD-2-Clause), pinned to a tag.

    python tests/fixtures/rar/fetch_fixtures.py

No open-source tool can *create* RAR archives, so real RAR extraction is tested against
libarchive's own fixtures. Files are uuencoded upstream; we decode them, write PROVENANCE.md
with source URLs and SHA-256s, and copy libarchive's licence (COPYING) next to them.
"""
from __future__ import annotations

import binascii
import hashlib
import urllib.request
from pathlib import Path

TAG = "v3.7.7"
BASE = f"https://raw.githubusercontent.com/libarchive/libarchive/{TAG}"
NAMES = [
    "test_read_format_rar.rar", "test_read_format_rar5_stored.rar", "test_read_format_rar5_compressed.rar",
    "test_read_format_rar5_multiple_files.rar", "test_read_format_rar5_multiple_files_solid.rar",
    "test_read_format_rar5_stored_manyfiles.rar", "test_read_format_rar5_win32.rar", "test_read_format_rar5_blake2.rar",
    "test_read_format_rar_unicode.rar", "test_read_format_rar_subblock.rar",
    "test_read_format_rar_encryption_data.rar", "test_read_format_rar_encryption_header.rar",
    "test_read_format_rar_encryption_partially.rar",
    "test_read_format_rar_noeof.rar", "test_read_format_rar5_truncated_huff.rar",
    "test_read_format_rar5_symlink.rar", "test_read_format_rar5_hardlink.rar",
]
HERE = Path(__file__).resolve().parent


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "openconvert-fixture-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - fixed https URL, TLS verified
        return r.read()


def uudecode(text: str) -> bytes:
    out = bytearray()
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("begin "))
    for ln in lines[start + 1:]:
        if ln.strip() == "end":
            break
        if not ln or ln == "`":
            continue
        try:
            out += binascii.a2b_uu(ln)
        except binascii.Error:  # tolerate lines with trailing garbage, as uudecode(1) does
            n = (ord(ln[0]) - 32) & 63
            out += binascii.a2b_uu(ln[: ((n + 2) // 3) * 4 + 1])
    return bytes(out)


def main() -> None:
    rows = []
    for name in NAMES:
        url = f"{BASE}/libarchive/test/{name}.uu"
        data = uudecode(fetch(url).decode("ascii"))
        (HERE / name).write_bytes(data)
        rows.append(f"| `{name}` | {len(data)} | `{hashlib.sha256(data).hexdigest()}` | {url} |")
        print(f"{name}: {len(data)} bytes")
    (HERE / "COPYING.libarchive").write_bytes(fetch(f"{BASE}/COPYING"))
    (HERE / "PROVENANCE.md").write_text(
        "# RAR test fixtures\n\n"
        f"Source: libarchive test suite, tag `{TAG}` (https://github.com/libarchive/libarchive). "
        "Licence: libarchive's BSD-2-Clause terms; see `COPYING.libarchive`. Decoded from the upstream "
        "`.uu` files by `fetch_fixtures.py`. Used only as test inputs.\n\n"
        "| File | Bytes | SHA-256 | Upstream |\n|---|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()

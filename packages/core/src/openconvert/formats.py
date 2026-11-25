"""Canonical formats and content-based detection.

Detection reads the file's leading bytes (and, for ZIP/ISO-BMFF/EBML containers,
a little of their structure). The filename extension is only used to break ties
between formats that share a container and cannot be told apart cheaply.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Format:
    id: str
    kind: str          # image | audio | video | pdf | archive | document | ebook
    exts: tuple[str, ...]
    mime: str
    label: str


_F = [
    Format("jpg", "image", ("jpg", "jpeg", "jfif", "jpe"), "image/jpeg", "JPEG"),
    Format("png", "image", ("png",), "image/png", "PNG"),
    Format("webp", "image", ("webp",), "image/webp", "WebP"),
    Format("avif", "image", ("avif",), "image/avif", "AVIF"),
    Format("heic", "image", ("heic", "heif"), "image/heic", "HEIC/HEIF"),
    Format("gif", "image", ("gif",), "image/gif", "GIF"),
    Format("bmp", "image", ("bmp", "dib"), "image/bmp", "BMP"),
    Format("tiff", "image", ("tif", "tiff"), "image/tiff", "TIFF"),
    Format("ico", "image", ("ico",), "image/vnd.microsoft.icon", "ICO"),
    Format("mp4", "video", ("mp4", "m4v"), "video/mp4", "MP4"),
    Format("mov", "video", ("mov", "qt"), "video/quicktime", "QuickTime MOV"),
    Format("mkv", "video", ("mkv",), "video/x-matroska", "Matroska MKV"),
    Format("webm", "video", ("webm",), "video/webm", "WebM"),
    Format("avi", "video", ("avi",), "video/x-msvideo", "AVI"),
    Format("mp3", "audio", ("mp3",), "audio/mpeg", "MP3"),
    Format("wav", "audio", ("wav",), "audio/wav", "WAV"),
    Format("flac", "audio", ("flac",), "audio/flac", "FLAC"),
    Format("ogg", "audio", ("ogg", "oga"), "audio/ogg", "Ogg Vorbis"),
    Format("opus", "audio", ("opus",), "audio/opus", "Opus"),
    Format("m4a", "audio", ("m4a",), "audio/mp4", "M4A (AAC)"),
    Format("aac", "audio", ("aac",), "audio/aac", "AAC (ADTS)"),
    Format("pdf", "pdf", ("pdf",), "application/pdf", "PDF"),
    Format("zip", "archive", ("zip",), "application/zip", "ZIP"),
    Format("tar", "archive", ("tar",), "application/x-tar", "TAR"),
    Format("tgz", "archive", ("tgz", "tar.gz"), "application/gzip", "TAR.GZ"),
    Format("gz", "archive", ("gz",), "application/gzip", "GZIP"),
    Format("7z", "archive", ("7z",), "application/x-7z-compressed", "7-Zip"),
    Format("rar", "archive", ("rar",), "application/vnd.rar", "RAR"),
    Format("docx", "document", ("docx",), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "Word DOCX"),
    Format("xlsx", "document", ("xlsx",), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "Excel XLSX"),
    Format("pptx", "document", ("pptx",), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "PowerPoint PPTX"),
    Format("odt", "document", ("odt",), "application/vnd.oasis.opendocument.text", "OpenDocument Text"),
    Format("ods", "document", ("ods",), "application/vnd.oasis.opendocument.spreadsheet", "OpenDocument Spreadsheet"),
    Format("odp", "document", ("odp",), "application/vnd.oasis.opendocument.presentation", "OpenDocument Presentation"),
    Format("doc", "document", ("doc",), "application/msword", "Word 97-2003 DOC"),
    Format("xls", "document", ("xls",), "application/vnd.ms-excel", "Excel 97-2003 XLS"),
    Format("ppt", "document", ("ppt",), "application/vnd.ms-powerpoint", "PowerPoint 97-2003 PPT"),
    Format("rtf", "document", ("rtf",), "application/rtf", "Rich Text RTF"),
    Format("txt", "document", ("txt", "text", "md", "log"), "text/plain", "Plain text"),
    Format("csv", "document", ("csv",), "text/csv", "CSV"),
    Format("epub", "ebook", ("epub",), "application/epub+zip", "EPUB"),
    Format("mobi", "ebook", ("mobi", "prc"), "application/x-mobipocket-ebook", "Mobipocket MOBI"),
    Format("azw3", "ebook", ("azw3", "azw"), "application/vnd.amazon.ebook", "Kindle AZW3"),
    Format("fb2", "ebook", ("fb2",), "application/x-fictionbook+xml", "FictionBook FB2"),
    # Pseudo-format for content we do not recognise. Only wildcard operations (packing into
    # an archive) accept it; every converter rejects it.
    Format("bin", "other", ("bin",), "application/octet-stream", "Other file"),
]
FORMATS: dict[str, Format] = {f.id: f for f in _F}
_BY_EXT = {e: f.id for f in _F for e in f.exts}


def get(fmt_id: str) -> Format:
    return FORMATS[fmt_id]


def from_extension(name: str) -> str | None:
    lower = name.lower()
    if lower.endswith(".tar.gz"):
        return "tgz"
    return _BY_EXT.get(Path(lower).suffix.lstrip("."))


def canonical(name_or_id: str) -> str | None:
    """'jpeg' -> 'jpg', 'JPG' -> 'jpg', unknown -> None."""
    s = name_or_id.lower().lstrip(".")
    if s in FORMATS:
        return s
    return _BY_EXT.get(s)


_ISO_BRANDS = {
    "avif": "avif", "avis": "avif",
    "heic": "heic", "heix": "heic", "hevc": "heic", "heim": "heic", "heis": "heic", "mif1": "heic", "msf1": "heic",
    "qt  ": "mov",
    "M4A ": "m4a", "M4B ": "m4a",
}

_OOXML = {"word/": "docx", "xl/": "xlsx", "ppt/": "pptx"}


def _sniff_zip(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()[:2000]
            if "mimetype" in names:
                mt = zf.read("mimetype")[:100].decode("ascii", "replace").strip()
                if mt == "application/epub+zip":
                    return "epub"
                odf = {"application/vnd.oasis.opendocument.text": "odt",
                       "application/vnd.oasis.opendocument.spreadsheet": "ods",
                       "application/vnd.oasis.opendocument.presentation": "odp"}
                if mt in odf:
                    return odf[mt]
            if "[Content_Types].xml" in names:
                for prefix, fid in _OOXML.items():
                    if any(n.startswith(prefix) for n in names):
                        return fid
    except (zipfile.BadZipFile, OSError, KeyError):
        pass
    return "zip"


def _sniff_ebml(head: bytes) -> str:
    # EBML DocType element (0x4282) holds "webm" or "matroska"
    i = head.find(b"\x42\x82")
    if i != -1 and b"webm" in head[i:i + 16]:
        return "webm"
    return "mkv"


def _is_mp3_frame(b: bytes) -> bool:
    if len(b) < 4 or b[0] != 0xFF or (b[1] & 0xE0) != 0xE0:
        return False
    layer = (b[1] >> 1) & 0x3
    bitrate = b[2] >> 4
    srate = (b[2] >> 2) & 0x3
    return layer == 1 and bitrate not in (0, 15) and srate != 3  # layer III


def sniff(path: Path, name: str | None = None) -> str | None:
    """Return the canonical format id from file content, or None if unknown.

    `name` is the original filename. Content decides; the name only breaks ties between formats that
    share a container (MP4/MOV/M4A, CSV/TXT, MOBI/AZW3, TAR.GZ/GZ). Stored files have no extension.
    """
    hint = name or path.name
    with open(path, "rb") as fh:
        head = fh.read(4096)
    if len(head) < 4:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if head.startswith(b"BM") and len(head) >= 26 and int.from_bytes(head[14:18], "little") in (12, 40, 52, 56, 64, 108, 124):
        return "bmp"
    if head[:4] == b"\x00\x00\x01\x00" and 0 < int.from_bytes(head[4:6], "little") <= 256:
        return "ico"
    if head.startswith(b"RIFF") and len(head) >= 12:
        return {b"WEBP": "webp", b"WAVE": "wav", b"AVI ": "avi"}.get(head[8:12])
    if head[4:8] == b"ftyp":
        brand = head[8:12].decode("latin-1")
        if brand in _ISO_BRANDS:
            return _ISO_BRANDS[brand]
        compat = head[16:min(len(head), int.from_bytes(head[0:4], "big"))]
        for i in range(0, len(compat) - 3, 4):
            b = compat[i:i + 4].decode("latin-1")
            if b in ("avif", "heic", "mif1"):
                return _ISO_BRANDS[b]
        ext = from_extension(hint)
        return ext if ext in ("mp4", "mov", "m4a") else "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return _sniff_ebml(head)
    if head.startswith(b"OggS"):
        return "opus" if b"OpusHead" in head[:200] else "ogg"
    if head.startswith(b"fLaC"):
        return "flac"
    if head.startswith(b"ID3") or _is_mp3_frame(head):
        return "mp3"
    if head[0] == 0xFF and (head[1] & 0xF6) == 0xF0:
        return "aac"  # ADTS
    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        return _sniff_zip(path)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return _sniff_ole2(path)
    if head.startswith(b"{\\rtf"):
        return "rtf"
    if len(head) >= 68 and head[60:68] == b"BOOKMOBI":
        return "azw3" if from_extension(hint) == "azw3" else "mobi"
    if head.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "7z"
    if head.startswith(b"Rar!\x1a\x07"):
        return "rar"
    if head.startswith(b"\x1f\x8b"):
        name = hint.lower()
        return "tgz" if name.endswith((".tgz", ".tar.gz")) or _gzip_wraps_tar(path) else "gz"
    if len(head) >= 262 and head[257:262] == b"ustar":
        return "tar"
    text = _as_text(head)
    if text is not None:
        if "<FictionBook" in text[:2048]:
            return "fb2"
        return "csv" if from_extension(hint) == "csv" else "txt"
    return None


def _sniff_ole2(path: Path) -> str | None:
    """Legacy Office files share the OLE2 container; the stream names tell them apart."""
    with open(path, "rb") as fh:
        data = fh.read(4 * 1024 * 1024)
    names = {"doc": "WordDocument", "xls": "Workbook", "ppt": "PowerPoint Document"}
    for fid, name in names.items():
        if name.encode("utf-16-le") in data:
            return fid
    if "Book".encode("utf-16-le") + b"\x00\x00" in data:  # Excel 5/95
        return "xls"
    return None


def _as_text(head: bytes) -> str | None:
    """Plain-text heuristic: valid UTF-8 (BOM allowed), no NUL bytes, almost all printable."""
    if b"\x00" in head:
        return None
    sample = head[:4096]
    text = None
    for cut in range(4):  # tolerate a multi-byte character split at the sample edge
        try:
            text = sample[: len(sample) - cut].decode("utf-8")
            break
        except UnicodeDecodeError:
            continue
    if not text or not text.strip():
        return None
    printable = sum(ch.isprintable() or ch in "\r\n\t\f﻿" for ch in text)
    return text if printable / len(text) >= 0.97 else None


def _gzip_wraps_tar(path: Path) -> bool:
    import gzip
    try:
        with gzip.open(path, "rb") as g:
            block = g.read(512)
        return len(block) >= 262 and block[257:262] == b"ustar"
    except (OSError, EOFError):
        return False


_SAFE = re.compile(r"[^A-Za-z0-9._ -]+")


def safe_stem(name: str, max_len: int = 80) -> str:
    """Display-safe output stem from an untrusted filename. Never used to locate input files."""
    stem = Path(name.replace("\\", "/")).name
    lower = stem.lower()
    if lower.endswith(".tar.gz"):
        stem = stem[:-7]
    else:
        stem = Path(stem).stem
    stem = _SAFE.sub("_", stem).strip(" ._") or "file"
    stem = stem[:max_len]
    if stem.split(".")[0].upper() in _WIN_RESERVED:
        stem = f"{stem}_"  # CON, NUL, COM1… are device names on Windows
    return stem


_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}

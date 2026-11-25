"""Engine adapters. Add new engines here (see CONTRIBUTING.md).

Order matters only as a tie-breaker: when two engines can do the same
operation+input+target, the earlier one wins (e.g. LibreOffice before Calibre).
"""
from __future__ import annotations

from .archive import ArchiveAdapter
from .base import Adapter
from .ebook_ocr import CalibreAdapter, OcrAdapter
from .ffmpeg import FfmpegAdapter
from .libreoffice import LibreOfficeAdapter
from .pdf import PdfAdapter
from .pdfium import PdfiumAdapter
from .pdftools import GhostscriptAdapter, QpdfAdapter
from .pillow import PillowAdapter
from .sevenzip import SevenZipAdapter


def default_adapters() -> list[Adapter]:
    return [PillowAdapter(), FfmpegAdapter(), PdfAdapter(), PdfiumAdapter(), GhostscriptAdapter(), QpdfAdapter(),
            LibreOfficeAdapter(), CalibreAdapter(), OcrAdapter(), ArchiveAdapter(), SevenZipAdapter()]

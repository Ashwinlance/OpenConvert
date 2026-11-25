"""Engine adapters. Add new engines here (see CONTRIBUTING.md)."""
from __future__ import annotations

from .archive import ArchiveAdapter
from .base import Adapter
from .ffmpeg import FfmpegAdapter
from .pdf import PdfAdapter
from .pillow import PillowAdapter


def default_adapters() -> list[Adapter]:
    return [PillowAdapter(), FfmpegAdapter(), PdfAdapter(), ArchiveAdapter()]

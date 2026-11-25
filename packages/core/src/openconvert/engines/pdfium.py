"""PDFium adapter (pypdfium2, Apache-2.0/BSD): render PDF pages to PNG or JPG."""
from __future__ import annotations

from pathlib import Path

from ..options import schema
from .base import Capability, EngineInfo, Output, RunContext, TaskSpec, run_python_worker
from .cli import CliAdapter
from .pdf import PAGES


class PdfiumAdapter(CliAdapter):
    id = "pdfium"
    licence = "Apache-2.0 / BSD-3-Clause"

    def probe(self) -> EngineInfo:
        try:
            import pypdfium2 as pdfium
        except ImportError:
            return EngineInfo(self.id, False, reason="pypdfium2 not installed", licence=self.licence)
        return EngineInfo(self.id, True, f"pypdfium2 {pdfium.V_PYPDFIUM2} / pdfium {pdfium.V_LIBPDFIUM}",
                          licence=self.licence)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        return [Capability(self.id, "convert", ("pdf",), ("png", "jpg"), schema(
            dpi={"type": "integer", "enum": [72, 96, 150, 200, 300], "default": 150, "description": "Resolution"},
            pages=PAGES,
            quality={"type": "integer", "minimum": 1, "maximum": 100, "default": 90, "description": "JPG quality"},
            bundle={"type": "boolean", "default": True, "description": "Put multiple pages into one ZIP"},
            password={"type": "string", "pattern": r"[\s\S]{1,128}", "description": "Only for protected PDFs"},
        ), "Render PDF pages as images")]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        res = run_python_worker({"kind": "pdfium", "action": "run", **task.__dict__}, ctx)
        return [Output(Path(o["path"]), o["fmt"], o["expect"]) for o in res["outputs"]]

"""Ghostscript (PDF compression) and qpdf (repair/optimise) adapters."""
from __future__ import annotations

import shutil
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..options import schema
from .base import Capability, EngineInfo, Output, RunContext, TaskSpec
from .cli import CliAdapter, find_exe, pdf_pages, run_engine, version_of


class GhostscriptAdapter(CliAdapter):
    """PDF compression. Always -dSAFER (file-system access restricted); AGPL engine run as a separate program."""
    id = "ghostscript"
    licence = "AGPL-3.0"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_GS", ("gs", "gswin64c"), (r"%ProgramFiles%\gs\gs10.05.1\bin\gswin64c.exe",))
        if not exe:
            return EngineInfo(self.id, False, reason="Ghostscript not installed", licence=self.licence)
        ver = version_of([exe, "--version"])
        self.exe = exe
        return EngineInfo(self.id, bool(ver), ver or "", reason="" if ver else "no version", licence=self.licence)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        return [Capability(self.id, "compress", ("pdf",), ("same",), schema(
            level={"type": "string", "enum": ["screen", "ebook", "printer", "prepress"], "default": "ebook",
                   "description": "screen = smallest (72 dpi images), ebook = balanced (150 dpi), "
                                  "printer = 300 dpi, prepress = highest quality"},
            grayscale={"type": "boolean", "default": False, "description": "Convert to grayscale to save more"},
        ), "Reduce PDF file size")]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        dst = Path(task.out_dir) / f"{task.out_stem}.pdf"
        pages = pdf_pages(src, ctx)
        if pages is None:
            raise ConversionError(E.INPUT_CORRUPT, "PDF could not be read (damaged or password-protected)")
        o = task.options
        argv = [self.exe, "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dQUIET", "-sDEVICE=pdfwrite",
                "-dCompatibilityLevel=1.7", f"-dPDFSETTINGS=/{o['level']}", "-dDetectDuplicateImages=true"]
        if o.get("grayscale"):
            argv += ["-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray"]
        argv += [f"-sOutputFile={dst}", "-f", str(src)]
        run_engine(argv, ctx)
        if not dst.exists():
            raise ConversionError(E.ENGINE_FAILED, "Ghostscript produced no output")
        before, after = src.stat().st_size, dst.stat().st_size
        kept = False
        if after >= before and not o.get("grayscale"):
            shutil.copyfile(src, dst)  # honest result: never hand back a "compressed" file that is bigger
            kept = True
        ctx.progress(1.0)
        return [Output(dst, "pdf", {"pages": pages, "bytes_before": before, "already_optimal": kept})]


class QpdfAdapter(CliAdapter):
    id = "qpdf"
    licence = "Apache-2.0"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_QPDF", ("qpdf",), (r"%ProgramFiles%\qpdf\bin\qpdf.exe",))
        if not exe:
            return EngineInfo(self.id, False, reason="qpdf not installed", licence=self.licence)
        ver = version_of([exe, "--version"])
        self.exe = exe
        return EngineInfo(self.id, bool(ver), ver or "", licence=self.licence)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        return [Capability(self.id, "repair", ("pdf",), ("same",), schema(
            linearize={"type": "boolean", "default": True, "description": "Optimise for fast web viewing"},
        ), "Repair a damaged PDF and rewrite it cleanly")]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        dst = Path(task.out_dir) / f"{task.out_stem}.pdf"
        argv = [self.exe, "--object-streams=generate", "--compress-streams=y"]
        if task.options.get("linearize", True):
            argv.append("--linearize")
        argv += [str(src), str(dst)]  # absolute scratch paths we created: never start with "-"
        res = run_engine(argv, ctx, ok_codes=(0, 3))  # 3 = repaired with warnings
        if not dst.exists():
            raise ConversionError(E.INPUT_CORRUPT, "qpdf could not recover this PDF")
        ctx.progress(1.0)
        return [Output(dst, "pdf", {"min_pages": 1, "warnings": res.returncode == 3})]

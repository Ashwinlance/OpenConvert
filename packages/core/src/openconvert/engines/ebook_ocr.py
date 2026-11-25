"""Calibre (e-books) and OCRmyPDF/Tesseract (OCR) adapters."""
from __future__ import annotations

import subprocess
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..options import schema
from .base import Capability, EngineInfo, Output, RunContext, TaskSpec
from .cli import CliAdapter, find_exe, run_engine, version_of

EBOOK_IN = ("epub", "mobi", "azw3", "fb2")
EBOOK_OUT = ("epub", "mobi", "azw3", "pdf", "docx", "txt", "fb2")


class CalibreAdapter(CliAdapter):
    """ebook-convert. DRM-protected books are not supported and never will be (no circumvention)."""
    id = "calibre"
    licence = "GPL-3.0"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_EBOOK_CONVERT", ("ebook-convert",),
                       (r"%ProgramFiles%\Calibre2\ebook-convert.exe",))
        if not exe:
            return EngineInfo(self.id, False, reason="Calibre not installed", licence=self.licence)
        ver = version_of([exe, "--version"], r"calibre (\d+(?:\.\d+)+)", timeout=120)
        self.exe = exe
        return EngineInfo(self.id, bool(ver), ver or "", reason="" if ver else "no version", licence=self.licence)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        opts = schema(paper_size={"type": "string", "enum": ["a4", "letter", "a5"], "default": "a4",
                                  "description": "Page size when the output is PDF"})
        return [
            Capability(self.id, "convert", EBOOK_IN, EBOOK_OUT, opts, "Convert e-books"),
            Capability(self.id, "convert", ("pdf",), ("epub", "mobi", "azw3"), schema(),
                       "PDF to e-book (best for text-based PDFs)"),
        ]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        dst = Path(task.out_dir) / f"{task.out_stem}.{task.target}"
        cfg = ctx.workdir / "calibre"
        cfg.mkdir()
        argv = [self.exe, str(src), str(dst)]
        if task.target == "pdf":
            argv += ["--paper-size", task.options.get("paper_size", "a4")]
        env = {"QT_QPA_PLATFORM": "offscreen", "QTWEBENGINE_CHROMIUM_FLAGS": "--no-sandbox --disable-gpu",
               "CALIBRE_CONFIG_DIRECTORY": str(cfg), "CALIBRE_TEMP_DIR": str(cfg),
               "CALIBRE_CACHE_DIRECTORY": str(cfg)}
        try:
            # Qt WebEngine (Chromium) reserves terabytes of virtual address space by design;
            # resident memory is still bounded by the container cgroup / Windows Job Object.
            run_engine(argv, ctx, env_extra=env, cap_virtual_memory=False)
        except ConversionError as e:
            if "DRM" in e.message:
                raise ConversionError(E.UNSUPPORTED_FORMAT, "this e-book is DRM-protected; OpenConvert does not remove DRM") from None
            raise
        if not dst.exists():
            raise ConversionError(E.ENGINE_FAILED, "Calibre produced no output")
        ctx.progress(1.0)
        return [Output(dst, task.target, {"min_pages": 1} if task.target == "pdf" else {})]


class OcrAdapter(CliAdapter):
    """OCRmyPDF + Tesseract: add a searchable text layer to scanned PDFs and images."""
    id = "ocrmypdf"
    licence = "MPL-2.0 (OCRmyPDF) / Apache-2.0 (Tesseract)"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_OCRMYPDF", ("ocrmypdf",))
        tess = find_exe("OPENCONVERT_TESSERACT", ("tesseract",), (r"%ProgramFiles%\Tesseract-OCR\tesseract.exe",))
        if not exe or not tess:
            return EngineInfo(self.id, False, reason="OCRmyPDF/Tesseract not installed", licence=self.licence)
        ver = version_of([exe, "--version"])
        try:
            langs_out = subprocess.run([tess, "--list-langs"], capture_output=True, text=True, timeout=30)  # noqa: S603
            langs = [ln.strip() for ln in (langs_out.stdout + langs_out.stderr).splitlines()[1:]
                     if ln.strip() and ln.strip().isascii() and ln.strip().replace("_", "").isalnum() and ln.strip() != "osd"]
        except (OSError, subprocess.SubprocessError):
            langs = []
        self.exe = exe
        ok = bool(ver and langs)
        return EngineInfo(self.id, ok, ver or "", reason="" if ok else "no Tesseract languages installed",
                          licence=self.licence, features={"languages": langs})

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        langs = info.features.get("languages") or ["eng"]
        return [Capability(self.id, "ocr", ("pdf", "png", "jpg", "tiff"), ("pdf",), schema(
            language={"type": "string", "enum": langs, "default": "eng" if "eng" in langs else langs[0],
                      "description": "Document language (installed Tesseract models)"},
            deskew={"type": "boolean", "default": False, "description": "Straighten crooked scans"},
            force={"type": "boolean", "default": False, "description": "Re-OCR pages that already contain text"},
            image_dpi={"type": "integer", "enum": [150, 200, 300, 400, 600], "default": 300,
                       "description": "Scan resolution, used for images without DPI information"},
        ), "Make scans searchable (OCR)")]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        dst = Path(task.out_dir) / f"{task.out_stem}.pdf"
        o = task.options
        argv = [self.exe, "--output-type", "pdf", "--jobs", "1", "--quiet", "-l", o["language"]]
        argv += ["--force-ocr"] if o.get("force") else ["--skip-text"]
        if o.get("deskew"):
            argv.append("--deskew")
        if task.input_formats[0] != "pdf":
            argv += ["--image-dpi", str(int(o["image_dpi"]))]
        argv += [str(src), str(dst)]
        try:
            run_engine(argv, ctx, env_extra={"OMP_THREAD_LIMIT": "1"})
        except ConversionError as e:
            msg = e.message.lower()
            if "encrypt" in msg or "password" in msg:
                raise ConversionError(E.PASSWORD_REQUIRED, "remove the PDF password first") from None
            if "input file" in msg or "not a valid" in msg:
                raise ConversionError(E.INPUT_CORRUPT, e.message) from None
            raise
        ctx.progress(1.0)
        # A blank scan legitimately yields no text, so text is reported (text_chars), not required.
        return [Output(dst, "pdf", {"min_pages": 1, "report_text": True})]

"""LibreOffice (headless) adapter: office documents, spreadsheets and presentations.

Every job gets a fresh, private user profile in its scratch directory, so documents
cannot share state, macros run under the default (high) security level of a new
profile, and concurrent jobs do not collide on LibreOffice's single-instance lock.
Text inputs are always imported with the plain-text filter, so HTML disguised as
.txt is never parsed as HTML (no remote image fetches).
"""
from __future__ import annotations

from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..options import schema
from .base import Capability, EngineInfo, Output, RunContext, TaskSpec
from .cli import CliAdapter, find_exe, run_engine, version_of

WRITER_IN = ("docx", "doc", "odt", "rtf", "txt")
WRITER_OUT = ("pdf", "docx", "odt", "rtf", "txt")
CALC_IN = ("xlsx", "xls", "ods", "csv")
CALC_OUT = ("pdf", "xlsx", "ods", "csv")
IMPRESS_IN = ("pptx", "ppt", "odp")
IMPRESS_OUT = ("pdf", "pptx", "odp")

CONVERT_TO = {
    "pdf": "pdf",
    "docx": "docx:MS Word 2007 XML",
    "odt": "odt",
    "rtf": "rtf:Rich Text Format",
    "txt": "txt:Text (encoded):UTF8",
    "xlsx": "xlsx:Calc MS Excel 2007 XML",
    "ods": "ods",
    # comma, double-quote, UTF-8, from line 1, …, token 7 "quote all text cells" = false (verified in M3)
    "csv": "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false",
    "pptx": "pptx:Impress MS PowerPoint 2007 XML",
    "odp": "odp",
}
IN_FILTER = {"txt": "Text (encoded):UTF8", "csv": "CSV:44,34,76,1"}


class LibreOfficeAdapter(CliAdapter):
    id = "libreoffice"
    licence = "MPL-2.0"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_SOFFICE", ("soffice", "libreoffice"),
                       (r"%ProgramFiles%\LibreOffice\program\soffice.com",))
        if not exe:
            return EngineInfo(self.id, False, reason="LibreOffice not installed", licence=self.licence)
        ver = version_of([exe, "--version"], r"LibreOffice (\d+(?:\.\d+)+)")
        if not ver:
            return EngineInfo(self.id, False, reason="LibreOffice did not report a version", licence=self.licence)
        self.exe = exe
        return EngineInfo(self.id, True, ver, licence=self.licence, features={"exe": exe})

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        none = schema()
        return [
            Capability(self.id, "convert", WRITER_IN, WRITER_OUT, none, "Convert text documents (Word, ODT, RTF, TXT)"),
            Capability(self.id, "convert", CALC_IN, CALC_OUT, none, "Convert spreadsheets (Excel, ODS, CSV)"),
            Capability(self.id, "convert", IMPRESS_IN, IMPRESS_OUT, none, "Convert presentations (PowerPoint, ODP)"),
        ]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        src_fmt = task.input_formats[0]
        out_dir = Path(task.out_dir)
        lo_out = ctx.workdir / "lo-out"
        lo_out.mkdir()
        profile = (ctx.workdir / "lo-profile").resolve().as_uri()
        argv = [self.exe, f"-env:UserInstallation={profile}", "--headless", "--invisible", "--norestore",
                "--nolockcheck", "--nodefault", "--nofirststartwizard"]
        if src_fmt in IN_FILTER:
            argv.append(f"--infilter={IN_FILTER[src_fmt]}")
        argv += ["--convert-to", CONVERT_TO[task.target], "--outdir", str(lo_out), str(src)]
        res = run_engine(argv, ctx, env_extra={"SAL_USE_VCLPLUGIN": "svp"})
        produced = list(lo_out.iterdir())
        if not produced:
            text = (res.stdout + res.stderr)
            code = E.INPUT_CORRUPT if "could not be loaded" in text or "general input/output" in text else E.ENGINE_FAILED
            detail = text.strip().splitlines()[-1][:200] if text.strip() else ""
            raise ConversionError(code, "LibreOffice produced no output" + (f": {detail}" if detail else ""))
        ext = "tar.gz" if task.target == "tgz" else task.target
        dst = out_dir / f"{task.out_stem}.{ext}"
        produced[0].replace(dst)
        ctx.progress(1.0)
        expect = {"min_pages": 1} if task.target == "pdf" else {}
        return [Output(dst, task.target, expect)]

"""pypdf adapter: structural PDF operations."""
from __future__ import annotations

from pathlib import Path

from ..options import schema
from .base import Adapter, Capability, EngineInfo, Output, RunContext, TaskSpec, run_python_worker

PAGES = {"type": "string", "pattern": r"(?i)all|[0-9, -]{1,200}", "default": "all",
         "description": "Pages, e.g. 1-3,5,8- (1-based)"}
PASSWORD = {"type": "string", "pattern": r"[\s\S]{1,128}", "description": "PDF password"}


class PdfAdapter(Adapter):
    id = "pypdf"
    licence = "BSD-3-Clause"

    def probe(self) -> EngineInfo:
        try:
            import pypdf
        except ImportError as e:
            return EngineInfo(self.id, False, reason=str(e), licence=self.licence)
        try:
            import cryptography  # noqa: F401  (AES; KI-002)
            aes = True
        except ImportError:
            aes = False
        return EngineInfo(self.id, True, pypdf.__version__, licence=self.licence, features={"aes": aes})

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        p = ("pdf",)
        caps = [
            Capability(self.id, "merge", p, p, schema(), "Merge PDFs in the given order", multi_input=True, min_inputs=2),
            Capability(self.id, "split", p, p, schema(
                mode={"type": "string", "enum": ["each", "ranges"], "default": "each"},
                ranges={"type": "string", "pattern": r"[0-9, ;-]{0,400}", "default": "",
                        "description": "With mode=ranges: groups separated by ';', e.g. 1-3;4-6"}),
                "Split a PDF into single pages or page ranges"),
            Capability(self.id, "rotate", p, p, schema(
                angle={"type": "integer", "enum": [90, 180, 270], "default": 90}, pages=PAGES), "Rotate pages"),
            Capability(self.id, "extract-pages", p, p, schema(pages={**PAGES, "default": None}) | {"required": ["pages"]},
                       "Keep only the selected pages"),
            Capability(self.id, "remove-pages", p, p, schema(pages={**PAGES, "default": None}) | {"required": ["pages"]},
                       "Delete the selected pages"),
        ]
        if info.features.get("aes"):
            caps += [
                Capability(self.id, "protect", p, p, schema(password=PASSWORD) | {"required": ["password"]},
                           "Encrypt with a password (AES-256)"),
                Capability(self.id, "unlock", p, p, schema(password=PASSWORD) | {"required": ["password"]},
                           "Remove the password (you must know it)"),
            ]
        return caps

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        res = run_python_worker({"kind": "pdf", "action": "run", **task.__dict__}, ctx)
        return [Output(Path(o["path"]), o["fmt"], o["expect"]) for o in res["outputs"]]

    def verify(self, out: Output, ctx: RunContext) -> dict:
        req = {"kind": "pdf", "action": "verify", "path": str(out.path), "fmt": out.fmt, "expect": out.expect}
        return run_python_worker(req, ctx)["observed"]

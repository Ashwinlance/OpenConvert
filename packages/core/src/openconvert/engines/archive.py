"""Archive adapter (Python stdlib): ZIP/TAR/TAR.GZ convert, extract and pack.

7z and RAR are detected but not offered: they need 7-Zip/libarchive (M3). RAR
*creation* will never be offered (proprietary format).
"""
from __future__ import annotations

import sys
from pathlib import Path

from ..options import schema
from .base import ANY, Adapter, Capability, EngineInfo, Output, RunContext, TaskSpec, run_python_worker

ARCH = ("zip", "tar", "tgz")


class ArchiveAdapter(Adapter):
    id = "stdlib-archive"
    licence = "PSF-2.0"

    def probe(self) -> EngineInfo:
        return EngineInfo(self.id, True, f"python {sys.version.split()[0]}", licence=self.licence)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        return [
            Capability(self.id, "convert", ARCH, ARCH, schema(), "Convert between ZIP, TAR and TAR.GZ"),
            Capability(self.id, "extract", ARCH, ("directory",), schema(), "Extract an archive safely"),
            Capability(self.id, "archive", (ANY,), ARCH, schema(), "Pack files into an archive", multi_input=True),
        ]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        res = run_python_worker({"kind": "archive", "action": "run", **task.__dict__}, ctx)
        return [Output(Path(o["path"]), o["fmt"], o["expect"]) for o in res["outputs"]]

    def verify(self, out: Output, ctx: RunContext) -> dict:
        req = {"kind": "archive", "action": "verify", "path": str(out.path), "fmt": out.fmt, "expect": out.expect}
        return run_python_worker(req, ctx)["observed"]

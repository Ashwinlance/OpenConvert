"""Shared plumbing for command-line engines (LibreOffice, Ghostscript, qpdf, Calibre, OCRmyPDF, 7-Zip)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..sandbox import Result, minimal_env, run
from .base import Adapter, Output, RunContext, run_python_worker


def find_exe(env_var: str, names: tuple[str, ...], windows: tuple[str, ...] = ()) -> str | None:
    cand = os.environ.get(env_var)
    if cand and Path(cand).is_file():
        return cand
    for n in names:
        found = shutil.which(n)
        if found:
            return found
    if sys.platform == "win32":
        for w in windows:
            p = Path(os.path.expandvars(w))
            if p.is_file():
                return str(p)
    return None


def version_of(argv: list[str], pattern: str = r"(\d+\.\d+(?:\.\d+)*)", timeout: float = 60) -> str | None:
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)  # noqa: S603 - fixed argv
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(pattern, p.stdout + p.stderr)
    return m.group(1) if m else None


def run_engine(argv: list[str], ctx: RunContext, *, env_extra: dict[str, str] | None = None,
               ok_codes: tuple[int, ...] = (0,), stdin: bytes | None = None, cap_virtual_memory: bool = True,
               raw: bool = False) -> Result:
    """Run an engine in the sandbox. With raw=True a non-zero exit is returned, not raised."""
    res = run(argv, cwd=ctx.workdir, limits=ctx.limits(cap_virtual_memory), env=minimal_env(ctx.workdir, env_extra),
              stdin_data=stdin, cancel=ctx.cancel)
    if res.cancelled:
        raise ConversionError(E.CANCELLED, "cancelled")
    if res.timed_out:
        raise ConversionError(E.ENGINE_TIMEOUT, f"exceeded {ctx.policy.task_timeout_s:.0f}s")
    if res.memory_exceeded:
        raise ConversionError(E.RESOURCE_LIMIT, f"memory limit {ctx.policy.task_memory_mb} MB exceeded")
    if res.returncode not in ok_codes and not raw:
        raise ConversionError(E.ENGINE_FAILED, last_line(res, ctx))
    return res


def last_line(res: Result, ctx: RunContext) -> str:
    lines = [ln for ln in (res.stderr + "\n" + res.stdout).splitlines() if ln.strip()]
    msg = lines[-1] if lines else f"exit code {res.returncode}"
    return msg.replace(str(ctx.workdir), "<scratch>")[:300]


def pdf_pages(path: Path, ctx: RunContext) -> int | None:
    """Count pages of an untrusted PDF inside the sandboxed worker (never in this process)."""
    try:
        res = run_python_worker({"kind": "verify", "action": "probe", "path": str(path), "fmt": "pdf"}, ctx)
        return res.get("pages")
    except ConversionError:
        return None


class CliAdapter(Adapter):
    """Default verification for command-line engines: re-open the output in the sandboxed worker."""

    def verify(self, out: Output, ctx: RunContext) -> dict:
        req = {"kind": "verify", "action": "verify", "path": str(out.path), "fmt": out.fmt, "expect": out.expect}
        return run_python_worker(req, ctx)["observed"]

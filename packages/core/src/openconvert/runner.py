"""Job runner: the single conversion lifecycle used by CLI, server and desktop.

CREATED → INGESTING → VALIDATING → QUEUED → RUNNING → VERIFYING → COMPLETED
                      ↘ REJECTED (bad input / options / unsupported)
                                       ↘ FAILED (retry once if retryable) / CANCELLED

M1 runs jobs in-process (the CLI, tests). M2 adds the persistent DB queue on top of
the same `Runner.execute_job`.
"""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

from . import errors as E
from . import formats
from .engines.base import RunContext, TaskSpec
from .errors import ConversionError
from .options import validate
from .policy import Policy
from .registry import Registry


class State(str, Enum):
    CREATED = "created"
    INGESTING = "ingesting"
    VALIDATING = "validating"
    QUEUED = "queued"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL = {State.COMPLETED, State.REJECTED, State.FAILED, State.CANCELLED}
_ALLOWED = {
    State.CREATED: {State.INGESTING, State.CANCELLED},
    State.INGESTING: {State.VALIDATING, State.REJECTED, State.CANCELLED},
    State.VALIDATING: {State.QUEUED, State.REJECTED, State.CANCELLED},
    State.QUEUED: {State.RUNNING, State.CANCELLED},
    State.RUNNING: {State.VERIFYING, State.FAILED, State.QUEUED, State.CANCELLED},
    State.VERIFYING: {State.COMPLETED, State.FAILED, State.CANCELLED},
}
_REJECT_CODES = {E.UNSUPPORTED_FORMAT, E.FORMAT_MISMATCH, E.UNSUPPORTED_PAIR, E.INVALID_OPTIONS,
                 E.INPUT_TOO_LARGE, E.ENGINE_UNAVAILABLE}


@dataclass
class Request:
    operation: str
    inputs: list[Path]
    target: str | None = None
    options: dict = field(default_factory=dict)
    display_names: list[str] | None = None   # original names (server uploads); defaults to path names


@dataclass
class InputFile:
    name: str
    detected: str | None
    size: int
    sha256: str


@dataclass
class OutputFile:
    path: Path
    fmt: str
    size: int
    observed: dict


@dataclass
class Job:
    id: str
    request: Request
    state: State = State.CREATED
    engine: str = ""
    engine_version: str = ""
    target: str | None = None
    options: dict = field(default_factory=dict)
    inputs: list[InputFile] = field(default_factory=list)
    outputs: list[OutputFile] = field(default_factory=list)
    progress: float = 0.0
    attempts: int = 0
    error_code: str | None = None
    error: str | None = None
    history: list[tuple[str, float]] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)

    def to(self, new: State) -> None:
        if new not in _ALLOWED.get(self.state, set()):
            raise RuntimeError(f"illegal transition {self.state.value} -> {new.value}")
        self.state = new
        self.history.append((new.value, time.time()))

    def summary(self) -> dict:
        """Public view. Never includes option values that are secrets (passwords)."""
        safe_opts = {k: ("***" if "password" in k else v) for k, v in self.options.items()}
        return {
            "id": self.id, "state": self.state.value, "operation": self.request.operation,
            "engine": self.engine, "engine_version": self.engine_version, "target": self.target,
            "options": safe_opts, "progress": round(self.progress, 4), "attempts": self.attempts,
            "inputs": [i.__dict__ for i in self.inputs],
            "outputs": [{"path": str(o.path), "fmt": o.fmt, "size": o.size, "observed": o.observed}
                        for o in self.outputs],
            "error_code": self.error_code, "error": self.error,
            "history": self.history,
        }


def _sha256_copy(src: Path, dst: Path, limit: int) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    with open(src, "rb") as fi, open(dst, "xb") as fo:
        while chunk := fi.read(1 << 20):
            n += len(chunk)
            if n > limit:
                raise ConversionError(E.INPUT_TOO_LARGE, f"input exceeds {limit} bytes (policy)")
            h.update(chunk)
            fo.write(chunk)
    return n, h.hexdigest()


def _unique(dest_dir: Path, name: str) -> Path:
    cand = dest_dir / name
    stem, dot, ext = name.partition(".")
    i = 1
    while cand.exists():
        cand = dest_dir / f"{stem}-{i}{dot}{ext}"
        i += 1
    return cand


class Runner:
    def __init__(self, registry: Registry | None = None, policy: Policy | None = None,
                 scratch_root: Path | None = None):
        self.registry = registry or Registry.build()
        self.policy = policy or Policy.from_env()
        self.scratch_root = scratch_root

    def submit(self, request: Request) -> Job:
        return Job(id=uuid.uuid4().hex, request=request)

    def run(self, request: Request, out_dir: Path,
            on_progress: Callable[[Job], None] | None = None) -> Job:
        job = self.submit(request)
        self.execute_job(job, out_dir, on_progress)
        return job

    def run_batch(self, requests: list[Request], out_dir: Path,
                  on_progress: Callable[[Job], None] | None = None) -> list[Job]:
        jobs = [self.submit(r) for r in requests]
        with ThreadPoolExecutor(max_workers=self.policy.concurrency) as pool:
            list(pool.map(lambda j: self.execute_job(j, out_dir, on_progress), jobs))
        return jobs

    # ------------------------------------------------------------------ lifecycle
    def execute_job(self, job: Job, out_dir: Path, on_progress: Callable[[Job], None] | None = None) -> Job:
        notify = (lambda: on_progress(job)) if on_progress else (lambda: None)
        scratch = Path(tempfile.mkdtemp(prefix=f"oc-{job.id[:8]}-", dir=self.scratch_root))
        try:
            self._lifecycle(job, scratch, out_dir, notify)
        except ConversionError as e:
            job.error_code, job.error = e.code, e.message
            if job.state not in TERMINAL:
                if e.code == E.CANCELLED:
                    job.to(State.CANCELLED)
                elif job.state in (State.INGESTING, State.VALIDATING) and e.code in _REJECT_CODES:
                    job.to(State.REJECTED)
                elif job.state in (State.RUNNING, State.VERIFYING):
                    job.to(State.FAILED)
                else:
                    job.state = State.REJECTED
                    job.history.append((State.REJECTED.value, time.time()))
        except Exception as e:  # noqa: BLE001 - an unexpected bug must fail one job, not the batch
            job.error_code, job.error = E.ENGINE_FAILED, f"internal error: {type(e).__name__}: {e}"[:500]
            job.state = State.FAILED
            job.history.append((State.FAILED.value, time.time()))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)  # cleanup regardless of outcome
            notify()
        return job

    def _lifecycle(self, job: Job, scratch: Path, out_dir: Path, notify) -> None:
        req = job.request
        if not req.inputs:
            raise ConversionError(E.INVALID_OPTIONS, "no input files")
        names = req.display_names or [p.name for p in req.inputs]

        # INGESTING: copy into private scratch under our own names (never the user's name)
        job.to(State.INGESTING)
        notify()
        in_dir = scratch / "in"
        in_dir.mkdir()
        staged: list[Path] = []
        for i, src in enumerate(req.inputs):
            if job.cancel.is_set():
                raise ConversionError(E.CANCELLED, "cancelled")
            if not src.is_file():
                raise ConversionError(E.INVALID_OPTIONS, f"input #{i + 1} is not a readable file")
            dst = in_dir / f"in{i}"
            size, digest = _sha256_copy(src, dst, self.policy.max_input_bytes)
            job.inputs.append(InputFile(names[i], None, size, digest))
            staged.append(dst)

        # VALIDATING: content sniffing decides the format, not the extension
        job.to(State.VALIDATING)
        notify()
        fmts = []
        takes_any = any(c.operation == req.operation and c.accepts("bin") for c in self.registry.capabilities)
        for i, p in enumerate(staged):
            fmt = formats.sniff(p, names[i])
            if fmt is None:
                if not takes_any:
                    raise ConversionError(E.UNSUPPORTED_FORMAT, f"{names[i]}: unrecognised file content")
                fmt = "bin"
            job.inputs[i].detected = fmt
            fmts.append(fmt)
        target = formats.canonical(req.target) if req.target else None
        if req.target and target is None and req.target != "directory":
            raise ConversionError(E.UNSUPPORTED_PAIR, f"unknown target format {req.target!r}")
        target = target or (req.target if req.target == "directory" else None)
        cap, target = self.registry.find(req.operation, fmts, target)
        job.target = target
        job.options = validate(cap.options, req.options)
        info = self.registry.engines[cap.engine]
        job.engine, job.engine_version = cap.engine, info.version
        # give staged files their detected extension (engines like FFmpeg/Pillow rely on it)
        for i, p in enumerate(staged):
            ext = formats.get(fmts[i]).exts[0]
            staged[i] = p.rename(p.with_name(f"in{i}.{ext}"))
        # Member names for packing keep the user's (sanitised) extension even for unknown content.
        member_names = [self._member_name(n) for n in names]

        job.to(State.QUEUED)
        notify()
        if len(names) == 1 or not cap.multi_input:
            stem = formats.safe_stem(names[0])
        else:
            stem = {"merge": "merged", "images-to-pdf": "images", "archive": "archive"}.get(req.operation, "output")
        task = TaskSpec(engine=cap.engine, operation=req.operation, inputs=[str(p) for p in staged],
                        input_formats=fmts, input_names=member_names,
                        target=target, options=job.options, out_dir="", out_stem=stem)

        def progress(f: float):
            job.progress = max(job.progress, min(1.0, f))
            notify()

        adapter = self.registry.adapters[cap.engine]
        outputs = []
        while True:
            job.attempts += 1
            job.to(State.RUNNING)
            notify()
            run_dir = scratch / f"run{job.attempts}"
            (run_dir / "out").mkdir(parents=True)
            task.out_dir = str(run_dir / "out")
            ctx = RunContext(self.policy, run_dir, progress, job.cancel)
            try:
                outputs = adapter.execute(task, ctx)
                break
            except ConversionError as e:
                if e.code in E.RETRYABLE and job.attempts < 2:
                    job.to(State.QUEUED)
                    continue
                raise

        # VERIFYING: independent re-open of every output; nothing is delivered unverified
        job.to(State.VERIFYING)
        notify()
        verified = []
        for out in outputs:
            if not out.path.exists():
                raise ConversionError(E.OUTPUT_INVALID, "engine reported an output that does not exist")
            observed = adapter.verify(out, ctx)
            verified.append((out, observed))

        out_dir.mkdir(parents=True, exist_ok=True)
        for out, observed in verified:
            dest = _unique(out_dir, out.path.name)
            shutil.move(str(out.path), dest)
            size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()) if dest.is_dir() else dest.stat().st_size
            job.outputs.append(OutputFile(dest, out.fmt, size, observed))
        job.progress = 1.0
        job.to(State.COMPLETED)

    @staticmethod
    def _member_name(name: str) -> str:
        stem = formats.safe_stem(name)
        ext = formats.from_extension(name)
        raw_ext = Path(name).suffix.lstrip(".")
        suffix = (formats.get(ext).exts[0] if ext else "") or "".join(c for c in raw_ext if c.isalnum())[:10]
        return f"{stem}.{suffix}" if suffix else stem

"""Engine adapter contract shared by every engine."""
from __future__ import annotations

import json
import os
import sys
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from .. import errors as E
from ..errors import ConversionError
from ..policy import Policy
from ..sandbox import Limits, minimal_env, run

ANY = "*"  # wildcard input format (e.g. "put any files into a ZIP")


@dataclass(frozen=True)
class Capability:
    engine: str
    operation: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    options: dict
    description: str
    multi_input: bool = False     # operation consumes all inputs together (merge, archive, images-to-pdf)
    min_inputs: int = 1

    def accepts(self, fmt: str) -> bool:
        return ANY in self.inputs or fmt in self.inputs


@dataclass
class EngineInfo:
    id: str
    available: bool
    version: str = ""
    reason: str = ""
    licence: str = ""
    features: dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskSpec:
    engine: str
    operation: str
    inputs: list[str]            # absolute scratch paths with our own safe names
    input_formats: list[str]
    input_names: list[str]       # sanitised display names (for archive member names / output stems)
    target: str
    options: dict
    out_dir: str
    out_stem: str

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class Output:
    path: Path
    fmt: str
    expect: dict = field(default_factory=dict)   # what verification must observe (pages, size, duration…)


@dataclass
class RunContext:
    policy: Policy
    workdir: Path
    progress: Callable[[float], None] = lambda f: None
    cancel: threading.Event = field(default_factory=threading.Event)

    def limits(self, cap_virtual_memory: bool = True) -> Limits:
        return Limits(self.policy.task_timeout_s, self.policy.task_memory_mb, self.policy.max_output_bytes,
                      cap_virtual_memory)

    def threads(self) -> int:
        """Encoder threads per task: share the machine fairly between concurrent tasks."""
        return max(1, min(8, (os.cpu_count() or 2) // max(1, self.policy.concurrency)))


class Adapter:
    id: str = ""
    licence: str = ""

    def probe(self) -> EngineInfo:
        raise NotImplementedError

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        raise NotImplementedError

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        raise NotImplementedError

    def verify(self, out: Output, ctx: RunContext) -> dict:
        """Independently re-open the output. Return observed facts; raise OUTPUT_INVALID on mismatch."""
        raise NotImplementedError


# ------------------------------------------------------------------ Python worker bridge
def _worker_env(workdir: Path) -> dict[str, str]:
    # The child gets exactly our import path (trusted dirs), nothing from the scratch dir.
    paths = [p for p in sys.path if p and os.path.isdir(p)]
    return minimal_env(workdir, {"PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1",
                                 "PYTHONIOENCODING": "utf-8"})


def run_python_worker(request: dict, ctx: RunContext) -> dict:
    """Run openconvert.worker in a limited subprocess; return its result dict or raise."""
    if getattr(sys, "frozen", False):
        # Desktop build (PyInstaller): the bundled executable re-enters itself in worker mode.
        argv = [sys.executable, "--openconvert-worker"]
    else:
        argv = [sys.executable, "-P", "-s", "-m", "openconvert.worker"]  # -P: never import from cwd
    payload = json.dumps({**request, "policy": asdict(ctx.policy)}).encode()

    def on_line(line: str):
        if line.startswith("@@PROGRESS "):
            ctx.progress(float(line.split()[1]))

    res = run(argv, cwd=ctx.workdir, limits=ctx.limits(), env=_worker_env(ctx.workdir),
              stdin_data=payload, on_stdout_line=on_line, cancel=ctx.cancel)
    if res.cancelled:
        raise ConversionError(E.CANCELLED, "cancelled")
    if res.timed_out:
        raise ConversionError(E.ENGINE_TIMEOUT, f"exceeded {ctx.policy.task_timeout_s:.0f}s")
    result = None
    for line in res.stdout.splitlines():
        if line.startswith("@@RESULT "):
            result = json.loads(line[len("@@RESULT "):])
    if result is None:
        if res.memory_exceeded:
            raise ConversionError(E.RESOURCE_LIMIT, f"memory limit {ctx.policy.task_memory_mb} MB exceeded")
        tail = res.stderr.strip().splitlines()[-1:] or [f"exit code {res.returncode}"]
        raise ConversionError(E.ENGINE_FAILED, f"worker crashed: {tail[0][:300]}")
    if "error" in result:
        raise ConversionError(result["error"], result.get("message", ""))
    return result

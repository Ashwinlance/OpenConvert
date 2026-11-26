"""Run engine processes with argv lists only, a minimal environment, a private
working directory, a wall-clock timeout, a memory ceiling and whole-tree kill.

Windows: Job Object (per-process memory limit, kill-on-close, tree termination).
POSIX:   new session + setrlimit (address space, CPU seconds, file size) + killpg.

This is OS-level containment for the desktop/single-node case. Server deployments
additionally run workers in network-less containers (docs/architecture/security-and-privacy.md).
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_ENV_ALLOW = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL", "TZ")


@dataclass(frozen=True)
class Limits:
    timeout_s: float = 600.0
    memory_mb: int = 2048
    max_file_bytes: int = 16 * 1024**3
    # POSIX only: RLIMIT_AS caps *virtual* address space, which multithreaded encoders and
    # Chromium-based engines reserve far beyond what they use. We cap it at VM_FACTOR × memory_mb
    # as a backstop; resident memory is enforced by the container's cgroup (compose mem_limit).
    # Engines that reserve huge virtual ranges by design (Calibre's Qt WebEngine) opt out.
    cap_virtual_memory: bool = True


VM_FACTOR = 4


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str
    elapsed_s: float
    timed_out: bool = False
    memory_exceeded: bool = False
    cancelled: bool = False


def minimal_env(workdir: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: os.environ[k] for k in _ENV_ALLOW if k in os.environ}
    env.update({"TMP": str(workdir), "TEMP": str(workdir), "TMPDIR": str(workdir), "HOME": str(workdir)})
    if extra:
        env.update(extra)
    return env


# ----------------------------------------------------------------- Windows Job Object
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in
                    ("r", "w", "o", "rb", "wb", "ob")]

    class _Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _Ext(ctypes.Structure):
        _fields_ = [("Basic", _Basic), ("Io", _IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    _EXT_INFO = 9
    _LIMIT_JOB_MEMORY = 0x200
    _LIMIT_DIE_ON_UNHANDLED = 0x400
    _LIMIT_KILL_ON_CLOSE = 0x2000
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    _k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    _k32.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
    _k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    _k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    _k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _ntdll = ctypes.WinDLL("ntdll")
    _ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
    _CREATE_SUSPENDED = 0x00000004

    class _Job:
        def __init__(self, memory_mb: int):
            self.limit = memory_mb * 1024 * 1024
            self.h = _k32.CreateJobObjectW(None, None)
            if not self.h:
                raise OSError(ctypes.get_last_error(), "CreateJobObject failed")
            info = _Ext()
            info.Basic.LimitFlags = _LIMIT_JOB_MEMORY | _LIMIT_KILL_ON_CLOSE | _LIMIT_DIE_ON_UNHANDLED
            info.JobMemoryLimit = self.limit  # whole tree, so a child cannot escape by spawning
            if not _k32.SetInformationJobObject(self.h, _EXT_INFO, ctypes.byref(info), ctypes.sizeof(info)):
                raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")

        def assign(self, proc: subprocess.Popen) -> None:
            if not _k32.AssignProcessToJobObject(self.h, int(proc._handle)):  # noqa: SLF001
                raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed")

        def peak(self) -> int:
            info = _Ext()
            _k32.QueryInformationJobObject(self.h, _EXT_INFO, ctypes.byref(info), ctypes.sizeof(info), None)
            return info.PeakJobMemoryUsed

        def kill(self) -> None:
            _k32.TerminateJobObject(self.h, 1)

        def close(self) -> None:
            _k32.CloseHandle(self.h)  # KILL_ON_CLOSE ends any survivor


def _posix_preexec(limits: Limits):  # pragma: no cover - exercised on POSIX CI
    def apply():
        import resource
        def cap(kind, value):
            # Never *raise* the hard limit, and do not abort the whole task if one limit is
            # unsupported on this OS (e.g. RLIMIT_AS on macOS); the others still apply.
            try:
                _soft, hard = resource.getrlimit(kind)
                value = value if hard == resource.RLIM_INFINITY else min(value, hard)
                resource.setrlimit(kind, (value, value))
            except (ValueError, OSError):
                pass

        if limits.cap_virtual_memory:
            cap(resource.RLIMIT_AS, limits.memory_mb * VM_FACTOR * 1024 * 1024)
        # CPU seconds accumulate across threads, so the budget scales with cores (wall clock is enforced separately).
        cap(resource.RLIMIT_CPU, int(limits.timeout_s * (os.cpu_count() or 1)) + 5)
        cap(resource.RLIMIT_FSIZE, limits.max_file_bytes)
        cap(resource.RLIMIT_CORE, 0)
    return apply


def run(argv: list[str], *, cwd: Path, limits: Limits, env: dict[str, str] | None = None,
        stdin_data: bytes | None = None, on_stdout_line: Callable[[str], None] | None = None,
        cancel: threading.Event | None = None) -> Result:
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        raise TypeError("argv must be a non-empty list of str (shell strings are never accepted)")
    env = env if env is not None else minimal_env(cwd)
    kwargs: dict = {}
    job = None
    if sys.platform == "win32":
        # Start suspended, put the process in its Job Object, *then* let it run: no unconfined window (KI-003).
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP | _CREATE_SUSPENDED
    else:
        kwargs["start_new_session"] = True
        kwargs["preexec_fn"] = _posix_preexec(limits)

    started = time.monotonic()
    proc = subprocess.Popen(  # noqa: S603 - argv list, shell=False (default) by design
        argv, cwd=str(cwd), env=env, shell=False,
        stdin=subprocess.PIPE if stdin_data is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs)
    if sys.platform == "win32":
        job = _Job(limits.memory_mb)
        try:
            job.assign(proc)
        except OSError:
            proc.kill()
            job.close()
            raise
        if _ntdll.NtResumeProcess(int(proc._handle)) != 0:  # noqa: SLF001
            job.kill()
            job.close()
            raise OSError("could not resume sandboxed process")

    out_tail: deque[str] = deque(maxlen=400)
    err_tail: deque[str] = deque(maxlen=400)

    def pump(stream, tail, cb):
        for raw in iter(stream.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            tail.append(line)
            if cb:
                try:
                    cb(line)
                except Exception:  # noqa: BLE001 - progress callbacks must never kill the run
                    pass
        stream.close()

    threads = [threading.Thread(target=pump, args=(proc.stdout, out_tail, on_stdout_line), daemon=True),
               threading.Thread(target=pump, args=(proc.stderr, err_tail, None), daemon=True)]
    for t in threads:
        t.start()
    if stdin_data is not None:
        try:
            proc.stdin.write(stdin_data)
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass

    timed_out = cancelled = False
    deadline = started + limits.timeout_s
    while proc.poll() is None:
        if cancel is not None and cancel.is_set():
            cancelled = True
        elif time.monotonic() > deadline:
            timed_out = True
        if timed_out or cancelled:
            _kill(proc, job)
            break
        time.sleep(0.05)
    proc.wait()
    for t in threads:
        t.join(timeout=5)

    memory_exceeded = False
    if job is not None:
        memory_exceeded = job.peak() >= job.limit * 0.95
        job.close()
    elif sys.platform != "win32" and proc.returncode < 0:
        import signal
        memory_exceeded = proc.returncode in (-signal.SIGKILL, -signal.SIGSEGV) and not timed_out
    stderr = "\n".join(err_tail)
    if "MemoryError" in stderr or "Cannot allocate memory" in stderr or "out of memory" in stderr.lower():
        memory_exceeded = True
    return Result(proc.returncode, "\n".join(out_tail), stderr, time.monotonic() - started,
                  timed_out, memory_exceeded and not timed_out, cancelled)


def _kill(proc: subprocess.Popen, job) -> None:
    if job is not None:
        job.kill()
    else:  # pragma: no cover - POSIX
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

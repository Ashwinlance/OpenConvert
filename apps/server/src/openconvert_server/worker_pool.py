"""Dispatcher threads that pull queued jobs from the store and run them with the core Runner,
plus the retention janitor."""
from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import threading
import time
import uuid
import zipfile
from pathlib import Path

from openconvert import formats
from openconvert.runner import Job, Request, Runner, State

from .store import ACTIVE, Store, dumps

log = logging.getLogger("openconvert.server")


class WorkerPool:
    def __init__(self, store: Store, runner: Runner, data_dir: Path, retention_s: int, workers: int):
        self.store, self.runner = store, runner
        self.out_root = data_dir / "outputs"
        self.out_root.mkdir(parents=True, exist_ok=True)
        self.retention_s = retention_s
        self.workers = workers
        self.running: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._threads: list[threading.Thread] = []
        self.worker_id = f"{socket.gethostname()}:{os.getpid()}"
        self._user_cancelled: set[str] = set()

    def start(self) -> None:
        n = self.store.requeue_interrupted()
        if n:
            log.warning("re-queued %d job(s) whose worker stopped heartbeating", n)
        hb = threading.Thread(target=self._heartbeat_loop, name="oc-heartbeat", daemon=True)
        hb.start()
        self._threads.append(hb)
        for i in range(self.workers):
            t = threading.Thread(target=self._loop, name=f"oc-worker-{i}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        with self._lock:
            for job in self.running.values():
                job.cancel.set()
        for t in self._threads:
            t.join(timeout=10)

    def notify(self) -> None:
        self._wake.set()

    def cancel(self, job_id: str) -> bool:
        """Cancel a job wherever it runs: locally, still queued, or in another worker process."""
        with self._lock:
            job = self.running.get(job_id)
            if job is not None:
                self._user_cancelled.add(job_id)
        if job is not None:
            job.cancel.set()
            return True
        if self.store.cancel_if_queued(job_id):
            return True
        self.store.request_cancel(job_id)  # picked up by the owning worker's heartbeat within seconds
        return True

    def _heartbeat_loop(self) -> None:
        while not self._stop.wait(2.0):
            with self._lock:
                ids = list(self.running)
            try:
                for jid in self.store.heartbeat(ids):
                    with self._lock:
                        job = self.running.get(jid)
                        self._user_cancelled.add(jid)
                    if job is not None:
                        job.cancel.set()
            except Exception:  # noqa: BLE001 - a DB hiccup must not stop heartbeating for good
                log.exception("heartbeat failed")

    # ------------------------------------------------------------------ worker loop
    def _loop(self) -> None:
        while not self._stop.is_set():
            row = self.store.claim_next(self.worker_id)
            if row is None:
                self._wake.wait(0.5)
                self._wake.clear()
                continue
            try:
                self._run(row)
            except Exception:  # noqa: BLE001 - a broken job must never kill the worker thread
                log.exception("job %s crashed the dispatcher", row["id"])
                self.store.update_job(row["id"], status="failed", error_code="engine_failed",
                                      error="internal server error", finished_at=time.time(), options_json="{}")

    def _run(self, row) -> None:
        job_id = row["id"]
        file_ids = json.loads(row["file_ids_json"])
        files = [self.store.get_file(fid, row["owner"]) for fid in file_ids]
        if any(f is None or not Path(f["path"]).exists() for f in files):
            self.store.update_job(job_id, status="failed", error_code="input_expired",
                                  error="an input file expired or was deleted", finished_at=time.time(),
                                  options_json="{}")
            return
        req = Request(row["operation"], [Path(f["path"]) for f in files], row["target"],
                      json.loads(row["options_json"]), display_names=[f["name"] for f in files])
        job = Job(id=job_id, request=req)
        with self._lock:
            self.running[job_id] = job
        last = [0.0, ""]

        def on_progress(j: Job) -> None:
            now = time.monotonic()
            if j.state.value != last[1] or now - last[0] > 0.25:
                last[0], last[1] = now, j.state.value
                if j.state not in (State.COMPLETED, State.FAILED, State.REJECTED, State.CANCELLED):
                    self.store.update_job(job_id, status=j.state.value, progress=j.progress,
                                          engine=j.engine or None, engine_version=j.engine_version or None)

        out_dir = self.out_root / job_id
        try:
            self.runner.execute_job(job, out_dir, on_progress)
        finally:
            with self._lock:
                self.running.pop(job_id, None)
        self._finish(row, job, out_dir)

    def _finish(self, row, job: Job, out_dir: Path) -> None:
        now = time.time()
        with self._lock:
            user_cancelled = row["id"] in self._user_cancelled
            self._user_cancelled.discard(row["id"])
        if job.state == State.CANCELLED and self._stop.is_set() and not user_cancelled:
            # Graceful shutdown interrupted this job: put it back for the next worker, keep its options.
            shutil.rmtree(out_dir, ignore_errors=True)
            self.store.update_job(row["id"], status="queued", progress=0, worker_id=None)
            return
        expires = now + self.retention_s
        public = job.summary()["options"]
        if job.state == State.COMPLETED:
            for out in job.outputs:
                path, fmt = out.path, out.fmt
                if path.is_dir():  # extracted archive -> deliver as one ZIP
                    zpath = path.with_name(path.name + ".zip")
                    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
                        for f in sorted(path.rglob("*")):
                            if f.is_file():
                                zf.write(f, f.relative_to(path).as_posix())
                    shutil.rmtree(path)
                    path, fmt = zpath, "zip"
                self.store.add_file(id=uuid.uuid4().hex, owner=row["owner"], role="output", job_id=row["id"],
                                    path=str(path), name=path.name, size=path.stat().st_size, sha256=None,
                                    fmt=fmt, meta_json=dumps(out.observed), created_at=now, expires_at=expires)
        else:
            shutil.rmtree(out_dir, ignore_errors=True)
        self.store.update_job(row["id"], status=job.state.value, progress=job.progress,
                              engine=job.engine or None, engine_version=job.engine_version or None,
                              target=job.target, error_code=job.error_code, error=job.error,
                              finished_at=now, expires_at=expires,
                              options_json="{}",  # secrets (PDF passwords) are not kept after the job
                              public_options_json=dumps(public))


class Janitor:
    """Deletes expired uploads/outputs and marks expired jobs. Privacy by default."""

    def __init__(self, store: Store, interval_s: float, scratch_root: Path | None = None,
                 scratch_max_age_s: float = 6 * 3600):
        self.store, self.interval_s = store, interval_s
        # Per-job scratch folders are removed by the runner when a task ends; a killed process cannot
        # do that, so orphans older than any possible live task are swept here.
        self.scratch_root, self.scratch_max_age_s = scratch_root, scratch_max_age_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="oc-janitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            try:
                self.sweep()
            except Exception:  # noqa: BLE001
                log.exception("janitor sweep failed")

    def sweep(self, now: float | None = None) -> dict:
        now = now or time.time()
        requeued = self.store.requeue_interrupted()  # jobs of crashed/killed workers
        if requeued:
            log.warning("re-queued %d job(s) from workers that stopped heartbeating", requeued)
        removed = 0
        for f in self.store.expired_files(now):
            p = Path(f["path"])
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
            if f["role"] == "output" and p.parent.exists() and not any(p.parent.iterdir()):
                p.parent.rmdir()
            self.store.delete_file_row(f["id"])
            removed += 1
        jobs = 0
        for j in self.store.expired_jobs(now):
            if j["status"] == "queued" or j["status"] in ACTIVE:
                continue  # never expire work in flight
            self.store.update_job(j["id"], status="expired", options_json="{}")
            jobs += 1
        scratch = 0
        if self.scratch_root is not None and self.scratch_root.is_dir():
            for d in self.scratch_root.iterdir():
                try:
                    if now - d.stat().st_mtime > self.scratch_max_age_s:
                        if d.is_dir():
                            shutil.rmtree(d, ignore_errors=True)
                        else:
                            d.unlink(missing_ok=True)
                        scratch += 1
                except OSError:
                    continue
        return {"files": removed, "jobs": jobs, "requeued": requeued, "scratch": scratch}


def display_name(raw: str) -> str:
    """Sanitised name for an uploaded file (keeps a recognisable extension)."""
    stem = formats.safe_stem(raw)
    lower = raw.lower()
    if lower.endswith(".tar.gz"):
        return f"{stem}.tar.gz"
    ext = "".join(c for c in Path(raw.replace("\\", "/")).suffix.lstrip(".") if c.isalnum())[:10]
    return f"{stem}.{ext}" if ext else stem

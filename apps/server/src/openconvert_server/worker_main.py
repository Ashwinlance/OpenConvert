"""`openconvert-worker`: conversion workers without an HTTP server.

Meant to run in its own container with no network, a read-only root filesystem and
cgroup limits, sharing only the data volume (and the database) with the API container.
"""
from __future__ import annotations

import logging
import signal
import threading
from dataclasses import replace

from openconvert.policy import Policy
from openconvert.registry import Registry
from openconvert.runner import Runner

from .settings import Settings
from .store import open_store
from .worker_pool import WorkerPool


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("openconvert.worker")
    settings = Settings.from_env()
    data_dir = settings.data_dir
    (data_dir / "scratch").mkdir(parents=True, exist_ok=True)
    store = open_store(data_dir, settings.database_url)
    policy = replace(Policy.from_env(), max_input_bytes=settings.max_upload_bytes)
    registry = Registry.build()
    for e in registry.engines.values():
        log.info("engine %-15s %-4s %s %s", e.id, "ok" if e.available else "N/A", e.version, e.reason)
    workers = settings.workers or policy.concurrency
    pool = WorkerPool(store, Runner(registry, policy, scratch_root=data_dir / "scratch"), data_dir,
                      settings.retention_s, workers)
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    pool.start()
    log.info("worker %s started with %d slot(s)", pool.worker_id, workers)
    while not stop.wait(1.0):
        pool.notify()  # poll the shared queue (jobs are created by another process)
    log.info("shutting down: interrupted jobs go back to the queue")
    pool.stop()


if __name__ == "__main__":
    main()

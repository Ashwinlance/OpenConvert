"""Multi-worker / self-host behaviour: exclusive claims, heartbeats, cross-process cancel,
API-only server with external workers, and the PostgreSQL store (when a URL is provided)."""
from __future__ import annotations

import os
import threading
import time
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openconvert.policy import Policy
from openconvert.runner import Job, Request, Runner, State
from openconvert_server.app import create_app
from openconvert_server.security import CSRF_HEADER
from openconvert_server.settings import Settings
from openconvert_server.store import PgStore, Store, dumps
from openconvert_server.worker_pool import WorkerPool

H = {CSRF_HEADER: "1"}
PG_URL = os.environ.get("OPENCONVERT_TEST_PG_URL")


@pytest.fixture()
def pg_url():
    """A throwaway schema per test, so tests never touch (or race) a live installation's tables."""
    if not PG_URL:
        yield None
        return
    import psycopg
    schema = f"oc_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(PG_URL, autocommit=True) as c:
        c.execute(f"CREATE SCHEMA {schema}")
    sep = "&" if "?" in PG_URL else "?"
    yield f"{PG_URL}{sep}options=-csearch_path%3D{schema}"
    with psycopg.connect(PG_URL, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {schema} CASCADE")


def _add_jobs(store: Store, n: int) -> list[str]:
    ids = []
    for i in range(n):
        jid = uuid.uuid4().hex
        store.add_job(id=jid, owner="o", status="queued", operation="convert", target="jpg", options_json="{}",
                      file_ids_json="[]", created_at=time.time() + i * 1e-6, expires_at=time.time() + 3600)
        ids.append(jid)
    return ids


def _stores(tmp_path: Path, n: int, pg_url: str | None = None):
    if pg_url:
        return [PgStore(pg_url) for _ in range(n)]
    return [Store(tmp_path / "shared.db") for _ in range(n)]  # separate connections = separate "processes"


def test_claims_are_exclusive_under_contention(tmp_path, pg_url):
    stores = _stores(tmp_path, 4, pg_url)
    ids = set(_add_jobs(stores[0], 60))
    claimed: list[str] = []
    lock = threading.Lock()

    def worker(store: Store, wid: str):
        while True:
            row = store.claim_next(wid)
            if row is None:
                return
            with lock:
                claimed.append(row["id"])

    threads = [threading.Thread(target=worker, args=(s, f"w{i}")) for i, s in enumerate(stores) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(claimed) == sorted(ids), "every job claimed exactly once"


def test_only_stale_jobs_are_requeued(tmp_path, pg_url):
    (store,) = _stores(tmp_path, 1, pg_url)
    live, stale, legacy = _add_jobs(store, 3)
    now = time.time()
    store.update_job(live, status="running", heartbeat_at=now)
    store.update_job(stale, status="running", heartbeat_at=now - 600)
    store.update_job(legacy, status="verifying")               # no heartbeat at all (crash before M3 columns)
    assert store.requeue_interrupted() == 2
    assert store.get_job(live)["status"] == "running"
    assert store.get_job(stale)["status"] == "queued" and store.get_job(legacy)["status"] == "queued"


def test_cancel_request_reaches_the_owning_worker(tmp_path, pg_url):
    (store,) = _stores(tmp_path, 1, pg_url)
    (jid,) = _add_jobs(store, 1)
    store.update_job(jid, status="running")
    assert store.heartbeat([jid]) == []
    store.request_cancel(jid)                                   # e.g. from the API container
    assert store.heartbeat([jid]) == [jid]


def test_graceful_shutdown_requeues_instead_of_cancelling(tmp_path, registry):
    store = Store(tmp_path / "db.sqlite")
    (jid,) = _add_jobs(store, 1)
    row = store.claim_next("w")
    pool = WorkerPool(store, Runner(registry, Policy()), tmp_path, 3600, 1)
    pool._stop.set()                                            # shutting down
    job = Job(id=jid, request=Request("convert", []), state=State.CANCELLED)
    pool._finish(row, job, tmp_path / "out")
    assert store.get_job(jid)["status"] == "queued"
    pool._user_cancelled.add(jid)                               # but a user cancel stays a cancel
    row = store.claim_next("w")
    pool._finish(row, job, tmp_path / "out")
    assert store.get_job(jid)["status"] == "cancelled"


def test_api_only_server_with_external_worker(tmp_path, registry, png_rgba):
    """The compose topology in one process: API (run_workers=False) + a separate worker pool + shared data dir."""
    data = tmp_path / "data"
    api = create_app(Settings(data_dir=data, run_workers=False, janitor_interval_s=3600), registry)
    with TestClient(api) as c:
        f = c.post("/api/v1/files", content=png_rgba.read_bytes(), headers={**H, "X-Filename": "a.png"}).json()
        job = c.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [f["id"]], "target": "webp"},
                     headers=H).json()
        time.sleep(1.0)
        assert c.get(f"/api/v1/jobs/{job['id']}").json()["status"] == "queued"  # nobody works in the API process
        assert c.get("/api/v1/config").json()["workers"] == "external"

        worker = WorkerPool(Store(data / "openconvert.db"), Runner(registry, Policy(), scratch_root=data / "scratch"),
                            data, 3600, 1)
        (data / "scratch").mkdir(exist_ok=True)
        worker.start()
        try:
            for _ in range(200):
                j = c.get(f"/api/v1/jobs/{job['id']}").json()
                if j["status"] == "completed":
                    break
                worker.notify()
                time.sleep(0.1)
            assert j["status"] == "completed", j
            assert c.get(j["outputs"][0]["download_url"]).content[8:12] == b"WEBP"
        finally:
            worker.stop()


@pytest.mark.skipif(not PG_URL, reason="set OPENCONVERT_TEST_PG_URL to run against PostgreSQL")
def test_full_api_flow_on_postgres(tmp_path, registry, pdf3, pdf2, pg_url):
    s = Settings(data_dir=tmp_path / "data", database_url=pg_url, janitor_interval_s=3600, workers=2)
    with TestClient(create_app(s, registry)) as c:
        ids = [c.post("/api/v1/files", content=p.read_bytes(), headers={**H, "X-Filename": p.name}).json()["id"]
               for p in (pdf3, pdf2)]
        jid = c.post("/api/v1/jobs", json={"operation": "merge", "file_ids": ids}, headers=H).json()["id"]
        for _ in range(300):
            j = c.get(f"/api/v1/jobs/{jid}").json()
            if j["status"] in ("completed", "failed", "rejected"):
                break
            time.sleep(0.1)
        assert j["status"] == "completed" and j["outputs"][0]["observed"]["pages"] == 5
        assert dumps(j)

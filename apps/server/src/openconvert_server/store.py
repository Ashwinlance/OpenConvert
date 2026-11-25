"""Persistence for files, jobs and the job queue (ADR-003, ADR-011).

Two backends behind one interface:
- `Store` — SQLite (default; every mode). Claims are a single `UPDATE … RETURNING`,
  so they are atomic across processes sharing the file (e.g. worker containers on one host).
- `PgStore` — PostgreSQL for multi-node deployments; claims use `FOR UPDATE SKIP LOCKED`.

Workers heartbeat their running jobs; only jobs whose heartbeat went stale (crashed or
killed worker) are re-queued, so one worker restarting never steals another's live job.
Cancellation is a database flag, so the API process can cancel work running elsewhere.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
_TABLES = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('upload', 'output')),
    job_id TEXT,
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    size BIGINT NOT NULL,
    sha256 TEXT,
    fmt TEXT,
    meta_json TEXT,
    created_at {F} NOT NULL,
    expires_at {F} NOT NULL
);
CREATE INDEX IF NOT EXISTS files_owner ON files(owner);
CREATE INDEX IF NOT EXISTS files_expiry ON files(expires_at);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    operation TEXT NOT NULL,
    target TEXT,
    options_json TEXT NOT NULL,
    file_ids_json TEXT NOT NULL,
    engine TEXT, engine_version TEXT,
    progress {F} NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    error_code TEXT, error TEXT,
    public_options_json TEXT,
    created_at {F} NOT NULL, started_at {F}, finished_at {F},
    expires_at {F} NOT NULL,
    worker_id TEXT, heartbeat_at {F},
    cancel_requested INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(status, created_at);
CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner, created_at)
"""
# columns added after schema v1 (SQLite databases created by M2 are upgraded in place)
_V2_COLUMNS = {"worker_id": "TEXT", "heartbeat_at": "REAL", "cancel_requested": "INTEGER NOT NULL DEFAULT 0"}
ACTIVE = ("ingesting", "validating", "running", "verifying")
TERMINAL = ("completed", "rejected", "failed", "cancelled", "expired")
STALE_AFTER_S = 120.0


class Store:
    placeholder = "?"

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._local = threading.local()
        c = self._conn()
        for stmt in _TABLES.format(F="REAL").split(";"):
            if stmt.strip():
                c.execute(stmt)
        have = {r["name"] for r in c.execute("PRAGMA table_info(jobs)").fetchall()}
        for col, decl in _V2_COLUMNS.items():
            if col not in have:
                c.execute(f"ALTER TABLE jobs ADD COLUMN {col} {decl}")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))

    def _conn(self):
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=30000")
            self._local.conn = c
        return c

    def _exec(self, sql: str, args: tuple = ()):
        if self.placeholder != "?":
            sql = sql.replace("?", self.placeholder)
        with self._lock:
            return self._conn().execute(sql, args)

    # ------------------------------------------------------------------ files
    def add_file(self, **f: Any) -> None:
        self._exec(f"INSERT INTO files ({','.join(f)}) VALUES ({','.join('?' * len(f))})", tuple(f.values()))

    def get_file(self, file_id: str, owner: str | None = None):
        if owner is None:
            return self._exec("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        return self._exec("SELECT * FROM files WHERE id=? AND owner=?", (file_id, owner)).fetchone()

    def job_files(self, job_id: str) -> list:
        return self._exec("SELECT * FROM files WHERE job_id=? AND role='output' ORDER BY created_at, name",
                          (job_id,)).fetchall()

    def delete_file_row(self, file_id: str) -> None:
        self._exec("DELETE FROM files WHERE id=?", (file_id,))

    def expired_files(self, now: float) -> list:
        return self._exec("SELECT * FROM files WHERE expires_at <= ?", (now,)).fetchall()

    # ------------------------------------------------------------------ jobs
    def add_job(self, **j: Any) -> None:
        self._exec(f"INSERT INTO jobs ({','.join(j)}) VALUES ({','.join('?' * len(j))})", tuple(j.values()))

    def get_job(self, job_id: str, owner: str | None = None):
        if owner is None:
            return self._exec("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return self._exec("SELECT * FROM jobs WHERE id=? AND owner=?", (job_id, owner)).fetchone()

    def list_jobs(self, owner: str, limit: int = 100) -> list:
        return self._exec("SELECT * FROM jobs WHERE owner=? ORDER BY created_at DESC LIMIT ?", (owner, limit)).fetchall()

    _CLAIM = ("UPDATE jobs SET status='running', started_at=?, heartbeat_at=?, worker_id=?, attempts=attempts+1 "
              "WHERE id = (SELECT id FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1{lock}) "
              "AND status='queued' RETURNING *")

    def claim_next(self, worker_id: str = "local"):
        """Atomically move the oldest queued job to 'running' and return it (or None)."""
        now = time.time()
        return self._exec(self._CLAIM.format(lock=""), (now, now, worker_id)).fetchone()

    def update_job(self, job_id: str, **fields: Any) -> None:
        sets = ",".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE jobs SET {sets} WHERE id=?", (*fields.values(), job_id))

    def heartbeat(self, job_ids: list[str]) -> list[str]:
        """Refresh heartbeats; return the ids among them whose cancellation was requested."""
        if not job_ids:
            return []
        marks = ",".join("?" * len(job_ids))
        self._exec(f"UPDATE jobs SET heartbeat_at=? WHERE id IN ({marks})", (time.time(), *job_ids))
        rows = self._exec(f"SELECT id FROM jobs WHERE cancel_requested=1 AND id IN ({marks})", tuple(job_ids))
        return [r["id"] for r in rows.fetchall()]

    def request_cancel(self, job_id: str) -> None:
        self._exec("UPDATE jobs SET cancel_requested=1 WHERE id=?", (job_id,))

    def cancel_if_queued(self, job_id: str) -> bool:
        cur = self._exec("UPDATE jobs SET status='cancelled', finished_at=?, options_json='{}', "
                         "error_code='cancelled', error='cancelled' WHERE id=? AND status='queued'",
                         (time.time(), job_id))
        return cur.rowcount == 1

    def requeue_interrupted(self, stale_after_s: float = STALE_AFTER_S) -> int:
        """Jobs whose worker stopped heartbeating (crash, kill, restart) go back to the queue."""
        cutoff = time.time() - stale_after_s
        marks = ",".join("?" * len(ACTIVE))
        return self._exec(f"UPDATE jobs SET status='queued', progress=0, worker_id=NULL WHERE status IN ({marks}) "
                          f"AND (heartbeat_at IS NULL OR heartbeat_at < ?)", (*ACTIVE, cutoff)).rowcount

    def expired_jobs(self, now: float) -> list:
        return self._exec("SELECT * FROM jobs WHERE expires_at <= ? AND status != 'expired'", (now,)).fetchall()

    def count_queued(self) -> int:
        return self._exec("SELECT COUNT(*) AS n FROM jobs WHERE status='queued'").fetchone()["n"]


class PgStore(Store):
    """PostgreSQL backend (psycopg 3). Same methods; claims skip rows locked by other workers."""
    placeholder = "%s"

    def __init__(self, url: str):
        import psycopg  # noqa: F401 - fail fast with a clear ImportError if missing
        self.url = url
        self._lock = threading.RLock()
        self._local = threading.local()
        c = self._conn()
        for stmt in _TABLES.format(F="DOUBLE PRECISION").split(";"):
            if stmt.strip():
                c.execute(stmt)
        c.execute("INSERT INTO meta VALUES ('schema_version', %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                  (str(SCHEMA_VERSION),))

    def _conn(self):
        c = getattr(self._local, "conn", None)
        if c is None or c.closed:
            import psycopg
            from psycopg.rows import dict_row
            c = psycopg.connect(self.url, autocommit=True, row_factory=dict_row)
            self._local.conn = c
        return c

    def claim_next(self, worker_id: str = "local"):
        now = time.time()
        return self._exec(self._CLAIM.format(lock=" FOR UPDATE SKIP LOCKED"), (now, now, worker_id)).fetchone()


def open_store(data_dir: Path, database_url: str | None = None) -> Store:
    if database_url and database_url.startswith(("postgres://", "postgresql://")):
        return PgStore(database_url)
    return Store(data_dir / "openconvert.db")


def dumps(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), default=str)

"""SQLite persistence: files, jobs and the job queue (ADR-003, ADR-011).

Single-node store. A single write lock serialises claims, so a queued job is
handed to exactly one worker. A PostgreSQL implementation (SKIP LOCKED) for
multi-node deployments is planned for M3 behind the same methods.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('upload', 'output')),
    job_id TEXT,
    path TEXT NOT NULL,              -- internal; never returned by the API
    name TEXT NOT NULL,              -- sanitised display name
    size INTEGER NOT NULL,
    sha256 TEXT,
    fmt TEXT,
    meta_json TEXT,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS files_owner ON files(owner);
CREATE INDEX IF NOT EXISTS files_expiry ON files(expires_at);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    operation TEXT NOT NULL,
    target TEXT,
    options_json TEXT NOT NULL,      -- may hold secrets (PDF passwords); wiped when the job ends
    file_ids_json TEXT NOT NULL,
    engine TEXT, engine_version TEXT,
    progress REAL NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    error_code TEXT, error TEXT,
    public_options_json TEXT,
    created_at REAL NOT NULL, started_at REAL, finished_at REAL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(status, created_at);
CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner, created_at);
"""
ACTIVE = ("ingesting", "validating", "running", "verifying")
TERMINAL = ("completed", "rejected", "failed", "cancelled", "expired")


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._local = threading.local()
        with self._conn() as c:
            c.executescript(_SCHEMA)
            c.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))

    def _conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA busy_timeout=30000")
            self._local.conn = c
        return c

    def _exec(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn().execute(sql, args)

    # ------------------------------------------------------------------ files
    def add_file(self, **f: Any) -> None:
        cols = ",".join(f)
        self._exec(f"INSERT INTO files ({cols}) VALUES ({','.join('?' * len(f))})", tuple(f.values()))

    def get_file(self, file_id: str, owner: str | None = None) -> sqlite3.Row | None:
        if owner is None:
            return self._exec("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        return self._exec("SELECT * FROM files WHERE id=? AND owner=?", (file_id, owner)).fetchone()

    def job_files(self, job_id: str) -> list[sqlite3.Row]:
        return self._exec("SELECT * FROM files WHERE job_id=? AND role='output' ORDER BY created_at, name",
                          (job_id,)).fetchall()

    def delete_file_row(self, file_id: str) -> None:
        self._exec("DELETE FROM files WHERE id=?", (file_id,))

    def expired_files(self, now: float) -> list[sqlite3.Row]:
        return self._exec("SELECT * FROM files WHERE expires_at <= ?", (now,)).fetchall()

    # ------------------------------------------------------------------ jobs
    def add_job(self, **j: Any) -> None:
        cols = ",".join(j)
        self._exec(f"INSERT INTO jobs ({cols}) VALUES ({','.join('?' * len(j))})", tuple(j.values()))

    def get_job(self, job_id: str, owner: str | None = None) -> sqlite3.Row | None:
        if owner is None:
            return self._exec("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return self._exec("SELECT * FROM jobs WHERE id=? AND owner=?", (job_id, owner)).fetchone()

    def list_jobs(self, owner: str, limit: int = 100) -> list[sqlite3.Row]:
        return self._exec("SELECT * FROM jobs WHERE owner=? ORDER BY created_at DESC LIMIT ?", (owner, limit)).fetchall()

    def claim_next(self) -> sqlite3.Row | None:
        """Atomically move the oldest queued job to 'running' and return it."""
        with self._lock:
            row = self._conn().execute(
                "SELECT id FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
            if row is None:
                return None
            self._conn().execute("UPDATE jobs SET status='running', started_at=?, attempts=attempts+1 "
                                 "WHERE id=? AND status='queued'", (time.time(), row["id"]))
            return self.get_job(row["id"])

    def update_job(self, job_id: str, **fields: Any) -> None:
        sets = ",".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE jobs SET {sets} WHERE id=?", (*fields.values(), job_id))

    def cancel_if_queued(self, job_id: str) -> bool:
        cur = self._exec("UPDATE jobs SET status='cancelled', finished_at=?, options_json='{}', "
                         "error_code='cancelled', error='cancelled' WHERE id=? AND status='queued'",
                         (time.time(), job_id))
        return cur.rowcount == 1

    def requeue_interrupted(self) -> int:
        """After a crash/restart, jobs that were mid-flight go back to the queue."""
        return self._exec(f"UPDATE jobs SET status='queued', progress=0 WHERE status IN "
                          f"({','.join('?' * len(ACTIVE))})", ACTIVE).rowcount

    def expired_jobs(self, now: float) -> list[sqlite3.Row]:
        return self._exec("SELECT * FROM jobs WHERE expires_at <= ? AND status != 'expired'", (now,)).fetchall()

    def count_queued(self) -> int:
        return self._exec("SELECT COUNT(*) FROM jobs WHERE status='queued'").fetchone()[0]


def dumps(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), default=str)

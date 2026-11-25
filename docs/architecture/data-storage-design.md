# Data & Storage Design

## 1. Database (SQLAlchemy 2; SQLite default, PostgreSQL optional; Alembic migrations)

| Table | Key columns | Notes |
|---|---|---|
| `users` | id (uuid), email (nullable), password_hash (argon2id), role, created_at | absent/unused in desktop & anonymous web |
| `sessions` | id, user_id (nullable), token_hash, expires_at | anonymous web sessions own jobs too |
| `api_tokens` | id, user_id, token_hash, name, scopes, last_used_at | free, unmetered; for automation |
| `jobs` | id, owner (session/user), status, created_at, started_at, finished_at, expires_at, error_code, error_msg, priority | |
| `tasks` | id, job_id, name, kind, operation, engine, engine_version, options_json, depends_on, status, attempts, progress, started_at, finished_at, error_code | DAG within a job |
| `files` | id, job_id, task_id, role (input/intermediate/output), storage_key, original_name, safe_name, detected_format, size, sha256, metadata_json, created_at, purged_at | names never used as paths |
| `audit_log` | id, ts, actor, action, target, ip_hash | admin/self-host; no file contents |
| `settings` | key, value_json | policy overrides |

Queue = `tasks` rows with `status='queued'`, claimed atomically (`FOR UPDATE SKIP LOCKED` on Postgres; `BEGIN IMMEDIATE` on SQLite). No separate broker required.

## 2. File storage

- `StorageBackend` interface: `put(stream) → key`, `open(key)`, `delete(key)`, `presign(key, ttl)`.
- Implementations: `LocalDisk` (default), `S3Compatible` (MinIO/AWS) for multi-node.
- Keys are random (`uuid4`), sharded `ab/cd/<uuid>`; original names stored only in DB and used for `Content-Disposition` (RFC 6266, sanitised).
- Uploads are streamed to disk in chunks (never fully into memory) with running size + hash; abort when over policy.
- Each task runs in `scratch/<job>/<task>/` created with 0700 perms; removed after the task regardless of outcome.

## 3. Retention

| Mode | Default |
|---|---|
| Web | inputs deleted when job completes; outputs after 1 h; metadata rows after 24 h |
| Self-host | admin-configurable (defaults as web) |
| Desktop | only scratch is purged; user files untouched; history kept locally (clearable) |

A janitor task purges expired files and verifies disk usage stays under the policy quota.

## 4. Privacy

No file contents or names in logs by default (names are hashed in logs); no third-party analytics; optional, self-hosted, aggregate-only metrics (Prometheus) for admins.

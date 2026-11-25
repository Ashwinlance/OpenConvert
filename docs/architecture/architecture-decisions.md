# Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| 001 | Shared Python core for all modes | Accepted (with approved architecture) |
| 002 | Vite + React SPA instead of Next.js | **Accepted** (founder approved 2026-11-25) |
| 003 | Built-in DB-backed queue; Redis optional; no Celery | Accepted (with approved architecture) |
| 004 | Engines run out-of-process with argv lists | Accepted (security baseline) |
| 005 | Registry-driven tools with JSON Schema options | Proposed |
| 006 | Project licence AGPL-3.0-or-later | **Accepted** (founder approved 2026-11-25) |
| 007 | Pin modern FFmpeg (>= 6); core refuses older builds | Accepted — enforced in code; KI-001 resolved with 7.1 |
| 008 | No third-party analytics/ads in any build | Accepted (principle) |
| 009 | Heavy engines provisioned on first use in desktop | Proposed |
| 010 | Default to royalty-free codecs in shipped binaries pending legal review | **Proposed — legal review** |
| 011 | M2 store uses stdlib `sqlite3` behind a `Store` class; SQLAlchemy/Postgres arrive with M3 multi-node | Accepted (M2) |
| 012 | Uploads are raw-body streams (not multipart) so size limits abort early, with no temp spooling | Accepted (M2) |
| 013 | Anonymous sessions (hashed cookie) + custom-header CSRF guard; bearer-token mode for desktop/private installs | Accepted (M2) |

## ADR-001 Shared Python core
**Context:** three deployment modes must behave identically. **Decision:** `openconvert-core` contains detection, registry, planner, adapters, runner and verification; FastAPI server and Tauri sidecar both embed it. **Consequences:** desktop ships a frozen Python (≈40–60 MB); one implementation to test. **Rejected:** Rust core (duplicated logic), Node core (weaker media/PDF library ecosystem).

## ADR-002 Vite SPA
**Context:** Tauri serves static files; Next static export removes SSR/API routes. **Decision:** Vite + React + TS + Tailwind + Radix. **Consequences:** identical bundle everywhere, simpler build; public-instance SEO pages pre-rendered separately. **Rejected:** Next.js (complexity without benefit in 2 of 3 modes), SvelteKit (good option; React chosen for contributor pool and Radix/shadcn accessibility primitives).

## ADR-003 Queue
**Context:** Celery lacks official Windows support; desktop needs zero external services. **Decision:** tasks table as queue + async worker pool, process-level parallelism; Redis-backed dispatcher plugin for multi-node. **Consequences:** fewer moving parts; Postgres `SKIP LOCKED` scales to moderate multi-worker loads.

## ADR-004 Out-of-process engines
Even pure-Python libs that parse complex formats (pypdf) run in a worker subprocess with limits, so a hang or memory blow-up kills one task, not the server.

## ADR-006 Licence
See `LICENSE-RECOMMENDATION.md`.

## ADR-007 FFmpeg version
Spike found a timestamp defect with HEVC/MKV on FFmpeg 4.2.2 that did not occur on 9.0.2. Pin a maintained release and record version in every task result.

## ADR-011 SQLite store without an ORM (M2)
**Context:** M2 needs persistence for files/jobs and a queue on one node, in every mode, with zero extra services. **Decision:** a small `Store` class over stdlib `sqlite3` (WAL, one write lock serialises job claims). **Consequences:** no ORM dependency, simple to audit; schema versioned in a `meta` table. **Revisit:** M3 adds a PostgreSQL implementation (`FOR UPDATE SKIP LOCKED`) behind the same methods; SQLAlchemy/Alembic will be adopted then if both backends need shared migrations. *Deviation from data-storage-design.md, recorded deliberately.*

## ADR-012 Raw-body uploads
**Context:** multipart parsers spool the whole file to disk before the app sees it, so an oversized upload consumes disk before being rejected. **Decision:** `POST /api/v1/files` takes the file as the request body with `X-Filename`; the server streams to storage, hashing as it goes, and aborts the moment the limit is crossed (and up front from `Content-Length`). **Consequences:** browser uses XHR for byte-level upload progress.

## ADR-013 Sessions and CSRF
**Decision:** anonymous random session cookie (HttpOnly, SameSite=Lax; only its SHA-256 is stored), ownership checks on every object (other sessions get 404). Unsafe methods require the `X-OpenConvert-Request: 1` header — cross-site forms cannot send it and cross-origin fetches would need a CORS preflight the server never grants. Optional `auth_token` setting switches to bearer auth for desktop/private installs. Downloads use short-lived HMAC-signed URLs (no cookie needed, works for `<a download>`).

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
| 014 | Image installs Python packages offline from a host-built wheelhouse (build context) | Accepted (M3) |
| 015 | Worker heartbeats + DB cancel flag; only stale jobs are re-queued; separate API and worker containers | Accepted (M3) |
| 016 | POSIX virtual-memory cap = 4 × task memory (backstop); resident memory enforced by cgroups | Accepted (M3) |
| 017 | Desktop = Tauri shell + frozen server sidecar on loopback; per-launch token via init script; Host allow-list; navigation locked to the sidecar | Accepted (M4) |
| 018 | Windows sandbox starts processes suspended and resumes after Job assignment (closes KI-003) | Accepted (M4) |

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

## ADR-014 Offline wheelhouse for the image
**Context:** on the development machine, Avast re-signs HTTPS traffic. Containers rightly don't trust that root, so `pip`/`npm` inside `docker build` failed certificate verification. Disabling verification is not acceptable. **Decision:** `fetch_wheels.py` downloads pinned Linux wheels on the host, which already trusts the network path, and builds OpenConvert's own wheels. The Dockerfile installs with `--no-index` from a `wheels` build context. The web UI is built and tested on the host or in CI and copied in. **Consequences:** reproducible, offline-capable (air-gapped self-hosting) builds, with one extra build step that CI also runs.

## ADR-015 Multi-process workers
**Decision:** `claim_next` is a single `UPDATE … RETURNING` (SQLite) or `FOR UPDATE SKIP LOCKED` (PostgreSQL), so claims are exclusive across processes. Workers heartbeat every 2 s. `requeue_interrupted` only touches jobs whose heartbeat is older than 120 s, so a starting worker never steals live jobs. Cancellation is a DB flag that the owning worker's heartbeat picks up. A graceful shutdown re-queues in-flight jobs. The API container runs no conversions. **Verified:** 12-claimer race on PostgreSQL, a 30-job burst split 10/10/10, and SIGKILL mid-encode recovered on another worker.

## ADR-016 Memory limits on Linux
**Context:** `RLIMIT_AS` limits *virtual* address space. Multithreaded encoders (x264, libvpx) and Chromium (Calibre's PDF output) reserve far more than they use, and a 2 GB cap broke them. **Decision:** the virtual cap is `VM_FACTOR`=4 × `task_memory_mb` as a backstop against runaway allocations. Calibre opts out. Real (resident) memory is bounded by the worker container's cgroup on Linux and by Job Object committed-memory limits on Windows. CPU-time limits scale with cores. **Trade-off:** on a bare-metal Linux install without containers, per-task resident memory is not hard-capped. Per-task cgroups are a future option (systemd-run or cgroupfs delegation).

## ADR-017 Desktop architecture
**Decision:** the Tauri 2 shell starts the PyInstaller-frozen OpenConvert server (the same code as web/self-host) on `127.0.0.1:<random>`. It passes a 256-bit per-launch token and a Host allow-list via environment variables (never argv), injects the token with `initialization_script`, and restricts navigation to the loading page and the sidecar origin. The page gets no Tauri IPC (`withGlobalTauri: false`, no capabilities). The sidecar exits when the shell's PID disappears. Sandboxed tasks re-enter the frozen executable. **Why:** one code path for all three modes (ADR-001); no Rust re-implementation; the local API is protected against other local software and DNS rebinding. **Costs:** 145 MB installed; about 1 s per-task start in the frozen build; token mode polls instead of using SSE.

## ADR-018 Suspended start on Windows
`CREATE_SUSPENDED` → `AssignProcessToJobObject` → `NtResumeProcess`. The engine never runs a single instruction outside its memory and kill-on-close limits.

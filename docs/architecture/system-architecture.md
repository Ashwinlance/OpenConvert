# System Architecture

Status: **PROPOSED — awaiting founder approval** (deviations from the brief are marked ⚑).

## 1. Evaluation of the proposed stack

| Layer | Brief proposed | Recommendation | Why |
|---|---|---|---|
| Web UI | Next.js + TS + Tailwind | ⚑ **Vite + React + TypeScript + Tailwind + Radix UI primitives** (static SPA) | All three modes need the *same* static bundle. Tauri loads static assets only; Next.js under `output: "export"` drops SSR, API routes, middleware and image optimisation — we would carry Next's complexity without its features. A Vite SPA is smaller, builds faster, and is identical in web/desktop/self-host. SEO landing pages for public instances are pre-rendered at build time (vite-ssg or a small Astro site) — optional, not needed for desktop. |
| Desktop | Tauri 2 | **Tauri 2** ✔ | ~10× smaller than Electron, MIT/Apache, Windows/macOS/Linux, sidecar support for bundling the Python engine host and engine binaries. |
| Backend | Python + FastAPI | **Python 3.12 + FastAPI** ✔ | The conversion ecosystem (Pillow, pypdf, pyvips, rawpy, OCRmyPDF bindings) is Python-first; FastAPI gives OpenAPI for free. |
| Queue | local + optional Redis | ✔ **built-in SQLite/Postgres-backed queue + in-process worker pool**, Redis optional ⚑ (not Celery) | Celery does not support Windows officially → unusable for desktop; built-in queue keeps one code path for all modes. Redis adapter only for multi-node self-host. |
| DB | SQLite / Postgres | ✔ via SQLAlchemy 2 + Alembic | same models both ways |
| Tests | Pytest, Playwright, Vitest | ✔ + engine matrix in CI (Linux/Windows/macOS) | |
| Repo | GitHub monorepo | ✔ | |

Alternatives considered: Electron (heavier, larger attack surface); a Rust conversion core inside Tauri (duplicates logic the web/self-host server needs; Python bindings ecosystem richer); pure in-browser WASM (ffmpeg.wasm, pdf-lib) — attractive for privacy on public web instances but slow (single-thread or COOP/COEP-gated threads) and memory-capped; kept as a **future optional "process in my browser" mode** for small files.

## 2. Component view

```
                 ┌──────────────────────── apps/web (Vite SPA) ────────────────────────┐
                 │ tool catalogue (from registry) · upload/drop · settings forms         │
                 │ (rendered from JSON Schema) · job list · SSE progress · downloads     │
                 └───────────────▲───────────────────────────────▲───────────────────────┘
                     HTTP/SSE     │ same REST API                 │ Tauri webview
          ┌───────────────────────┴───────────┐        ┌──────────┴───────────────┐
          │ apps/server (FastAPI)             │        │ apps/desktop (Tauri 2)    │
          │ auth (optional) · upload · jobs   │        │ spawns local server as    │
          │ policy/limits · downloads · admin │        │ sidecar on 127.0.0.1 with │
          └───────────────┬───────────────────┘        │ per-launch token          │
                          │ Python API                 └──────────┬───────────────┘
          ┌───────────────┴────────────────────────────────────────┴────────────┐
          │ packages/core (openconvert-core) — shared by every mode              │
          │ detection · registry · planner · job model · runner · adapters ·    │
          │ verification · storage interface · resource policy                  │
          └───────────────┬──────────────────────────────────────────────────────┘
                          │ subprocess (argv lists) / in-process for pure-Python libs
        ┌─────────┬───────┴──┬──────────┬──────────┬───────────┬───────────┐
        FFmpeg   Pillow/vips  pypdf/qpdf  LibreOffice Ghostscript  Calibre ...
```

## 3. Key principles

1. **One core, three shells.** Everything that decides *what* to run lives in `packages/core`; shells only handle transport, auth and packaging.
2. **Registry-driven UI.** The UI never hard-codes converters; it renders `/api/v1/tools` and each tool's JSON Schema.
3. **Engines are untrusted-input processors.** Run out of process with argv arrays, timeouts, resource limits, scratch dirs, no network (see security-and-privacy.md).
4. **Honest state.** Progress is engine-reported; outputs are verified before `COMPLETED`.
5. **Policy, not paywalls.** Limits come from a `Policy` object (max file size, concurrency, retention) computed from hardware and overridable by the admin.

## 4. Repository layout (target)

```
apps/web  apps/server  apps/desktop
packages/core  packages/registry (tool definitions YAML)  packages/ui (design system)
engines/ (adapter packs: ffmpeg, pillow, pdf, office, ebook, archive, ocr)
infrastructure/docker  infrastructure/compose
tests/unit tests/integration tests/engines tests/e2e tests/security tests/perf
docs/  spikes/
```

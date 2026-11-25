# Testing Strategy

## Layers
| Layer | Tool | What |
|---|---|---|
| Unit | pytest | sniffing, registry validation, option→argv mapping, planner paths, state machine |
| Engine | pytest + generated fixtures | every registry capability: run real engine, verify output (format, dims, duration, pages) — extends `spikes/engine_verification.py` |
| Integration | pytest + httpx | upload → job → worker → download, retention, cancellation, retries |
| Security | pytest | traversal names, archive bombs (ratio, nested, many-files), symlinks, oversized uploads, polyglot files, option injection attempts, FFmpeg playlist SSRF, expired/foreign download URLs, `shell=True` ban (ruff rule S602/S604) |
| Frontend | Vitest + Testing Library | schema-driven forms, queue state |
| E2E | Playwright | universal workflow per category, batch, keyboard-only, mobile viewport |
| Performance | pytest-benchmark + k6/locust | per-engine throughput, queue latency, concurrent jobs, memory ceilings |
| Desktop | Playwright against Tauri webview / WebDriver | offline mode (network adapter disabled) |

## Test files
Generated at test time (synthetic images, `lavfi` audio/video, generated PDFs/archives/documents) so the repo carries no third-party content. A small curated corpus of public-domain/CC0 samples may be added with a provenance manifest.

## Matrix
| OS | web/self-host | desktop |
|---|---|---|
| Ubuntu LTS | ✔ (Docker image with all engines) | ✔ |
| Windows 11 | server tests | ✔ |
| macOS (arm64) | server tests | ✔ |

## Current state
Phase 1 spike: 38/39 checks pass on Windows 11 (see `docs/testing/engine-verification.md`). No product tests yet — the product code does not exist yet by design (Phase boundary).

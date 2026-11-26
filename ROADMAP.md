# Roadmap

The detailed roadmap is in [docs/planning/implementation-roadmap.md](docs/planning/implementation-roadmap.md).

- [x] **Phase 1:** research, architecture and engine spike
- [x] **M1:** core foundation (detection, registry, adapters, runner, CLI, tests): 161 tests, 92% coverage
- [x] **M2:** server API and web UI: 189 Python + 14 Vitest + 12 Playwright tests
- [x] **M3:** self-hosted Docker deployment with sandboxed workers, 11 engines, PostgreSQL option: 227 tests in-container
- [x] **M4:** Tauri desktop app with offline operation: Windows installer, 13/13 installed-app checks, 12/12 e2e on the frozen server
- [ ] **M5:** format breadth (HEIC, RAW, SVG, documents, e-books, OCR)
- [ ] **M6:** hardening, performance, audits, release readiness

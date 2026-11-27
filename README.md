# OpenConvert

**Your files. Your tools. Your control.**

OpenConvert is a planned open-source file conversion platform for images, audio, video, PDFs, documents, archives and e-books. You can run it as a desktop app that works offline, host it yourself, or use it as a web app. There are no paid tiers, no quotas and no trackers. The only limits are your hardware and the settings you choose.

> **Status: M3 complete.** The core, CLI, server, web UI and a **self-hosted Docker stack with 11 conversion engines** (FFmpeg, LibreOffice, Ghostscript, qpdf, PDFium, Calibre, OCRmyPDF/Tesseract, 7-Zip, Pillow, pypdf, archives) are built and tested: 227 tests pass inside the container, plus Compose, PostgreSQL, isolation and crash-recovery checks. **M4:** a Windows desktop app (Tauri) that converts entirely on your computer is built and tested; see [docs/deployment/desktop.md](docs/deployment/desktop.md). See [PROJECT_STATUS.md](PROJECT_STATUS.md).
>
> **M5 (release readiness):** not released yet. The release recommendation, test evidence, licensing review and known limitations are in [docs/release/](docs/release/M5-RELEASE-READINESS-REPORT.md) and [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

## Self-host with Docker

See [docs/deployment/self-hosting.md](docs/deployment/self-hosting.md). In short: build the UI, build the wheelhouse, build the image, then `docker compose up -d`.

## Run the web app locally (without Docker)

```powershell
python -m pip install -e "packages/core[dev-ffmpeg]" -e apps/server
cd apps/web; npm ci; npm run build; cd ../..
openconvert-server --static apps/web/dist
```

Then open http://127.0.0.1:8765. By default the server listens only on localhost. API docs are at `/api/docs` and in [docs/api/README.md](docs/api/README.md).

## Try the core (CLI)

```powershell
python -m pip install -e "packages/core[test,dev-ffmpeg]"
openconvert engines
openconvert convert photo.png --to webp --opt quality=80 -o out
openconvert run merge a.pdf b.pdf -o out
openconvert run compress clip.mp4 --opt crf=30 --opt max_height=720 -o out
python -m pytest
```

## What's here

| Path | Contents |
|---|---|
| `docs/research/` | FreeConvert's public features, workflow, frontend, open-source engines, licensing, gap analysis |
| `docs/architecture/` | System, deployment, conversion engine, tool registry, storage, security, ADRs |
| `docs/planning/` | Requirements, roadmap, testing strategy, risks |
| `docs/testing/` | Engine verification report and raw results |
| `packages/core/` | The conversion core (`openconvert` package and CLI) |
| `apps/server/` | The HTTP server: uploads, job queue, progress streaming, signed downloads, hosting the web UI |
| `apps/web/` | The web UI (Vite, React, TypeScript, Tailwind) with Vitest and Playwright tests |
| `tests/` | Unit, engine, security and CLI tests |
| `spikes/engine_verification.py` | Runs real conversions with Pillow, FFmpeg, pypdf and the Python archive modules, then checks each output |

## Run the engine spike

```powershell
python -m pip install --user pillow pypdf cryptography imageio-ffmpeg
python spikes/engine_verification.py
```

The spike writes `docs/testing/results/engine-verification.json`.

## Principles

Everything runs offline. Your files stay with you. No feature is locked behind a payment. Engines are sandboxed. Behaviour is the same in every deployment mode. Licences are respected.

## Licence

[AGPL-3.0-or-later](LICENSE). The rationale is in [LICENSE-RECOMMENDATION.md](LICENSE-RECOMMENDATION.md).

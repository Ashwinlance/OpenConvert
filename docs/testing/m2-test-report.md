# M2 Test Report (server API and web UI)

**Date:** 2026-11-25. **Host:** Windows 11, Python 3.12.1, FastAPI 0.115.6, Uvicorn 0.32.1, Node 24.20, Vite 5.4.11, React 18.3.1, Playwright 1.49.1 (Chromium 1148), FFmpeg 7.1.

## Results

| Suite | Command | Result |
|---|---|---|
| Python: core and server | `python -m pytest --cov=openconvert --cov=openconvert_server` | **189 passed**, 0 skipped. **91%** combined coverage |
| Server API | `tests/server/test_api.py` | 28 passed (included in the 189) |
| Lint (incl. bans on shell invocation) | `ruff check packages apps/server tests spikes` | clean |
| Web: types and build | `npm run build` | clean. 55 KB gzip JS, 4 KB gzip CSS, fonts self-hosted |
| Web: unit | `npm test` (Vitest) | **14 passed** |
| End-to-end | `npm run e2e` (Playwright, real server, queue and engines) | **12 passed** (10 desktop, 2 phone viewport) |
| Engine spike | `python spikes/engine_verification.py` | 39/39 |

## What the end-to-end tests prove (real browser, real server, real engines)
1. **Image:** PNG → WebP. The download is checked byte by byte (`RIFF…WEBP`), and the page shows "verified 640×400".
2. **PDF:** two PDFs merged into `merged.pdf`, and the page shows "5 pages".
3. **Audio:** WAV → MP3 at a chosen bitrate. The file starts with an ID3 tag or MP3 frame sync, and the page shows "3.0 s".
4. **Video:** MP4 → WebM with an advanced setting (preset). The download starts with the EBML magic bytes.
5. **Detection by content:** a PNG named `.pdf` is shown as "PNG / actually PNG", and PDF tools are not offered for it.
6. **Required settings:** "Add password" keeps Start disabled until a password is entered. The output contains `/Encrypt`, and the password never appears on the page.
7. **Batch:** three files become three verified jobs, and all of them appear in History.
8. **Keyboard only:** an action can be chosen and started with the keyboard alone.
9. **Privacy:** the About page shows the engines and the real limits, and **no request goes to any host other than the server** (checked on desktop and phone).
10. **Mobile:** the full flow works on a Pixel 7 viewport with no horizontal overflow.

## What the server tests prove
- The whole lifecycle through HTTP, including SSE progress that only ever increases.
- Multi-file merge, extracting an archive (delivered as a ZIP), and packing files whose type isn't recognised.
- Validation errors come back immediately with precise codes.
- The CSRF header is enforced.
- **One session can't see or use another session's files or jobs** (they get 404).
- Signed links: tampered links, forged signatures and expired links are refused.
- Upload size limit with early abort and no leftover files.
- Rate limiting, and bearer-token mode.
- Hostile upload names.
- **Passwords are never echoed back and are wiped from the database** once the job ends.
- The janitor deletes expired uploads and outputs from disk.
- Cancelling queued jobs.
- **Restart recovery:** jobs interrupted mid-run are re-queued and complete.
- SPA hosting with immutable asset caching, and directory-traversal attempts never return the server's secret key.

## Visual check
The built UI was served by the real server and viewed in the desktop app's browser pane. It shows the brand (navy, teal, electric blue, Inter, the two-arrow mark), the four-step flow, and a completed PNG → JPG job with a verified 640×400 output and a working Download button. One copy bug was found and fixed: "1 formats".

## Defects found and fixed during M2
| # | Defect | Fix |
|---|---|---|
| 1 | Packing an unrecognised file (e.g. `.txt`) into a ZIP was rejected, because the runner refused unknown content for every operation | Added a `bin` pseudo-format that only wildcard (packing) operations accept. Converters still reject it |
| 2 | A placeholder in the UI's start logic cleared the file list even when some jobs failed to start | Only files whose jobs started are removed. Failures stay, with an explanation |
| 3 | Dead branches in the UI's plan computation | Rewritten. Covered by 5 Vitest cases |
| 4 | Two vacuous assertions in the static-hosting test (one ended in `or True`) | Replaced with real traversal probes against a planted secret file |
| 5 | Copy: "PDF · 1 formats" | Singular label |
| 6 | 31 lint findings (unused imports, import order, long lines, an unused loop variable) | Fixed. Line limit set to 140 |

## Not verified in M2
- CI on Linux and macOS: the workflow is written but has not run, because the repository has not been pushed.
- Load and performance testing beyond functional concurrency: planned for M6.
- Screen-reader testing with real assistive technology: only semantics and keyboard use were checked.
- The light theme: its colour tokens exist but it was not checked visually.

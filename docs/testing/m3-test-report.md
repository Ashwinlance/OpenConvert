# M3 Test Report (self-hosting and the remaining engines)

**Date:** 2026-11-25. **Hosts:**
- Windows 11 (local suite).
- Docker Desktop 29.8.2 (Linux VM, 16 vCPU, 8 GB). The image is based on `python:3.12-slim-trixie`.

## Engines in the image (all verified by `openconvert engines` inside the container)

| Engine | Version | Licence |
|---|---|---|
| FFmpeg | 7.1.5 (Debian) | GPL build |
| LibreOffice | 25.2.3 | MPL-2.0 |
| Ghostscript | 10.05.1 | AGPL-3.0 |
| qpdf | 12.2.0 | Apache-2.0 |
| PDFium (pypdfium2) | 4.30.0 / 6462 | Apache-2.0 / BSD |
| Calibre | 8.5.0 | GPL-3.0 |
| OCRmyPDF and Tesseract | 16.7.0 / 5.x (eng) | MPL-2.0 / Apache-2.0 |
| 7-Zip | 25.01 (DFSG build: **no RAR codec**, see the M5 correction below) | LGPL-2.1, unRAR restriction |
| Pillow (with AVIF), pypdf, Python archive modules | 13.0.0, 5.1.0 | permissive |

The image is 2.9 GB. The capability registry exposes 34 capabilities on this image.

## Results

| Suite | Where | Result |
|---|---|---|
| Full Python suite | **inside the container, every engine present** | **227 passed**, 1 skipped (the PostgreSQL test, which ran separately below) |
| Full Python suite | Windows host (engines that aren't installed skip, with the probe's reason) | 202 passed, 25 skipped, plus 4 new tests |
| PostgreSQL store | test container on the stack's network, isolated throwaway schema | **6 passed**, including 12 concurrent claimers and the full API flow |
| Compose smoke test (SQLite, 1 worker) | `python infrastructure/compose/smoke_test.py` over HTTP | 6/6 (DOCX→PDF 4.7 s, PNG→WebP 1.5 s, DOCX→ODT 2.4 s) |
| Compose smoke test (PostgreSQL, 3 workers) | same | 6/6 |
| Burst of 30 jobs (PostgreSQL, 3 workers) | HTTP | 30/30 completed in 9.6 s, **split 10/10/10** across the worker containers |
| Crash recovery | `docker kill` (SIGKILL) on the worker running a 20 s 1080p VP9 encode at 6% | **Completed on a different worker**, attempt 2, verified output (VP9 + Opus, 20.02 s). Recovery took 213 s (staleness window plus janitor interval) |
| Playwright e2e, after the UI label changes | host | 12/12 |
| Vitest | host | 14/14 |
| Lint (ruff) | host | clean |

## Worker isolation, checked from inside the running worker container

| Check | Result |
|---|---|
| TCP to 1.1.1.1:443 | **blocked** (network unreachable: internal Docker network) |
| DNS lookup of example.com | **blocked** |
| Write to `/usr/local`, append to `/etc/passwd` | **blocked** (read-only root filesystem; not root) |
| uid/gid | 10001/10001 |
| Effective capabilities | `0000000000000000`; NoNewPrivs = 1 |
| cgroup limits | memory 4 GiB, pids 512, cpu 4 cores |
| Writable locations | only `/data` (shared volume) and `/tmp` (tmpfs) |

## New real-engine coverage (`tests/engines/test_m3_engines.py`)
- **LibreOffice:**
  - DOCX → PDF with its text kept, and DOCX → ODT, RTF, TXT and DOCX.
  - TXT → DOCX: HTML inside a `.txt` file is imported as literal text, so no remote image is fetched.
  - CSV → XLSX → CSV round trip with the exact contents, and XLSX → PDF.
  - PPTX → PDF (2 pages, text kept) and PPTX → ODP.
  - A corrupt DOCX fails cleanly.
- **Ghostscript:**
  - A noisy 2400×2400 scan shrinks by more than 50% with the page count kept.
  - Compression **never returns a bigger file**: the original is kept and flagged `already_optimal`.
- **qpdf:** repairs a PDF whose xref table was removed (3 pages recovered).
- **PDFium:**
  - Exact page size at 72 dpi; a 3-page JPG export is bundled into a ZIP.
  - Password handling: password required, wrong password, correct password.
  - A per-page pixel limit is enforced.
- **Calibre:** EPUB → MOBI, AZW3, PDF (text kept), DOCX, TXT and FB2, and MOBI → EPUB.
- **OCR:**
  - An image of text becomes a searchable PDF, and "OPENCONVERT" is found in its text layer.
  - An image-only PDF becomes searchable.
- **7-Zip:**
  - ZIP → 7z (level 9) → ZIP round trip; 7z extraction.
  - Encrypted 7z (with header encryption) and encrypted ZIP: password required, wrong password, correct password.
  - A symlink inside a 7z is rejected.

## Defects found and fixed during M3 (all found by running the real engines)

| # | Defect | Fix |
|---|---|---|
| 1 | **Most video jobs failed on Linux** ("Resource temporarily unavailable", "no packets"): `RLIMIT_AS` capped *virtual* memory at 2 GB, and multithreaded encoders reserve far more address space than they use | The virtual cap is now 4 × `task_memory_mb` (`VM_FACTOR`) as a backstop. Resident memory is enforced by the container cgroup. FFmpeg threads are capped at a fair share per task |
| 2 | `RLIMIT_CPU` equalled the wall-clock timeout, but CPU-seconds accumulate across threads, so a 16-thread encoder was killed early | The CPU budget is the timeout × cores. Wall-clock time is still enforced separately |
| 3 | Calibre EPUB → PDF failed: Qt WebEngine (Chromium) reserves terabytes of virtual address space | That engine opts out of the virtual cap (`cap_virtual_memory=False`). The cgroup or Job Object still bounds real memory |
| 4 | **Detection lost the original filename**: the runner and server store files without extensions, so CSV became TXT, and MOV/M4A became MP4 | `sniff(path, name)` takes the original name as a tie-break hint only. Content still wins, and a regression test covers it |
| 5 | LibreOffice CSV export quoted every text cell | Explicit filter options (token 7 = false), verified in the container |
| 6 | ZIP → 7z failed (missing parent folder) | Fixed |
| 7 | Encrypted 7z without a password was reported as "corrupt", because only the last output line was inspected | The whole engine output is inspected |
| 8 | Pillow 11.0 (first pin) has no AVIF | Pinned Pillow 13.0 (AVIF in the image). The probe never emits warnings |
| 9 | Building the image failed behind **Avast HTTPS scanning** (it re-signs TLS; containers don't trust it) and on long Windows paths | A host-built wheelhouse passed as a separate build context (ADR-014); short temporary build folders |
| 10 | Docker-internal `npm ci` crashed ("Exit handler never called") | The UI is built on the host or in CI (where it is type-checked and tested) and copied in |
| 11 | **Test-design flaw:** the PostgreSQL tests ran `DELETE FROM jobs` on, and raced against, the live stack's database | Every test gets a throwaway schema, which is dropped afterwards. The live table count was unchanged (60 before and after) |

## Not verified in M3 (honest gaps)
- **RAR extraction** was believed to be offered but was **not tested with a real RAR file**.
  > **M5 correction (2026-11-26):** this claim was wrong. Debian's DFSG `7zip` package lists the RAR *format* but has **no RAR decompression codecs**, so real (compressed) RAR files failed. Since commit `7efe058` the 7-Zip probe requires a RAR codec, so the default image no longer offers RAR. With the non-free `7zip-rar` plugin, the RAR suite passes 26/26 with real libarchive fixtures. See `docs/release/M5-RELEASE-READINESS-REPORT.md`.
- **Recovery latency:** about 3.5 minutes after a hard worker crash with the defaults (120 s staleness plus a 60 s janitor interval). Tuning is documented. A graceful stop re-queues immediately; that is covered by a unit test, not measured against the live stack.
- **CI:** the Docker job is written but has not run (the repository has not been pushed).
- **Linux arm64 image:** not built.
- **Load testing** beyond the 30-job burst is planned for M6.

# OpenConvert

**Your files. Your tools. Your control.**

OpenConvert is a planned open-source file conversion platform for images, audio, video, PDFs, documents, archives and e-books. You can run it as a desktop app that works offline, host it yourself, or use it as a web app. There are no paid tiers, no quotas and no trackers. The only limits are your hardware and the settings you choose.

> **Status: Phase 1 (research and architecture).** There is no product code yet. This repository holds the research, the architecture proposal and an engine verification spike. See [PROJECT_STATUS.md](PROJECT_STATUS.md).

## What's here

| Path | Contents |
|---|---|
| `docs/research/` | FreeConvert's public features, workflow, frontend, open-source engines, licensing, gap analysis |
| `docs/architecture/` | System, deployment, conversion engine, tool registry, storage, security, ADRs |
| `docs/planning/` | Requirements, roadmap, testing strategy, risks |
| `docs/testing/` | Engine verification report and raw results |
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

A licence has not been chosen yet. The recommendation is AGPL-3.0-or-later and is waiting for the founder's approval; see [LICENSE-RECOMMENDATION.md](LICENSE-RECOMMENDATION.md).

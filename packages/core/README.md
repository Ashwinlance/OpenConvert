# openconvert-core

This package is the conversion core shared by every OpenConvert deployment mode. It contains:

- `formats`: canonical format IDs and magic-byte detection. Extensions are treated only as hints.
- `options`: validation for a typed subset of JSON Schema. Every engine option passes through it.
- `engines/`: adapters for Pillow (images), FFmpeg (audio/video), pypdf (PDF) and the stdlib archive modules.
- `registry`: the list of capabilities, built from the engines that actually probe as available on this host.
- `sandbox`: runs subprocesses with argv lists only, with timeouts, memory limits (Windows Job Objects and POSIX rlimits) and process-tree kill.
- `runner`: handles the job and task lifecycle: ingest, validate, match, execute, verify, deliver and clean up.
- `cli`: the `openconvert` command.

```powershell
openconvert engines
openconvert info photo.png
openconvert convert photo.png --to webp --opt quality=80
openconvert run pdf.merge a.pdf b.pdf -o out/
```

Licence: AGPL-3.0-or-later.

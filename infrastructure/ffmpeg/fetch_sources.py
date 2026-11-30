"""Download the pinned FFmpeg build sources and verify them: `python infrastructure/ffmpeg/fetch_sources.py [--dest DIR]`.

Every file (sources and upstream signatures) must match the SHA-256 in sources.lock.json, otherwise
the script fails. Files already present with the right hash are not downloaded again, so the
build also works offline once the directory is filled (or from the published source archive).
Downloads run on the host: its TLS trust store is used, never a weakened one (ADR-014).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def files(lock: dict) -> list[tuple[str, str, str]]:
    out = []
    for s in lock["sources"]:
        out.append((s["file"], s["url"], s["sha256"]))
        if "signature" in s:
            sig = s["signature"]
            out.append((sig["file"], sig["url"], sig["sha256"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", type=Path, default=ROOT / "build" / "ffmpeg-sources")
    ap.add_argument("--offline", action="store_true", help="only verify, never download")
    a = ap.parse_args()
    lock = json.loads((HERE / "sources.lock.json").read_text(encoding="utf-8"))
    a.dest.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, url, want in files(lock):
        path = a.dest / name
        if not (path.exists() and sha256(path) == want) and not a.offline:
            print(f"download {url}", flush=True)
            tmp = path.with_suffix(path.suffix + ".part")
            with urllib.request.urlopen(url, timeout=300) as r, tmp.open("wb") as f:  # noqa: S310 (pinned https URLs)
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(path)
        got = sha256(path) if path.exists() else "missing"
        ok = got == want
        bad += 0 if ok else 1
        print(f"{'OK ' if ok else 'BAD'} {name} {got}")
    print(f"{len(files(lock)) - bad}/{len(files(lock))} files verified in {a.dest}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

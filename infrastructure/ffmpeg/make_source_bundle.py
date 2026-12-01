"""Create the Corresponding Source archive for the bundled FFmpeg binary, then verify it.

    python infrastructure/ffmpeg/make_source_bundle.py --sources build/ffmpeg-sources \
        --build build/ffmpeg-win64 --out dist/source

Output: openconvert-ffmpeg-<version>-win64-source.tar (+ .sha256). Contents:
  README.txt          how the binary relates to this source, and how to rebuild it
  BUILDINFO.txt       written by the build: configure line, toolchain versions, binary SHA-256
  sources/            every upstream source archive and signature, unmodified (sources.lock.json)
  build/              Dockerfile, build.sh, toolchain file, lock file and helper scripts used
  licenses/           licence texts collected from the sources by the build
The tar is deterministic (sorted names, fixed timestamps and owners), so the same inputs give the
same archive and checksum. The script re-reads the archive and fails if anything is missing or
does not match sources.lock.json.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD_FILES = ["Dockerfile", "build.sh", "mingw-w64.cmake", "sources.lock.json", "fetch_sources.py",
               "apt_https_relay.py", "make_source_bundle.py", "pe_normalize.py", "README.md"]
EPOCH = 1764115200  # 2025-11-26T00:00:00Z: fixed mtime for every member (reproducible archive)

README = """OpenConvert: Corresponding Source for the bundled FFmpeg binary
=================================================================

This archive is the complete Corresponding Source of the file

    ffmpeg.exe   SHA-256 {sha}
    version      {version}

shipped inside the OpenConvert desktop app (sidecar/_internal/engines/ffmpeg.exe in the install
folder). That binary is licensed under the GNU General Public License version 2 or later
(FFmpeg configured with --enable-gpl and linked with x264 and x265); the statically linked
libraries keep their own licences (see licenses/).

What is here
  sources/   the unmodified upstream source archives (with upstream signatures where published).
             No patches are applied. Exact versions and checksums: build/sources.lock.json.
  build/     the exact scripts used: a Dockerfile pinning the Debian toolchain (base image digest
             and archive snapshot), build.sh (every configure flag), the CMake toolchain file.
  BUILDINFO.txt  the record written by the build that produced the binary above.
  licenses/  licence texts of every component, copied from these sources and from the toolchain.

How to rebuild (Linux or Windows with Docker 24+ / BuildKit)
  1. Unpack this archive and change into it.
  2. docker build --build-context sources=sources -f build/Dockerfile --output type=local,dest=out build
  3. Compare: sha256sum out/ffmpeg.exe  (expected {sha})

The compiler and runtime libraries come from the Debian archive snapshot named in build/Dockerfile;
their sources are available from https://snapshot.debian.org/ for the exact package versions listed
in BUILDINFO.txt.
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def add(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size, info.mtime, info.mode = len(data), EPOCH, 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    tar.addfile(info, io.BytesIO(data))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", type=Path, required=True)
    ap.add_argument("--build", type=Path, required=True, help="output folder of the Docker build (ffmpeg.exe, BUILDINFO.txt)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    lock = json.loads((HERE / "sources.lock.json").read_text(encoding="utf-8"))
    info = (a.build / "BUILDINFO.txt").read_text(encoding="utf-8")
    exe_sha = sha256((a.build / "ffmpeg.exe").read_bytes())
    recorded = re.search(r"ffmpeg\.exe sha256: (\w+)", info).group(1)
    if exe_sha != recorded:
        raise SystemExit(f"ffmpeg.exe ({exe_sha}) does not match BUILDINFO.txt ({recorded})")
    version = next(s["version"] for s in lock["sources"] if s["name"] == "ffmpeg")
    root = f"openconvert-ffmpeg-{version}-win64-source"
    members: dict[str, bytes] = {
        "README.txt": README.format(sha=exe_sha, version=f"{version}-openconvert").encode(),
        "BUILDINFO.txt": info.encode(),
    }
    expected: dict[str, str] = {}
    for s in lock["sources"]:
        for f, want in [(s["file"], s["sha256"])] + ([(s["signature"]["file"], s["signature"]["sha256"])] if "signature" in s else []):
            data = (a.sources / f).read_bytes()
            if sha256(data) != want:
                raise SystemExit(f"{f}: checksum does not match sources.lock.json")
            members[f"sources/{f}"] = data
            expected[f"sources/{f}"] = want
    for f in BUILD_FILES:
        # text files: LF only, so the archive does not depend on how git checked them out
        members[f"build/{f}"] = (HERE / f).read_bytes().replace(b"\r\n", b"\n")
    for p in sorted((a.build / "licenses").rglob("*")):
        if p.is_file():
            members["licenses/" + p.relative_to(a.build / "licenses").as_posix()] = p.read_bytes()

    a.out.mkdir(parents=True, exist_ok=True)
    out = a.out / f"{root}.tar"
    with tarfile.open(out, "w", format=tarfile.PAX_FORMAT) as tar:
        for name in sorted(members):
            add(tar, f"{root}/{name}", members[name])
    digest = sha256(out.read_bytes())
    (a.out / f"{root}.tar.sha256").write_bytes(f"{digest} *{out.name}\n".encode())  # LF on every OS

    # verify what was written
    with tarfile.open(out) as tar:
        names = {m.name.removeprefix(root + "/"): m for m in tar.getmembers()}
        for name, want in expected.items():
            got = sha256(tar.extractfile(names[name]).read())
            if got != want:
                raise SystemExit(f"archive member {name} is corrupt")
        missing = [f for f in BUILD_FILES if f"build/{f}" not in names] + \
                  [n for n in ("README.txt", "BUILDINFO.txt") if n not in names]
        if missing or not any(n.startswith("licenses/ffmpeg/") for n in names):
            raise SystemExit(f"archive incomplete: missing {missing or 'licenses/ffmpeg'}")
    print(f"{out} ({out.stat().st_size} bytes, {len(names)} files) sha256 {digest}")
    print(f"verified: {len(expected)} upstream files match sources.lock.json; build scripts, BUILDINFO, licences present")
    return 0


if __name__ == "__main__":
    sys.exit(main())

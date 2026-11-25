"""Archive operations (stdlib zipfile/tarfile). Runs ONLY inside the sandboxed worker.

Every archive is treated as hostile: members are validated *before* any byte is
written (names, types, counts, declared sizes, compression ratio) and byte counts
are enforced again while streaming, because headers can lie.
"""
from __future__ import annotations

import stat
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO, Iterator

from .. import errors as E
from ..errors import ConversionError

CHUNK = 1 << 20
RATIO_CHECK_ABOVE = 64 * 1024 * 1024


@dataclass
class Member:
    name: str          # normalised, relative, POSIX
    is_dir: bool
    size: int          # declared uncompressed size
    csize: int         # declared compressed size (zip) or size (tar)


def safe_member_name(raw: str) -> str:
    name = raw.replace("\\", "/")
    p = PurePosixPath(name)
    if not name or name.startswith("/") or (len(name) > 1 and name[1] == ":") or ".." in p.parts:
        raise ConversionError(E.UNSAFE_ARCHIVE, f"unsafe member path {raw!r}")
    clean = "/".join(part for part in p.parts if part not in ("", "."))
    if not clean:
        raise ConversionError(E.UNSAFE_ARCHIVE, f"empty member path {raw!r}")
    return clean


def _check(members: list[Member], policy, compressed_size: int | None) -> None:
    if len(members) > policy.archive_max_members:
        raise ConversionError(E.UNSAFE_ARCHIVE, f"{len(members)} members > limit {policy.archive_max_members}")
    total = sum(m.size for m in members)
    if total > policy.archive_max_total_bytes:
        raise ConversionError(E.UNSAFE_ARCHIVE, f"expands to {total} bytes > limit {policy.archive_max_total_bytes}")
    # Ratio only matters once the expansion is big enough to hurt; small, highly
    # repetitive files (logs, CSV) legitimately compress >100x.
    if compressed_size and total > RATIO_CHECK_ABOVE:
        ratio = total / max(1, compressed_size)
        if ratio > policy.archive_max_ratio:
            raise ConversionError(E.UNSAFE_ARCHIVE, f"compression ratio {ratio:.0f}x > limit {policy.archive_max_ratio:.0f}x")


class _Reader:
    """Uniform, validated iteration over zip / tar / tgz members."""

    def __init__(self, path: str, fmt: str, policy):
        self.policy, self.fmt = policy, fmt
        self.members: list[Member] = []
        if fmt == "zip":
            try:
                self.zf = zipfile.ZipFile(path)
            except zipfile.BadZipFile as e:
                raise ConversionError(E.INPUT_CORRUPT, f"bad zip: {e}") from None
            csize = 0
            for info in self.zf.infolist():
                if info.flag_bits & 0x1:
                    raise ConversionError(E.PASSWORD_REQUIRED, "this ZIP is password-protected; use \"Extract (password)\"")
                mode = info.external_attr >> 16
                if mode and stat.S_ISLNK(mode):
                    raise ConversionError(E.UNSAFE_ARCHIVE, f"symlink member {info.filename!r}")
                self.members.append(Member(safe_member_name(info.filename), info.is_dir(), info.file_size,
                                           info.compress_size))
                csize += info.compress_size
            _check(self.members, policy, csize)
        else:
            try:
                self.tf = tarfile.open(path, "r:gz" if fmt == "tgz" else "r:")
                infos = self.tf.getmembers()
            except (tarfile.TarError, EOFError, OSError) as e:
                raise ConversionError(E.INPUT_CORRUPT, f"bad tar: {e}") from None
            for ti in infos:
                if not (ti.isreg() or ti.isdir()):
                    raise ConversionError(E.UNSAFE_ARCHIVE, f"link/device member {ti.name!r} not allowed")
                self.members.append(Member(safe_member_name(ti.name), ti.isdir(), ti.size, ti.size))
            self.infos = infos
            # gzip ratio is unknown until read; limits are enforced while streaming
            _check(self.members, policy, Path(path).stat().st_size if fmt == "tgz" else None)

    def iter_files(self) -> Iterator[tuple[Member, IO[bytes]]]:
        if self.fmt == "zip":
            for m, info in zip(self.members, self.zf.infolist(), strict=False):
                if not m.is_dir:
                    with self.zf.open(info) as fh:
                        yield m, fh
        else:
            for m, ti in zip(self.members, self.infos, strict=False):
                if not m.is_dir:
                    fh = self.tf.extractfile(ti)
                    if fh is None:
                        raise ConversionError(E.UNSAFE_ARCHIVE, f"unreadable member {ti.name!r}")
                    with fh:
                        yield m, fh

    def close(self):
        (self.zf if self.fmt == "zip" else self.tf).close()


def _copy_limited(src: IO[bytes], dst: IO[bytes], declared: int, budget: list[int]) -> int:
    n = 0
    while chunk := src.read(CHUNK):
        n += len(chunk)
        budget[0] -= len(chunk)
        if n > declared or budget[0] < 0:
            raise ConversionError(E.UNSAFE_ARCHIVE, "member expands beyond its declared size / total limit")
        dst.write(chunk)
    return n


class _Writer:
    def __init__(self, path: Path, fmt: str):
        self.fmt = fmt
        if fmt == "zip":
            self.zf = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6)
        else:
            self.tf = tarfile.open(path, "w:gz" if fmt == "tgz" else "w", format=tarfile.PAX_FORMAT)

    def add_stream(self, name: str, src: IO[bytes], size: int, budget: list[int]) -> None:
        if self.fmt == "zip":
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            with self.zf.open(zi, "w", force_zip64=True) as out:
                _copy_limited(src, out, size, budget)
        else:
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode = size, 0o644
            # tarfile needs exact size up front; enforce limit via a counting wrapper
            self.tf.addfile(ti, _Counting(src, size, budget))

    def add_dir(self, name: str) -> None:
        if self.fmt == "zip":
            self.zf.writestr(zipfile.ZipInfo(name.rstrip("/") + "/"), b"")
        else:
            ti = tarfile.TarInfo(name.rstrip("/"))
            ti.type, ti.mode = tarfile.DIRTYPE, 0o755
            self.tf.addfile(ti)

    def close(self):
        (self.zf if self.fmt == "zip" else self.tf).close()


class _Counting:
    def __init__(self, src, declared, budget):
        self.src, self.left, self.budget = src, declared, budget

    def read(self, n=-1):
        data = self.src.read(n if n >= 0 else CHUNK)
        self.left -= len(data)
        self.budget[0] -= len(data)
        if self.left < 0 or self.budget[0] < 0:
            raise ConversionError(E.UNSAFE_ARCHIVE, "member expands beyond its declared size / total limit")
        return data


def run(req: dict, policy, progress) -> dict:
    op, target = req["operation"], req["target"]
    out_dir, stem = Path(req["out_dir"]), req["out_stem"]
    ext = {"tgz": "tar.gz"}.get(target, target)
    budget = [policy.archive_max_total_bytes]

    if op == "archive":  # pack arbitrary files
        dst = out_dir / f"{stem}.{ext}"
        w = _Writer(dst, target)
        used: set[str] = set()
        for i, (p, name) in enumerate(zip(req["inputs"], req["input_names"], strict=False)):
            base, n = name, 1
            while name in used:
                stem_, dot, suffix = base.rpartition(".")
                name = f"{stem_}-{n}.{suffix}" if dot else f"{base}-{n}"
                n += 1
            used.add(name)
            size = Path(p).stat().st_size
            with open(p, "rb") as fh:
                w.add_stream(name, fh, size, budget)
            progress((i + 1) / len(req["inputs"]))
        w.close()
        return {"outputs": [{"path": str(dst), "fmt": target, "expect": {"members": sorted(used)}}]}

    r = _Reader(req["inputs"][0], req["input_formats"][0], policy)
    try:
        files = [m for m in r.members if not m.is_dir]
        if op == "convert":
            dst = out_dir / f"{stem}.{ext}"
            w = _Writer(dst, target)
            for m in r.members:
                if m.is_dir:
                    w.add_dir(m.name)
            for i, (m, fh) in enumerate(r.iter_files()):
                w.add_stream(m.name, fh, m.size, budget)
                progress((i + 1) / max(1, len(files)))
            w.close()
            return {"outputs": [{"path": str(dst), "fmt": target,
                                 "expect": {"members": sorted(m.name for m in files)}}]}
        if op == "extract":
            root = (out_dir / stem).resolve()
            root.mkdir()
            for m in r.members:
                dest = (root / m.name).resolve()
                if not dest.is_relative_to(root):  # second line of defence after safe_member_name
                    raise ConversionError(E.UNSAFE_ARCHIVE, f"member escapes destination: {m.name!r}")
                if m.is_dir:
                    dest.mkdir(parents=True, exist_ok=True)
            for i, (m, fh) in enumerate(r.iter_files()):
                dest = (root / m.name).resolve()
                dest.parent.mkdir(parents=True, exist_ok=True)
                with open(dest, "xb") as out:
                    _copy_limited(fh, out, m.size, budget)
                progress((i + 1) / max(1, len(files)))
            return {"outputs": [{"path": str(root), "fmt": "directory",
                                 "expect": {"members": sorted(m.name for m in files)}}]}
    finally:
        r.close()
    raise ConversionError(E.UNSUPPORTED_PAIR, f"unknown archive operation {op}")


def pack_dir(req: dict, policy, progress) -> dict:
    """Pack an already-validated directory tree (e.g. after 7-Zip extraction) as zip/tar/tgz."""
    root, target = Path(req["root"]), req["target"]
    ext = {"tgz": "tar.gz"}.get(target, target)
    dst = Path(req["out_dir"]) / f"{req['out_stem']}.{ext}"
    files = sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
    budget = [policy.archive_max_total_bytes]
    w = _Writer(dst, target)
    for i, p in enumerate(files):
        with open(p, "rb") as fh:
            w.add_stream(p.relative_to(root).as_posix(), fh, p.stat().st_size, budget)
        progress((i + 1) / max(1, len(files)))
    w.close()
    return {"outputs": [{"path": str(dst), "fmt": target,
                         "expect": {"members": [p.relative_to(root).as_posix() for p in files]}}]}


def verify(req: dict, policy, progress) -> dict:
    path, fmt, expect = Path(req["path"]), req["fmt"], req["expect"]
    try:
        if fmt == "directory":
            names = sorted(p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file())
        elif fmt == "zip":
            with zipfile.ZipFile(path) as zf:
                bad = zf.testzip()
                if bad:
                    raise ConversionError(E.OUTPUT_INVALID, f"CRC error in {bad}")
                names = sorted(i.filename for i in zf.infolist() if not i.is_dir())
        else:
            with tarfile.open(path, "r:gz" if fmt == "tgz" else "r:") as tf:
                names = sorted(m.name for m in tf.getmembers() if m.isreg())
    except ConversionError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ConversionError(E.OUTPUT_INVALID, f"output archive unreadable: {e}") from None
    if "members" in expect and names != expect["members"]:
        raise ConversionError(E.OUTPUT_INVALID, f"members differ: {names[:5]} vs {expect['members'][:5]}")
    return {"observed": {"members": len(names)}}

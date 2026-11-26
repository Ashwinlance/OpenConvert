"""7-Zip adapter: 7z (and RAR when the build has the codec), password-protected archives,
and creating .7z files.

Safety model (same rules as the stdlib archive engine):
1. List the archive first (`7z l -slt`) and validate every entry *before* extracting:
   safe relative names, no links, member count, declared total size, compression ratio.
2. Extract into a private directory inside the sandbox (file-size rlimit applies).
3. Re-validate the extracted tree: no symlinks, nothing outside the root, real total size.
RAR *creation* is never offered (proprietary format).
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..options import schema
from .archive_ops import Member, _check, safe_member_name
from .base import Capability, EngineInfo, Output, RunContext, TaskSpec, run_python_worker
from .cli import CliAdapter, find_exe, last_line

PASSWORD = {"type": "string", "pattern": r"[\s\S]{1,128}", "description": "Archive password"}


def rar_decoder_available(info_text: str) -> bool:
    """True only if 7-Zip can *decompress* RAR, not merely recognise the container.

    `7z i` lists formats and codecs separately. Debian's `7zip` package (DFSG) knows the RAR
    format but ships no RAR codecs, so it can list RAR archives and extract only *stored*
    entries ("Unsupported Method" otherwise). Found in M5 with libarchive's fixtures.
    """
    codecs = info_text.split("\nCodecs:", 1)
    if len(codecs) < 2:
        return False
    section = codecs[1].split("\nHashers:", 1)[0]
    return bool(re.search(r"\bRar(?:[1-3]|5)\b", section))


class SevenZipAdapter(CliAdapter):
    id = "7zip"
    licence = "LGPL-2.1 (+ unRAR restriction for RAR)"

    def probe(self) -> EngineInfo:
        exe = find_exe("OPENCONVERT_7Z", ("7z", "7zz", "7za"), (r"%ProgramFiles%\7-Zip\7z.exe",))
        if not exe:
            return EngineInfo(self.id, False, reason="7-Zip not installed", licence=self.licence)
        try:
            info = subprocess.run([exe, "i"], capture_output=True, text=True, timeout=30)  # noqa: S603
        except (OSError, subprocess.SubprocessError) as e:
            return EngineInfo(self.id, False, reason=str(e), licence=self.licence)
        m = re.search(r"7-Zip (?:\(\w\) )?(\d+\.\d+)", info.stdout)
        self.exe = exe
        return EngineInfo(self.id, bool(m), m.group(1) if m else "", licence=self.licence,
                          features={"rar": rar_decoder_available(info.stdout)})

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        src = ("7z", "rar") if info.features.get("rar") else ("7z",)
        pw = schema(password=PASSWORD)
        level = schema(level={"type": "integer", "enum": [1, 5, 9], "default": 5,
                              "description": "Compression level (1 fastest, 9 smallest)"})
        return [
            Capability(self.id, "extract", src, ("directory",), pw, "Extract 7z" + ("/RAR" if len(src) > 1 else "")),
            Capability(self.id, "convert", src, ("zip", "tar", "tgz", "7z"), pw, "Convert 7z" + ("/RAR" if len(src) > 1 else "")),
            Capability(self.id, "convert", ("zip", "tar", "tgz"), ("7z",), level, "Create a 7z archive"),
            Capability(self.id, "extract-encrypted", ("zip", "7z"), ("directory",),
                       schema(password=PASSWORD) | {"required": ["password"]}, "Extract a password-protected archive"),
        ]

    # ------------------------------------------------------------------ helpers
    def _list(self, src: Path, password: str | None, ctx: RunContext) -> list[Member]:
        from .cli import run_engine
        argv = [self.exe, "l", "-slt", "-ba", "-sccUTF-8", f"-p{password or ''}", str(src)]
        res = run_engine(argv, ctx, raw=True)
        if res.returncode != 0:
            text = res.stdout + "\n" + res.stderr  # the reason may be on any line, not only the last
            if "wrong password" in text.lower() or "encrypted" in text.lower():
                raise ConversionError(E.WRONG_PASSWORD if password else E.PASSWORD_REQUIRED,
                                      "the archive password is " + ("incorrect" if password else "required"))
            raise ConversionError(E.INPUT_CORRUPT, last_line(res, ctx))
        members, encrypted = [], False
        for block in re.split(r"\r?\n\r?\n", res.stdout.strip()):
            f = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
            if "Path" not in f:
                continue
            attrs = f.get("Attributes", "")
            unix_mode = attrs.split()[-1] if attrs.split() else ""
            if f.get("Symbolic Link") or f.get("Hard Link") or unix_mode[:1] == "l":
                raise ConversionError(E.UNSAFE_ARCHIVE, f"link member {f['Path']!r} not allowed")
            encrypted |= f.get("Encrypted") == "+"
            is_dir = f.get("Folder") == "+" or attrs.startswith("D")
            members.append(Member(safe_member_name(f["Path"]), is_dir, int(f.get("Size") or 0),
                                  int(f.get("Packed Size") or 0)))
        if encrypted and not password:
            raise ConversionError(E.PASSWORD_REQUIRED, "the archive is password-protected")
        _check(members, ctx.policy, src.stat().st_size)
        return members

    def _extract(self, src: Path, password: str | None, ctx: RunContext, dest: Path) -> list[str]:
        from .cli import run_engine
        members = self._list(src, password, ctx)
        dest.mkdir(parents=True)
        argv = [self.exe, "x", "-y", "-bd", "-sccUTF-8", f"-p{password or ''}", f"-o{dest}", str(src)]
        res = run_engine(argv, ctx, raw=True)
        if res.returncode != 0:
            text = (res.stdout + "\n" + res.stderr).lower()
            if "wrong password" in text or "data error in encrypted" in text:
                raise ConversionError(E.WRONG_PASSWORD if password else E.PASSWORD_REQUIRED,
                                      "the archive password is " + ("incorrect" if password else "required"))
            raise ConversionError(E.INPUT_CORRUPT, last_line(res, ctx))
        root = dest.resolve()
        total, files = 0, []
        for p in dest.rglob("*"):
            if p.is_symlink():
                raise ConversionError(E.UNSAFE_ARCHIVE, f"extracted link {p.name!r} rejected")
            if not p.resolve().is_relative_to(root):
                raise ConversionError(E.UNSAFE_ARCHIVE, "entry escaped the destination")
            if p.is_file():
                total += p.stat().st_size
                files.append(p.relative_to(dest).as_posix())
        if total > ctx.policy.archive_max_total_bytes:
            raise ConversionError(E.UNSAFE_ARCHIVE, "archive expands beyond the size limit")
        expected = sorted(m.name for m in members if not m.is_dir)
        if sorted(files) != expected:
            raise ConversionError(E.UNSAFE_ARCHIVE, "extracted files differ from the archive listing")
        return sorted(files)

    # ------------------------------------------------------------------ execute
    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        from .cli import run_engine
        src, src_fmt = Path(task.inputs[0]), task.input_formats[0]
        o, out_dir, stem = task.options, Path(task.out_dir), task.out_stem
        work = ctx.workdir / "x" / "content"

        if src_fmt in ("zip", "tar", "tgz") and task.operation == "convert":
            # Unpack with the validated stdlib engine, then pack as 7z.
            work.parent.mkdir(parents=True, exist_ok=True)
            res = run_python_worker({"kind": "archive", "action": "run", **{**task.__dict__, "operation": "extract",
                                     "target": "directory", "out_dir": str(work.parent), "out_stem": "content"}}, ctx)
            files = res["outputs"][0]["expect"]["members"]
        else:
            files = self._extract(src, o.get("password"), ctx, work)
        ctx.progress(0.5)

        if task.target == "directory":
            final = out_dir / stem
            os.replace(work, final)
            return [Output(final, "directory", {"members": files})]
        if task.target == "7z":
            dst = out_dir / f"{stem}.7z"
            run_engine([self.exe, "a", "-t7z", "-bd", f"-mx={int(o.get('level', 5))}", str(dst), "."],
                       RunContext(ctx.policy, work, ctx.progress, ctx.cancel))
            ctx.progress(1.0)
            return [Output(dst, "7z", {})]
        # zip / tar / tgz: pack the validated tree with the stdlib engine in the worker
        res = run_python_worker({"kind": "archive", "action": "pack_dir", "root": str(work), "target": task.target,
                                 "out_dir": str(out_dir), "out_stem": stem}, ctx)
        out = res["outputs"][0]
        ctx.progress(1.0)
        return [Output(Path(out["path"]), out["fmt"], out["expect"])]

    def verify(self, out: Output, ctx: RunContext) -> dict:
        if out.fmt == "7z":
            members = self._list(out.path, None, ctx)
            return {"members": sum(1 for m in members if not m.is_dir), "format": "7z"}
        return super().verify(out, ctx)


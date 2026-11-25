"""`openconvert` command line."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, formats
from .registry import Registry
from .runner import Request, Runner, State


def _opts(pairs: list[str]) -> dict:
    out = {}
    for p in pairs or []:
        if "=" not in p:
            raise SystemExit(f"--opt expects key=value, got {p!r}")
        k, v = p.split("=", 1)
        out[k.strip()] = v
    return out


def _bar(job) -> None:
    if sys.stderr.isatty():
        sys.stderr.write(f"\r{job.state.value:<10} {job.progress * 100:5.1f}%")
        sys.stderr.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="openconvert", description="OpenConvert — your files, your tools, your control.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("engines", help="show engines and their availability")
    t = sub.add_parser("tools", help="list operations and formats")
    t.add_argument("--json", action="store_true")
    i = sub.add_parser("info", help="detect a file's real format and what it can become")
    i.add_argument("file", type=Path)

    for name, help_ in (("convert", "convert files (one job per file)"), ("run", "run any operation")):
        p = sub.add_parser(name, help=help_)
        if name == "run":
            p.add_argument("operation")
        p.add_argument("inputs", nargs="+", type=Path)
        p.add_argument("--to", dest="target", required=name == "convert")
        p.add_argument("-o", "--out", type=Path, default=Path("."))
        p.add_argument("--opt", action="append", default=[], metavar="KEY=VALUE")
        p.add_argument("--json", action="store_true", help="print job summaries as JSON")

    a = ap.parse_args(argv)
    reg = Registry.build()

    if a.cmd == "engines":
        for e in reg.engines.values():
            mark = "ok " if e.available else "N/A"
            print(f"[{mark}] {e.id:15} {e.version:28} {e.licence:30} {e.reason}")
        return 0
    if a.cmd == "tools":
        if a.json:
            print(json.dumps([{**c.__dict__} for c in reg.capabilities], indent=2, default=list))
            return 0
        for c in reg.capabilities:
            print(f"{c.operation:14} {c.engine:15} {','.join(c.inputs):40} -> {','.join(c.outputs)}  {c.description}")
        return 0
    if a.cmd == "info":
        fmt = formats.sniff(a.file)
        print(json.dumps({"file": a.file.name, "size": a.file.stat().st_size, "detected": fmt,
                          "extension_says": formats.from_extension(a.file.name),
                          "can_do": reg.targets(fmt) if fmt else {}}, indent=2))
        return 0 if fmt else 2

    runner = Runner(reg)
    opts = _opts(a.opt)
    op = "convert" if a.cmd == "convert" else a.operation
    cap_multi = any(c.multi_input for c in reg.capabilities if c.operation == op)
    if cap_multi and len(a.inputs) > 1:
        requests = [Request(op, a.inputs, a.target, opts)]
    else:
        requests = [Request(op, [f], a.target, opts) for f in a.inputs]
    jobs = runner.run_batch(requests, a.out, _bar) if len(requests) > 1 else [runner.run(requests[0], a.out, _bar)]
    if sys.stderr.isatty():
        sys.stderr.write("\n")
    failed = 0
    for j in jobs:
        if a.json:
            print(json.dumps(j.summary(), default=str))
        elif j.state == State.COMPLETED:
            for o in j.outputs:
                print(f"OK   {j.inputs[0].name} -> {o.path} ({o.size} bytes, {j.engine} {j.engine_version})")
        else:
            failed += 1
            print(f"FAIL {j.inputs[0].name if j.inputs else j.request.inputs[0].name}: "
                  f"{j.state.value} [{j.error_code}] {j.error}")
    failed = sum(j.state != State.COMPLETED for j in jobs)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

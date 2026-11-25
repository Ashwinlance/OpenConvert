"""Sandboxed worker entry point: `python -P -s -m openconvert.worker` with a JSON request on stdin.

Runs one in-process engine operation (Pillow / pypdf / archive) or one verification,
inside the resource limits applied by openconvert.sandbox. Prints progress lines
(`@@PROGRESS 0.42`) and exactly one result line (`@@RESULT {...}`).
"""
from __future__ import annotations

import json
import sys
import traceback


def _emit(obj: dict) -> None:
    sys.stdout.write("@@RESULT " + json.dumps(obj) + "\n")
    sys.stdout.flush()


def progress(fraction: float) -> None:
    sys.stdout.write(f"@@PROGRESS {max(0.0, min(1.0, fraction)):.4f}\n")
    sys.stdout.flush()


def main() -> int:
    from .errors import RESOURCE_LIMIT, ConversionError
    from .policy import Policy

    req = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    policy = Policy(**req.pop("policy"))
    kind = req.pop("kind")
    try:
        if kind == "pillow":
            from .engines import pillow_ops as ops
        elif kind == "pdf":
            from .engines import pdf_ops as ops
        elif kind == "archive":
            from .engines import archive_ops as ops
        elif kind == "verify":
            from .engines import verify_ops as ops
        elif kind == "pdfium":
            from .engines import pdfium_ops as ops
        else:
            raise ValueError(f"unknown worker kind {kind!r}")
        action = req.pop("action")
        result = getattr(ops, action)(req, policy, progress)
        _emit(result)
    except ConversionError as e:
        _emit({"error": e.code, "message": e.message})
    except MemoryError:
        _emit({"error": RESOURCE_LIMIT, "message": "memory limit exceeded"})
    except Exception as e:  # noqa: BLE001 - every failure must surface as a structured error
        from .errors import ENGINE_FAILED, INPUT_CORRUPT
        code = INPUT_CORRUPT if type(e).__name__ in ("UnidentifiedImageError", "PdfReadError", "PdfStreamError",
                                                      "BadZipFile", "ReadError", "EOFError") else ENGINE_FAILED
        msg = f"{type(e).__name__}: {e}"[:500]
        sys.stderr.write(traceback.format_exc()[-2000:])
        _emit({"error": code, "message": msg})
    return 0


if __name__ == "__main__":
    sys.exit(main())

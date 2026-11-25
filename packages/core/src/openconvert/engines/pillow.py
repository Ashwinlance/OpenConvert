"""Pillow adapter: raster image conversion, compression, resizing, images→PDF."""
from __future__ import annotations

from pathlib import Path

from ..options import schema
from .base import Adapter, Capability, EngineInfo, Output, RunContext, TaskSpec, run_python_worker

BASE_RASTER = ("jpg", "png", "webp", "gif", "bmp", "tiff", "ico")

_COMMON = dict(
    width={"type": "integer", "minimum": 0, "maximum": 30000, "default": 0,
           "description": "Target width in px (0 = keep / derive from height)"},
    height={"type": "integer", "minimum": 0, "maximum": 30000, "default": 0,
            "description": "Target height in px (0 = keep / derive from width)"},
    fit={"type": "string", "enum": ["contain", "exact"], "default": "contain",
         "description": "contain keeps aspect ratio inside width×height; exact stretches"},
    background={"type": "string", "pattern": "#?[0-9a-fA-F]{6}", "default": "#ffffff",
                "description": "Fill colour for transparent areas when the output has no alpha"},
    auto_orient={"type": "boolean", "default": True, "description": "Apply EXIF orientation"},
    strip_metadata={"type": "boolean", "default": True,
                    "description": "Remove EXIF (camera, GPS, dates). Colour profile is kept."},
)


class PillowAdapter(Adapter):
    id = "pillow"
    licence = "MIT-CMU (HPND)"

    def probe(self) -> EngineInfo:
        try:
            import PIL
            from PIL import features
        except ImportError as e:
            return EngineInfo(self.id, False, reason=str(e), licence=self.licence)
        import warnings
        with warnings.catch_warnings():  # get_supported() also probes unrelated modules (e.g. tkinter) and warns
            warnings.simplefilter("ignore")
            known = set(features.get_supported())  # older Pillow builds do not know "avif" at all
            feats = {k: k in known and bool(features.check(k)) for k in ("webp", "avif", "jpg", "zlib", "libtiff")}
        return EngineInfo(self.id, True, PIL.__version__, licence=self.licence, features=feats)

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        fmts = tuple(f for f in BASE_RASTER if f != "webp" or info.features.get("webp"))
        if info.features.get("avif"):
            fmts += ("avif",)
        quality = {"type": "integer", "minimum": 1, "maximum": 100, "default": 90,
                   "description": "Quality for JPEG/WebP/AVIF (higher = larger, better)"}
        conv = schema(quality=quality, progressive={"type": "boolean", "default": False},
                      lossless={"type": "boolean", "default": False, "description": "WebP lossless"},
                      keep_animation={"type": "boolean", "default": True}, **_COMMON)
        comp = schema(quality={**quality, "default": 75}, keep_animation={"type": "boolean", "default": True},
                      **_COMMON)
        pdf = schema(dpi={"type": "integer", "minimum": 50, "maximum": 600, "default": 150},
                     **{k: v for k, v in _COMMON.items() if k in ("width", "height", "fit", "background", "auto_orient")})
        return [
            Capability(self.id, "convert", fmts, fmts, conv, "Convert between raster image formats"),
            Capability(self.id, "resize", fmts, ("same",), comp | {"properties": {**comp["properties"],
                       "quality": {**quality, "default": 92}}}, "Resize an image, keeping its format"),
            Capability(self.id, "compress", tuple(f for f in fmts if f in ("jpg", "png", "webp", "avif", "gif", "tiff")),
                       ("same",), comp, "Reduce image file size in the same format"),
            Capability(self.id, "convert", fmts, ("pdf",), pdf, "Image to PDF"),
            Capability(self.id, "images-to-pdf", fmts, ("pdf",), pdf, "Combine images into one PDF (one page each)",
                       multi_input=True),
        ]

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        op = "images-to-pdf" if task.operation == "convert" and task.target == "pdf" else task.operation
        req = {"kind": "pillow", "action": "run", **task.__dict__, "operation": "compress" if op == "resize" else op}
        res = run_python_worker(req, ctx)
        return [Output(Path(o["path"]), o["fmt"], o["expect"]) for o in res["outputs"]]

    def verify(self, out: Output, ctx: RunContext) -> dict:
        req = {"kind": "pillow", "action": "verify", "path": str(out.path), "fmt": out.fmt, "expect": out.expect}
        return run_python_worker(req, ctx)["observed"]

"""Pillow operations. Runs ONLY inside the sandboxed worker process."""
from __future__ import annotations

import warnings
from pathlib import Path

from PIL import Image, ImageOps

from .. import errors as E
from ..errors import ConversionError

PIL_NAME = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP", "avif": "AVIF", "gif": "GIF", "bmp": "BMP",
            "tiff": "TIFF", "ico": "ICO", "pdf": "PDF"}
NO_ALPHA = {"jpg", "bmp", "pdf"}
LOSSY_QUALITY = {"jpg", "webp", "avif"}
ANIMATED_OK = {"gif", "webp", "png"}  # png = APNG
# Personal metadata tags. TIFF keeps structural tags (width, strips…) in the same IFD,
# so "has any EXIF" is not a usable privacy check — look for these instead.
PRIVATE_TAGS = {0x010F: "Make", 0x0110: "Model", 0x0131: "Software", 0x0132: "DateTime", 0x013B: "Artist",
                0x8298: "Copyright", 0x8769: "ExifIFD", 0x8825: "GPSInfo", 0x9C9B: "XPTitle", 0x9C9D: "XPAuthor"}


def _guard(policy) -> None:
    Image.MAX_IMAGE_PIXELS = policy.max_image_pixels
    # Pillow only *warns* between 1x and 2x the limit; we treat that as fatal too.
    warnings.simplefilter("error", Image.DecompressionBombWarning)


def _open(path: str) -> Image.Image:
    try:
        im = Image.open(path)
        im.load()
        return im
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise ConversionError(E.RESOURCE_LIMIT, f"image too large: {e}") from None


def _hex_rgb(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _prepare(im: Image.Image, target: str, o: dict) -> Image.Image:
    if o.get("auto_orient", True):
        im = ImageOps.exif_transpose(im)
    w, h = int(o.get("width") or 0), int(o.get("height") or 0)
    if w or h:
        if o.get("fit", "contain") == "exact" and w and h:
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        else:
            tw = w or round(im.width * h / im.height)
            th = h or round(im.height * w / im.width)
            ratio = min(tw / im.width, th / im.height)
            im = im.resize((max(1, round(im.width * ratio)), max(1, round(im.height * ratio))), Image.Resampling.LANCZOS)
    has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    if target in NO_ALPHA:
        if has_alpha:
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", im.size, _hex_rgb(o.get("background", "#ffffff")))
            bg.paste(rgba, mask=rgba.getchannel("A"))
            im = bg
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
    elif target in ("webp", "avif", "png", "tiff", "ico") and im.mode not in ("RGB", "RGBA", "L", "LA", "P", "I;16"):
        im = im.convert("RGBA" if has_alpha else "RGB")
    elif target == "gif" and im.mode not in ("P", "L"):
        if has_alpha:
            im = im.convert("RGBA").quantize(colors=256, method=Image.Quantize.FASTOCTREE)
        else:
            im = im.convert("P", palette=Image.Palette.ADAPTIVE)
    return im


def _save(im: Image.Image, dst: Path, target: str, o: dict, src_info: dict, frames=None) -> None:
    kw: dict = {}
    if target in LOSSY_QUALITY:
        kw["quality"] = int(o.get("quality", 90))
    if target == "jpg":
        kw.update(optimize=True, progressive=bool(o.get("progressive", False)))
    if target == "png":
        kw["optimize"] = True
        kw["compress_level"] = 9
    if target == "webp" and o.get("lossless"):
        kw["lossless"] = True
    if target == "tiff":
        kw["compression"] = "tiff_lzw"
    if target == "ico":
        side = min(256, im.width, im.height)
        kw["sizes"] = [(s, s) for s in (256, 128, 64, 48, 32, 16) if s <= side] or [(side, side)]
    if not o.get("strip_metadata", True):
        for key in ("exif", "icc_profile"):
            if src_info.get(key) and target in ("jpg", "png", "webp", "avif", "tiff"):
                kw[key] = src_info[key]
    elif src_info.get("icc_profile") and target in ("jpg", "png", "webp", "avif", "tiff"):
        kw["icc_profile"] = src_info["icc_profile"]  # colour profile is not personal metadata; keep colours right
    if frames:
        kw.update(save_all=True, append_images=frames, loop=src_info.get("loop", 0),
                  duration=src_info.get("duration", 100))
    im.save(dst, PIL_NAME[target], **kw)


def run(req: dict, policy, progress) -> dict:
    _guard(policy)
    op, o, target = req["operation"], req["options"], req["target"]
    out_dir = Path(req["out_dir"])
    outputs = []
    if op == "images-to-pdf":
        pages = []
        for i, p in enumerate(req["inputs"]):
            pages.append(_prepare(_open(p), "pdf", o))
            progress((i + 1) / (len(req["inputs"]) + 1))
        dst = out_dir / f"{req['out_stem']}.pdf"
        pages[0].save(dst, "PDF", save_all=True, append_images=pages[1:], resolution=float(o.get("dpi", 150)))
        return {"outputs": [{"path": str(dst), "fmt": "pdf", "expect": {"pages": len(pages)}}]}

    src = req["inputs"][0]
    im = _open(src)
    info = dict(im.info)
    if op == "compress":
        target = req["input_formats"][0]
    frames = None
    n_frames = getattr(im, "n_frames", 1)
    if n_frames > 1 and target in ANIMATED_OK and o.get("keep_animation", True):
        frames = []
        for i in range(1, n_frames):
            im.seek(i)
            frames.append(_prepare(im.copy(), target, o))
            progress(i / n_frames)
        im.seek(0)
    first = _prepare(im.copy(), target, o)
    dst = out_dir / f"{req['out_stem']}.{target}"
    _save(first, dst, target, o, info, frames)
    expect = {"format": PIL_NAME[target]}
    if target != "ico":
        expect["size"] = list(first.size)
    if o.get("strip_metadata", True):
        expect["no_exif"] = True
    if frames:
        expect["frames"] = len(frames) + 1
    outputs.append({"path": str(dst), "fmt": target, "expect": expect})
    progress(1.0)
    return {"outputs": outputs}


def verify(req: dict, policy, progress) -> dict:
    _guard(policy)
    path, expect = req["path"], req["expect"]
    if req["fmt"] == "pdf":
        from pypdf import PdfReader
        n = len(PdfReader(path).pages)
        if "pages" in expect and n != expect["pages"]:
            raise ConversionError(E.OUTPUT_INVALID, f"expected {expect['pages']} pages, got {n}")
        return {"observed": {"pages": n}}
    try:
        with Image.open(path) as im:
            im.load()
            obs = {"format": im.format, "size": list(im.size), "mode": im.mode,
                   "frames": getattr(im, "n_frames", 1),
                   "private_tags": sorted(PRIVATE_TAGS[t] for t in im.getexif() if t in PRIVATE_TAGS)}
    except Exception as e:  # noqa: BLE001
        raise ConversionError(E.OUTPUT_INVALID, f"output does not open: {e}") from None
    for key in ("format", "size", "frames"):
        if key in expect and obs[key] != expect[key]:
            raise ConversionError(E.OUTPUT_INVALID, f"{key}: expected {expect[key]}, got {obs[key]}")
    if expect.get("no_exif") and obs["private_tags"]:
        raise ConversionError(E.OUTPUT_INVALID, f"metadata was not stripped: {obs['private_tags']}")
    return {"observed": obs}

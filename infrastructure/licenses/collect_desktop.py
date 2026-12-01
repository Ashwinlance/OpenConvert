"""Inventory every third-party component in the Windows desktop build and collect licence files.

    python infrastructure/licenses/collect_desktop.py

Sources of truth (from the actual build, not from memory):
- Python packages: PyInstaller's own analysis of the sidecar (Analysis-00.toc) mapped to installed distributions
- Rust crates: `cargo metadata` for the Tauri shell, filtered to the Windows target
- JavaScript: the web UI's production dependency tree in apps/web/node_modules
- Binaries: the bundled FFmpeg (`-version` configuration), the CPython runtime, NSIS
Writes build/licenses/ (shipped inside the installer) and docs/release/inventory/desktop-components.{json,md}.
This is an engineering inventory, NOT a legal opinion; see docs/release/LICENSING-REVIEW.md.
"""
from __future__ import annotations

import ast
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("OC_DESKTOP_WORK", Path(os.environ.get("TEMP", "/tmp")) / "ocd"))
OUT = ROOT / "build" / "licenses"
INV = ROOT / "docs" / "release" / "inventory"
TEXTS = Path(__file__).resolve().parent / "texts"
LICENSE_NAMES = re.compile(r"^(licen[cs]e|copying|notice|authors|copyright|unlicense|patents)", re.I)


def _x(p: Path) -> str:
    """Extended-length path on Windows: deep checkouts exceed the 260-character limit, and Python would
    otherwise report such files as missing (a licence file was once dropped silently this way)."""
    s = str(Path(p).resolve())
    return "\\\\?\\" + s if os.name == "nt" and not s.startswith("\\\\?\\") else s


def copy_license_files(files: list[Path], dest: Path) -> list[str]:
    os.makedirs(_x(dest), exist_ok=True)
    names = []
    for f in files:
        if os.path.isfile(_x(f)):
            target = dest / f.name
            i = 1
            while os.path.exists(_x(target)):
                target = dest / f"{f.stem}-{i}{f.suffix}"
                i += 1
            shutil.copyfile(_x(f), _x(target))
            names.append(target.name)
    return names


# ------------------------------------------------------------------ Python (sidecar)
def python_components() -> list[dict]:
    toc = ast.literal_eval((WORK / "sidecar-build" / "openconvert-sidecar" / "Analysis-00.toc").read_text())
    modules = set()

    def walk(x):
        if isinstance(x, (list, tuple)):
            if len(x) == 3 and all(isinstance(v, str) for v in x) and x[2] in ("PYMODULE", "EXTENSION", "PYSOURCE", "BINARY", "DATA"):
                modules.add(x[0].replace("\\", "/").split("/")[0].split(".")[0])
            else:
                for v in x:
                    walk(v)
    walk(toc)
    dists = md.packages_distributions()
    names = sorted({d for m in modules for d in dists.get(m, [])})
    out = []
    for name in names:
        dist = md.distribution(name)
        meta = dist.metadata
        lic = meta.get("License-Expression") or meta.get("License") or ""
        if not lic or len(lic) > 80:
            lic = "; ".join(c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")) or lic[:80]
        files = [Path(dist.locate_file(f)) for f in (dist.files or []) if LICENSE_NAMES.match(Path(str(f)).name)
                 or "licenses" in str(f).lower() or "BUILD_LICENSES" in str(f)]
        if name.lower().startswith("openconvert"):
            continue  # our own code: AGPL-3.0-or-later, LICENSE at the top level
        shipped = copy_license_files(files, OUT / "python" / f"{name}-{dist.version}")
        out.append({"ecosystem": "python", "name": name, "version": dist.version, "license": lic.strip() or "UNKNOWN",
                    "license_files": shipped, "source": meta.get("Home-page") or (meta.get_all("Project-URL") or [""])[0]})
    # the CPython runtime itself (python312.dll + stdlib + bundled DLLs)
    pylic = Path(sys.base_prefix) / "LICENSE.txt"
    out.append({"ecosystem": "runtime", "name": "CPython", "version": sys.version.split()[0],
                "license": "PSF-2.0 (+ bundled: OpenSSL Apache-2.0, SQLite public domain, libffi MIT, zlib, bzip2, xz, expat)",
                "license_files": copy_license_files([pylic], OUT / "runtime" / "cpython"), "source": "https://www.python.org/"})
    pyinst = md.distribution("pyinstaller")
    out.append({"ecosystem": "runtime", "name": "PyInstaller bootloader", "version": pyinst.version,
                "license": "GPL-2.0-or-later WITH Bootloader-exception",
                "license_files": copy_license_files([Path(pyinst.locate_file(f)) for f in pyinst.files or []
                                                     if LICENSE_NAMES.match(Path(str(f)).name)], OUT / "runtime" / "pyinstaller"),
                "source": "https://github.com/pyinstaller/pyinstaller"})
    return out


# ------------------------------------------------------------------ Rust (Tauri shell)
def rust_components() -> list[dict]:
    cargo = Path.home() / ".cargo" / "bin" / ("cargo.exe" if os.name == "nt" else "cargo")
    manifest = str(WORK / "app" / "src-tauri" / "Cargo.toml")
    # A fresh machine (e.g. CI) has no crate sources yet: download exactly what Cargo.lock pins, so the
    # licence files can be read from each package (found by the first hosted CI run).
    subprocess.run([str(cargo), "fetch", "--locked", "--manifest-path", manifest], check=True)
    res = subprocess.run([str(cargo), "metadata", "--format-version", "1", "--locked", "--offline", "--filter-platform",
                          "x86_64-pc-windows-msvc", "--manifest-path", manifest],
                         capture_output=True, text=True, encoding="utf-8")
    if res.returncode:
        raise SystemExit(f"cargo metadata failed:\n{res.stderr}")
    meta = json.loads(res.stdout)
    in_graph = {n["id"] for n in meta["resolve"]["nodes"]}
    out = []
    for p in meta["packages"]:
        if p["id"] not in in_graph or p["source"] is None:  # skip our own crate
            continue
        pkg_dir = Path(p["manifest_path"]).parent
        files = [f for f in pkg_dir.iterdir() if f.is_file() and LICENSE_NAMES.match(f.name)]
        origin = "crate package"
        if not files:
            # The published crate has no licence file: use the text taken from the upstream repository
            # at the exact published commit, stored with its provenance (SOURCE.txt) in the repo.
            supplied = TEXTS / "crates" / f"{p['name']}-{p['version']}"
            files = sorted(supplied / n for n in os.listdir(_x(supplied))) if os.path.isdir(_x(supplied)) else []
            origin = "upstream repository text (see SOURCE.txt)" if files else "none"
        shipped = copy_license_files(files, OUT / "rust" / f"{p['name']}-{p['version']}")
        if origin.startswith("upstream") and len(shipped) != len(files):
            raise SystemExit(f"{p['name']} {p['version']}: only {shipped} of {[f.name for f in files]} were copied")
        out.append({"ecosystem": "rust", "name": p["name"], "version": p["version"],
                    "license": p.get("license") or ("see " + p["license_file"] if p.get("license_file") else "UNKNOWN"),
                    "license_files": shipped, "license_origin": origin, "source": p.get("repository") or ""})
    return out


def webview2_sdk_component(rust: list[dict]) -> list[dict]:
    """Microsoft's WebView2 loader is statically linked (WebView2LoaderStatic.lib via webview2-com-sys, MSVC target)."""
    sys_crate = next((c for c in rust if c["name"] == "webview2-com-sys"), None)
    if sys_crate is None:
        return []
    texts = sorted(TEXTS.glob("webview2-sdk-*"))
    sdk = texts[-1].name.removeprefix("webview2-sdk-") if texts else "UNKNOWN"
    registry = Path.home() / ".cargo" / "registry" / "src"
    loader = next(registry.glob(f"*/webview2-com-sys-{sys_crate['version']}/x64/WebView2Loader.dll"), None)
    if loader is not None and os.name == "nt":  # the DLL shipped beside the static library carries the SDK version
        found = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Item '{loader}').VersionInfo.FileVersion"],
                               capture_output=True, text=True).stdout.strip()
        if found and found != sdk:
            raise SystemExit(f"webview2-com-sys {sys_crate['version']} bundles WebView2 SDK {found}, but licence texts are for {sdk}")
    files = copy_license_files([f for t in texts[-1:] for f in sorted(t.iterdir())], OUT / "microsoft" / f"webview2-sdk-{sdk}")
    return [{"ecosystem": "binary", "name": "Microsoft Edge WebView2 SDK loader (WebView2LoaderStatic.lib)", "version": sdk,
             "license": "BSD-3-Clause-style Microsoft licence (LICENSE.txt) + NOTICE.txt", "license_files": files,
             "license_origin": "NuGet package Microsoft.Web.WebView2 (see SOURCE.txt)",
             "source": "https://www.nuget.org/packages/Microsoft.Web.WebView2/",
             "notes": f"statically linked into openconvert.exe through webview2-com-sys {sys_crate['version']}"}]


# ------------------------------------------------------------------ JavaScript (web UI bundle)
def js_components() -> list[dict]:
    nm = ROOT / "apps" / "web" / "node_modules"
    pkg = json.loads((ROOT / "apps" / "web" / "package.json").read_text())
    seen, queue, out = set(), list(pkg.get("dependencies", {})), []
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        d = nm / name
        meta = json.loads((d / "package.json").read_text())
        queue += list(meta.get("dependencies", {}))
        files = [f for f in d.iterdir() if f.is_file() and LICENSE_NAMES.match(f.name)]
        lic = meta.get("license") or "UNKNOWN"
        if name.startswith("@fontsource"):
            lic = f"{lic} (CSS) / OFL-1.1 (Inter font files)"
        shipped = copy_license_files(files, OUT / "javascript" / f"{name.replace('/', '__')}-{meta['version']}")
        out.append({"ecosystem": "npm", "name": name, "version": meta["version"], "license": lic,
                    "license_files": shipped, "source": (meta.get("repository") or {}).get("url", "")
                    if isinstance(meta.get("repository"), dict) else meta.get("repository", "")})
    return sorted(out, key=lambda c: c["name"])


# ------------------------------------------------------------------ binaries
def ffmpeg_component() -> dict:
    import hashlib
    exe = next((WORK / "sidecar-dist" / "openconvert-sidecar" / "_internal" / "engines").glob("ffmpeg*"))
    banner = subprocess.run([str(exe), "-hide_banner", "-version"], capture_output=True, text=True, encoding="utf-8").stdout
    version = re.search(r"ffmpeg version (\S+)", banner).group(1)
    config = re.search(r"configuration: (.*)", banner).group(1)
    libs = sorted(set(re.findall(r"--enable-(lib\w+|zlib|bzlib|lzma)", config)))
    (OUT / "ffmpeg").mkdir(parents=True, exist_ok=True)
    (OUT / "ffmpeg" / "BUILD-CONFIGURATION.txt").write_text(banner, encoding="utf-8")
    if version.endswith("-openconvert"):
        # Our reproducible build (infrastructure/ffmpeg): ship its BUILDINFO and every licence text it
        # collected from the unmodified sources; refuse to continue if the bundled binary is not the
        # one that BUILDINFO describes (binary/source correspondence).
        build = Path(os.environ.get("OC_FFMPEG_DIR", ROOT / "build" / "ffmpeg-win64"))
        info = (build / "BUILDINFO.txt").read_text(encoding="utf-8")
        want = re.search(r"ffmpeg\.exe sha256: (\w+)", info).group(1)
        got = hashlib.sha256(exe.read_bytes()).hexdigest()
        if got != want:
            raise SystemExit(f"bundled FFmpeg {got} is not the binary described by {build / 'BUILDINFO.txt'} ({want})")
        shutil.copyfile(_x(build / "BUILDINFO.txt"), _x(OUT / "ffmpeg" / "BUILDINFO.txt"))
        # one flat folder, "<component>__<file>": keeps paths short (Windows 260-character limit in deep checkouts)
        os.makedirs(_x(OUT / "ffmpeg" / "licenses"))
        shipped = ["BUILD-CONFIGURATION.txt", "BUILDINFO.txt"]
        for p in sorted((build / "licenses").rglob("*")):
            if p.is_file():
                flat = p.relative_to(build / "licenses").as_posix().replace("toolchain-runtime/", "rt-").replace("/", "__")
                shutil.copyfile(_x(p), _x(OUT / "ffmpeg" / "licenses" / flat))
                shipped.append(f"licenses/{flat}")
        return {"ecosystem": "binary", "name": "FFmpeg (OpenConvert build)", "version": version,
                "license": "GPL-2.0-or-later (--enable-gpl; x264/x265 GPL-2.0-or-later, LAME LGPL-2.0-or-later, "
                           "libvpx/libaom/Opus/Ogg/Vorbis BSD, zlib Zlib, bzip2, liblzma 0BSD)",
                "license_files": shipped, "license_origin": "unmodified upstream sources (infrastructure/ffmpeg/sources.lock.json)",
                "source": "Corresponding Source: openconvert-ffmpeg-<version>-win64-source.tar "
                          "(docs/release/FFMPEG_SOURCE_DISTRIBUTION.md)",
                "sha256": got, "notes": "statically linked: " + ", ".join(libs)}
    ff_files = copy_license_files([TEXTS / "FFmpeg-COPYING.GPLv3", TEXTS / "FFmpeg-LICENSE.md"], OUT / "ffmpeg")
    return {"ecosystem": "binary", "name": "FFmpeg (third-party gyan.dev build, NOT for distribution)", "version": version,
            "license": "GPL-3.0-or-later (build uses --enable-gpl --enable-version3)",
            "license_files": ["BUILD-CONFIGURATION.txt", *ff_files],
            "source": "Corresponding Source NOT available (docs/release/FFMPEG_SOURCE_DISTRIBUTION.md)",
            "notes": "statically linked third-party libraries: " + ", ".join(libs)}


def binary_components() -> list[dict]:
    nsis_files = copy_license_files([TEXTS / "NSIS-COPYING.txt"], OUT / "nsis")
    return [
        ffmpeg_component(),
        {"ecosystem": "binary", "name": "NSIS (installer stub) + nsis_tauri_utils", "version": "3.08 / 0.4.1",
         "license": "zlib/libpng and others per NSIS COPYING (NSIS); MIT OR Apache-2.0 (nsis_tauri_utils)",
         "license_files": nsis_files,
         "source": "https://nsis.sourceforge.io/ ; https://github.com/tauri-apps/nsis-tauri-utils"},
    ]


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    rust = rust_components()
    comps = binary_components() + webview2_sdk_component(rust) + python_components() + rust + js_components()
    shutil.copyfile(ROOT / "LICENSE", OUT / "OpenConvert-LICENSE-AGPL-3.0.txt")
    for name in ("THIRD_PARTY_NOTICES.md", "SOURCE-OFFER.txt"):
        shutil.copyfile(ROOT / name, OUT / name)
    INV.mkdir(parents=True, exist_ok=True)
    (INV / "desktop-components.json").write_text(json.dumps(comps, indent=1), encoding="utf-8")
    rows = [f"| {c['ecosystem']} | {c['name']} | {c['version']} | {c['license']} | {len(c['license_files'])} | "
            f"{c.get('license_origin', 'package')} |" for c in comps]
    unknown = [c for c in comps if c["license"] in ("UNKNOWN", "") or not c["license_files"]]
    # Dual/multi-licensed crates: we never pick one alternative; every licence file in the package is shipped.
    multi = [c for c in comps if c["ecosystem"] == "rust" and re.search(r" OR |/", c["license"])]
    (INV / "desktop-components.md").write_text(
        "# Desktop build: component inventory (generated)\n\n"
        "Generated by `infrastructure/licenses/collect_desktop.py` from the actual build. Licence files are shipped in the "
        "installer under `licenses/`.\n\n"
        f"Components: {len(comps)}. Needing manual review (unknown licence, or no licence file found): {len(unknown)}.\n\n"
        "| Ecosystem | Component | Version | Declared licence | Licence files shipped | Licence text origin |\n"
        "|---|---|---|---|---|---|\n"
        + "\n".join(rows) + "\n\n## Needs manual review\n\n"
        + ("\n".join(f"- {c['ecosystem']} {c['name']} {c['version']}: licence `{c['license']}`, files: {c['license_files'] or 'none found'}"
                     for c in unknown) or "- none")
        + f"\n\n## Dual- or multi-licensed crates ({len(multi)})\n\n"
        "No alternative is selected: every licence file the crate package contains is shipped.\n\n"
        "| Crate | Version | Licence expression | Files shipped |\n|---|---|---|---|\n"
        + "\n".join(f"| {c['name']} | {c['version']} | {c['license']} | {', '.join(c['license_files'])} |" for c in multi)
        + "\n", encoding="utf-8")
    from collections import Counter
    print(f"{len(comps)} components; by ecosystem: {dict(Counter(c['ecosystem'] for c in comps))}; review needed: {len(unknown)}")
    print("licences:", Counter(c["license"] for c in comps).most_common(12))


if __name__ == "__main__":
    main()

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


def copy_license_files(files: list[Path], dest: Path) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    for f in files:
        if f.is_file():
            target = dest / f.name
            i = 1
            while target.exists():
                target = dest / f"{f.stem}-{i}{f.suffix}"
                i += 1
            shutil.copyfile(f, target)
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
    res = subprocess.run([str(cargo), "metadata", "--format-version", "1", "--offline", "--filter-platform",
                          "x86_64-pc-windows-msvc", "--manifest-path", str(WORK / "app" / "src-tauri" / "Cargo.toml")],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    meta = json.loads(res.stdout)
    in_graph = {n["id"] for n in meta["resolve"]["nodes"]}
    out = []
    for p in meta["packages"]:
        if p["id"] not in in_graph or p["source"] is None:  # skip our own crate
            continue
        pkg_dir = Path(p["manifest_path"]).parent
        files = [f for f in pkg_dir.iterdir() if f.is_file() and LICENSE_NAMES.match(f.name)]
        shipped = copy_license_files(files, OUT / "rust" / f"{p['name']}-{p['version']}")
        out.append({"ecosystem": "rust", "name": p["name"], "version": p["version"],
                    "license": p.get("license") or ("see " + p["license_file"] if p.get("license_file") else "UNKNOWN"),
                    "license_files": shipped, "source": p.get("repository") or ""})
    return out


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
def binary_components() -> list[dict]:
    exe = next((WORK / "sidecar-dist" / "openconvert-sidecar" / "_internal" / "engines").glob("ffmpeg*"))
    banner = subprocess.run([str(exe), "-hide_banner", "-version"], capture_output=True, text=True, encoding="utf-8").stdout
    version = re.search(r"ffmpeg version (\S+)", banner).group(1)
    config = re.search(r"configuration: (.*)", banner).group(1)
    (OUT / "ffmpeg").mkdir(parents=True, exist_ok=True)
    (OUT / "ffmpeg" / "BUILD-CONFIGURATION.txt").write_text(banner, encoding="utf-8")
    ff_files = copy_license_files([TEXTS / "FFmpeg-COPYING.GPLv3", TEXTS / "FFmpeg-LICENSE.md"], OUT / "ffmpeg")
    nsis_files = copy_license_files([TEXTS / "NSIS-COPYING.txt"], OUT / "nsis")
    libs = sorted(set(re.findall(r"--enable-(lib\w+)", config)))
    return [
        {"ecosystem": "binary", "name": "FFmpeg", "version": version,
         "license": "GPL-3.0-or-later (build uses --enable-gpl --enable-version3)",
         "license_files": ["BUILD-CONFIGURATION.txt", *ff_files],
         "source": "https://ffmpeg.org/releases/ (7.1) + https://www.gyan.dev/ffmpeg/builds/ (build scripts/sources)",
         "notes": "statically linked third-party libraries: " + ", ".join(libs)},
        {"ecosystem": "binary", "name": "NSIS (installer stub) + nsis_tauri_utils", "version": "3.08 / 0.4.1",
         "license": "zlib/libpng and others per NSIS COPYING (NSIS); MIT OR Apache-2.0 (nsis_tauri_utils)",
         "license_files": nsis_files,
         "source": "https://nsis.sourceforge.io/ ; https://github.com/tauri-apps/nsis-tauri-utils"},
    ]


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    comps = binary_components() + python_components() + rust_components() + js_components()
    shutil.copyfile(ROOT / "LICENSE", OUT / "OpenConvert-LICENSE-AGPL-3.0.txt")
    for name in ("THIRD_PARTY_NOTICES.md", "SOURCE-OFFER.txt"):
        shutil.copyfile(ROOT / name, OUT / name)
    INV.mkdir(parents=True, exist_ok=True)
    (INV / "desktop-components.json").write_text(json.dumps(comps, indent=1), encoding="utf-8")
    rows = [f"| {c['ecosystem']} | {c['name']} | {c['version']} | {c['license']} | {len(c['license_files'])} |" for c in comps]
    unknown = [c for c in comps if c["license"] in ("UNKNOWN", "") or not c["license_files"]]
    (INV / "desktop-components.md").write_text(
        "# Desktop build: component inventory (generated)\n\n"
        "Generated by `infrastructure/licenses/collect_desktop.py` from the actual build. Licence files are shipped in the "
        "installer under `licenses/`.\n\n"
        f"Components: {len(comps)}. Needing manual review (unknown licence, or no licence file found in the package): {len(unknown)}.\n\n"
        "| Ecosystem | Component | Version | Declared licence | Licence files shipped |\n|---|---|---|---|---|\n"
        + "\n".join(rows) + "\n\n## Needs manual review\n\n"
        + ("\n".join(f"- {c['ecosystem']} {c['name']} {c['version']}: licence `{c['license']}`, files: {c['license_files'] or 'none found'}"
                     for c in unknown) or "- none") + "\n", encoding="utf-8")
    from collections import Counter
    print(f"{len(comps)} components; by ecosystem: {dict(Counter(c['ecosystem'] for c in comps))}; review needed: {len(unknown)}")
    print("licences:", Counter(c["license"] for c in comps).most_common(12))


if __name__ == "__main__":
    main()

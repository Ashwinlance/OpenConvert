"""Build the image's Python wheelhouse on the host: `python infrastructure/docker/fetch_wheels.py [--out DIR]`.

Then build with:  docker build --build-context wheels=DIR -f infrastructure/docker/Dockerfile .

The Docker build installs Python packages with `--no-index` from build/wheels, so:
- builds work behind TLS-inspecting proxies/antivirus (the host already trusts them; we never
  disable certificate verification inside the image), and
- builds are reproducible and can run fully offline (air-gapped self-hosting).
Pins below are the versions tested in CI; bump them deliberately.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = [
    "pillow==13.0.0", "pypdf==5.1.0", "cryptography==44.0.0", "fastapi==0.115.6", "uvicorn==0.32.1",
    "pypdfium2==4.30.0", "psycopg[binary]==3.2.3",
]
TEST = ["pytest==8.3.4", "httpx==0.28.1", "pytest-cov==6.0.0"]
PLATFORM = ["--platform", "manylinux_2_28_x86_64", "--platform", "manylinux_2_17_x86_64",
            "--platform", "manylinux2014_x86_64", "--platform", "any",
            "--implementation", "cp", "--python-version", "3.12", "--only-binary=:all:"]


def pip(*args: str) -> None:
    subprocess.run([sys.executable, "-m", "pip", *args], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "wheels",
                    help="wheelhouse directory (use a short path on Windows: wheel names are long)")
    out = ap.parse_args().out.resolve()
    global OUT
    OUT = out
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    pip("download", "--dest", str(OUT), *PLATFORM, *RUNTIME, *TEST)
    # Build our own packages from a short temporary copy (setuptools' in-tree build dir can exceed
    # Windows' 260-character path limit when the repository lives in a deep folder).
    import tempfile
    with tempfile.TemporaryDirectory(prefix="ocw") as tmp:
        for name, src in (("core", ROOT / "packages" / "core"), ("server", ROOT / "apps" / "server")):
            dst = Path(tmp) / name
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("build", "*.egg-info", "__pycache__"))
            pip("wheel", "--no-deps", "--wheel-dir", str(OUT), str(dst))
    names = sorted(p.name for p in OUT.glob("*.whl"))
    (OUT / "MANIFEST.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
    print(f"{len(names)} wheels in {OUT}")


if __name__ == "__main__":
    main()

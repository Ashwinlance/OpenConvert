#!/bin/sh
# Cross-compiles FFmpeg for Windows x64 with exactly the external libraries OpenConvert uses
# (run inside infrastructure/ffmpeg/Dockerfile). Sources are verified against sources.lock.json
# and used unmodified. Output in /out: ffmpeg.exe, BUILDINFO.txt, licenses/, SHA256SUMS.
set -eu
HOST=x86_64-w64-mingw32
PREFIX=/opt/w64
SRC=/build/sources
WORK=/build/work
OUT=/out
JOBS=$(nproc)
export LC_ALL=C TZ=UTC
export PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig" PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig"
# -ffile-prefix-map keeps build paths out of the binary (reproducibility).
export CFLAGS="-O2 -ffile-prefix-map=$WORK=src"
export CXXFLAGS="$CFLAGS"
mkdir -p "$WORK" "$OUT/licenses" "$PREFIX/include" "$PREFIX/lib"

log() { printf '\n===== %s\n' "$*"; }
unpack() {  # unpack <dir> <archive>: fresh extraction, then cd into it
  rm -rf "${WORK:?}/$1"; mkdir -p "$WORK/$1"
  tar -xf "$SRC/$2" -C "$WORK/$1" --strip-components=1
  cd "$WORK/$1"
}
lic() {  # lic <component> <files...>: ship licence texts from the unmodified sources
  comp=$1; shift; mkdir -p "$OUT/licenses/$comp"
  for f in "$@"; do cp "$f" "$OUT/licenses/$comp/"; done
}

log "verify sources against sources.lock.json"
python3 - <<'EOF'
import hashlib, json, pathlib, sys
lock = json.loads(pathlib.Path("/build/sources.lock.json").read_text())
bad = 0
for s in lock["sources"]:
    for f, want in [(s["file"], s["sha256"])] + ([(s["signature"]["file"], s["signature"]["sha256"])] if "signature" in s else []):
        p = pathlib.Path("/build/sources") / f
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "missing"
        print(("OK " if got == want else "BAD"), f)
        bad += got != want
sys.exit(1 if bad else 0)
EOF
$HOST-gcc -v 2>&1 | grep -q "Thread model: posix" || { echo "MinGW-w64 POSIX thread model required"; exit 1; }

log zlib
unpack zlib zlib-1.3.2.tar.xz
make -f win32/Makefile.gcc PREFIX=$HOST- CFLAGS="$CFLAGS" -j"$JOBS" libz.a
cp zlib.h zconf.h "$PREFIX/include/" && cp libz.a "$PREFIX/lib/"
lic zlib LICENSE

log bzip2
unpack bzip2 bzip2-1.0.8.tar.gz
make CC=$HOST-gcc AR=$HOST-ar RANLIB=$HOST-ranlib CFLAGS="$CFLAGS -DBZ_EXPORT -D_FILE_OFFSET_BITS=64" -j"$JOBS" libbz2.a
cp bzlib.h "$PREFIX/include/" && cp libbz2.a "$PREFIX/lib/"
lic bzip2 LICENSE

log "xz (liblzma)"
unpack xz xz-5.8.4.tar.xz
./configure --host=$HOST --prefix="$PREFIX" --enable-static --disable-shared --disable-xz --disable-xzdec \
  --disable-lzmadec --disable-lzmainfo --disable-lzma-links --disable-scripts --disable-doc --disable-nls
make -j"$JOBS" && make install
lic xz COPYING COPYING.0BSD

log libogg
unpack ogg libogg-1.3.6.tar.xz
./configure --host=$HOST --prefix="$PREFIX" --enable-static --disable-shared
make -j"$JOBS" && make install
lic libogg COPYING

log libvorbis
unpack vorbis libvorbis-1.3.7.tar.xz
./configure --host=$HOST --prefix="$PREFIX" --enable-static --disable-shared --disable-docs --disable-examples --disable-oggtest
make -j"$JOBS" && make install
lic libvorbis COPYING

log opus
unpack opus opus-1.5.2.tar.gz
# No stack protector / fortify: they would need MinGW's libssp at link time.
CFLAGS="$CFLAGS -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0" ./configure --host=$HOST --prefix="$PREFIX" \
  --enable-static --disable-shared --disable-doc --disable-extra-programs --disable-stack-protector
make -j"$JOBS" && make install
lic opus COPYING

log lame
unpack lame lame-3.100.tar.gz
./configure --host=$HOST --prefix="$PREFIX" --enable-static --disable-shared --disable-frontend --disable-gtktest
make -j"$JOBS" && make install
lic lame COPYING

log x264
unpack x264 x264-b35605ace3ddf7c1a5d67a2eb553f034aef41d55.tar.bz2
./configure --host=$HOST --cross-prefix=$HOST- --prefix="$PREFIX" --enable-static --disable-cli --disable-opencl
make -j"$JOBS" && make install
lic x264 COPYING

log x265
unpack x265 x265_4.1.tar.gz
# x265's CMake reads the release tarball's x265Version.txt only when find_package(Git) succeeds.
# No repository is involved, so a no-op executable satisfies it (git itself is never run).
cmake -S source -B "$WORK/x265-build" -DCMAKE_TOOLCHAIN_FILE=/build/mingw-w64.cmake -DCMAKE_BUILD_TYPE=Release \
  -DGIT_EXECUTABLE=/bin/true \
  -DCMAKE_INSTALL_PREFIX="$PREFIX" -DENABLE_SHARED=OFF -DENABLE_CLI=OFF -DENABLE_ASSEMBLY=ON
cmake --build "$WORK/x265-build" -j"$JOBS" && cmake --install "$WORK/x265-build"
# A static MinGW link has no libgcc_s; C++ runtime is linked statically.
sed -i -e 's/-lgcc_s//g' -e 's/^Libs.private:.*/Libs.private: -lstdc++/' "$PREFIX/lib/pkgconfig/x265.pc"
lic x265 COPYING

log libvpx
unpack vpx libvpx-1.15.2.tar.gz
CROSS=$HOST- ./configure --target=x86_64-win64-gcc --prefix="$PREFIX" --enable-static --disable-shared \
  --disable-examples --disable-tools --disable-docs --disable-unit-tests --enable-vp9-highbitdepth --as=nasm
make -j"$JOBS" && make install
lic libvpx LICENSE PATENTS AUTHORS

log libaom
unpack aom libaom-3.15.3.tar.gz
cmake -S . -B "$WORK/aom-build" -DCMAKE_TOOLCHAIN_FILE="$WORK/aom/cmake/toolchains/x86_64-mingw-gcc.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DBUILD_SHARED_LIBS=0 -DENABLE_DOCS=0 \
  -DENABLE_EXAMPLES=0 -DENABLE_TESTS=0 -DENABLE_TESTDATA=0 -DENABLE_TOOLS=0 -DENABLE_NASM=1
cmake --build "$WORK/aom-build" -j"$JOBS" && cmake --install "$WORK/aom-build"
lic libaom LICENSE PATENTS

log FFmpeg
unpack ffmpeg ffmpeg-7.1.5.tar.xz
./configure --prefix="$PREFIX" --arch=x86_64 --target-os=mingw32 --cross-prefix=$HOST- \
  --pkg-config=pkg-config --pkg-config-flags=--static --extra-version=openconvert \
  --enable-gpl --enable-static --disable-shared \
  --disable-autodetect --enable-w32threads --disable-network \
  --disable-doc --disable-debug --disable-ffplay --disable-ffprobe \
  --enable-zlib --enable-bzlib --enable-lzma \
  --enable-libx264 --enable-libx265 --enable-libvpx --enable-libaom \
  --enable-libmp3lame --enable-libopus --enable-libvorbis \
  --extra-cflags="-I$PREFIX/include -DLZMA_API_STATIC -DBZ_EXPORT" \
  --extra-ldflags="-L$PREFIX/lib -static -Wl,--no-insert-timestamp" \
  --extra-libs="-lstdc++ -lpthread"
make -j"$JOBS"
cp ffmpeg.exe "$OUT/ffmpeg.exe"
# strip stamps the build time into the PE header: zero it so rebuilds are byte-identical.
python3 /build/pe_normalize.py "$OUT/ffmpeg.exe"
lic ffmpeg LICENSE.md COPYING.GPLv2 COPYING.LGPLv2.1 CREDITS
# Statically linked MinGW-w64 runtime (CRT, winpthreads) and GCC runtime (libgcc, libstdc++):
# their Debian copyright files (licences + exceptions). Missing ones are reported in BUILDINFO.
for pkg in mingw-w64-x86-64-dev mingw-w64-common gcc-mingw-w64-base gcc-mingw-w64-x86-64-posix; do
  if [ -f "/usr/share/doc/$pkg/copyright" ]; then
    mkdir -p "$OUT/licenses/toolchain-runtime/$pkg" && cp "/usr/share/doc/$pkg/copyright" "$OUT/licenses/toolchain-runtime/$pkg/"
  else
    echo "$pkg" >> "$WORK/missing-runtime-copyright.txt"
  fi
done

log BUILDINFO
{
  echo "OpenConvert FFmpeg build for Windows x64"
  echo "ffmpeg.exe sha256: $(sha256sum "$OUT/ffmpeg.exe" | cut -d' ' -f1)"
  echo
  echo "FFmpeg configuration:"
  sed -n 's/^#define FFMPEG_CONFIGURATION "\(.*\)"$/\1/p' config.h
  echo
  echo "Toolchain:"
  $HOST-gcc --version | head -1
  $HOST-ld --version | head -1
  nasm -v
  cmake --version | head -1
  echo
  echo "Debian packages (snapshot $(grep -o 'archive/debian/[0-9TZ]*' /etc/apt/sources.list.d/snapshot.sources | head -1 | cut -d/ -f3)):"
  dpkg-query -W -f '${Package} ${Version}\n' | grep -E 'mingw|binutils|nasm|cmake|pkgconf|^make ' | sort
  echo
  echo "Sources (sha256):"
  cd "$SRC" && sha256sum ffmpeg-*.tar.* x264-*.tar.* x265_*.tar.* libvpx-*.tar.* libaom-*.tar.gz lame-*.tar.* opus-*.tar.* \
    libogg-*.tar.* libvorbis-*.tar.* zlib-*.tar.xz bzip2-*.tar.gz xz-*.tar.xz
} > "$OUT/BUILDINFO.txt"
cd "$OUT" && find . -type f ! -name SHA256SUMS | sort | xargs sha256sum > SHA256SUMS
cat "$OUT/BUILDINFO.txt"

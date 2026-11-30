# syntax=docker/dockerfile:1
# Reproducible Windows x64 build of the FFmpeg binary bundled in the OpenConvert desktop app.
# Cross-compiled with MinGW-w64 on a pinned Debian toolchain, from the pinned sources in
# sources.lock.json (used unmodified). See infrastructure/ffmpeg/README.md.
#
#   python infrastructure/ffmpeg/fetch_sources.py --dest build/ffmpeg-sources
#   docker build --build-context sources=build/ffmpeg-sources -f infrastructure/ffmpeg/Dockerfile \
#       --output type=local,dest=build/ffmpeg-win64 infrastructure/ffmpeg
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS build
ARG SNAPSHOT=20261126T000000Z
# Optional: an HTTP proxy for apt (see apt_https_relay.py) where containers cannot reach the archive.
ARG APT_PROXY=
# The toolchain comes from a fixed snapshot of the Debian archive, so every build uses the same
# compiler and tools. Plain HTTP is fine: apt verifies the signed Release files and package hashes.
# gcc/libc6-dev: FFmpeg's configure builds small helper tools for the build machine itself.
RUN if [ -n "$APT_PROXY" ]; then echo "Acquire::http::Proxy \"$APT_PROXY\";" > /etc/apt/apt.conf.d/90proxy; fi \
 && rm -f /etc/apt/sources.list.d/debian.sources \
 && printf '%s\n' \
      "Types: deb" "URIs: http://snapshot.debian.org/archive/debian/${SNAPSHOT}" \
      "Suites: trixie trixie-updates" "Components: main" \
      "Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg" "Check-Valid-Until: no" "" \
      "Types: deb" "URIs: http://snapshot.debian.org/archive/debian-security/${SNAPSHOT}" \
      "Suites: trixie-security" "Components: main" \
      "Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg" "Check-Valid-Until: no" \
      > /etc/apt/sources.list.d/snapshot.sources \
 && apt-get -o Acquire::Retries=5 update \
 && apt-get -o Acquire::Retries=5 install -y --no-install-recommends \
      gcc-mingw-w64-x86-64-posix g++-mingw-w64-x86-64-posix binutils-mingw-w64-x86-64 mingw-w64-x86-64-dev \
      nasm make cmake pkgconf perl python3 xz-utils bzip2 gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/90proxy
COPY build.sh mingw-w64.cmake sources.lock.json pe_normalize.py /build/
RUN --mount=type=bind,from=sources,target=/build/sources sh /build/build.sh

FROM scratch AS export
COPY --from=build /out/ /

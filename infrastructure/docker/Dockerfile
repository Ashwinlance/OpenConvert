# OpenConvert self-hosted image: server, worker, web UI and every engine (M3).
# Build from the repository root (after `npm run build` in apps/web):
#   python infrastructure/docker/fetch_wheels.py --out build/wheels
#   docker build --build-context wheels=build/wheels -f infrastructure/docker/Dockerfile -t openconvert:dev .
# Targets: runtime (default) and test (runtime plus the test suite).

# The web UI is built on the host/CI first (`npm ci && npm run build` in apps/web, which also
# type-checks and is covered by Vitest/Playwright) and copied in. Building it inside Docker
# was unreliable here (npm "Exit handler never called" on slow container networking).

# ---------------------------------------------------------------- runtime
# Debian 13 "trixie" ships FFmpeg 7.1 (the core requires >= 6, ADR-007), LibreOffice 25.x,
# Ghostscript 10.x, qpdf 12, 7-Zip 24, Tesseract 5 and Calibre 7+ from the distribution
# archive, so every engine comes with Debian's security updates.
FROM python:3.12-slim-trixie AS runtime
ARG INCLUDE_CALIBRE=1
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    QT_QPA_PLATFORM=offscreen \
    OMP_THREAD_LIMIT=1

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        ffmpeg ghostscript qpdf 7zip \
        libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui \
        fonts-dejavu-core fonts-liberation2 fonts-noto-core \
        tesseract-ocr tesseract-ocr-eng ocrmypdf \
        tini ca-certificates; \
    if [ "$INCLUDE_CALIBRE" = "1" ]; then apt-get install -y --no-install-recommends calibre; fi; \
    rm -rf /var/lib/apt/lists/*

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin oc
WORKDIR /app
# Python packages come from a wheelhouse prepared on the host (fetch_wheels.py) and passed as the
# "wheels" build context: offline, reproducible, and never bypasses TLS verification.
RUN --mount=type=bind,from=wheels,target=/wheels pip install --no-index --find-links /wheels openconvert-core openconvert-server "pypdfium2==4.30.0" "psycopg[binary]==3.2.3"
COPY apps/web/dist /app/web
COPY infrastructure/docker/entrypoint.sh /usr/local/bin/oc-entrypoint
RUN chmod 0755 /usr/local/bin/oc-entrypoint && mkdir -p /data && chown oc:oc /data

USER oc
ENV OPENCONVERT_SERVER_DATA_DIR=/data \
    OPENCONVERT_SERVER_STATIC_DIR=/app/web \
    HOME=/tmp
VOLUME ["/data"]
EXPOSE 8765
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/oc-entrypoint"]
CMD ["server"]

# ---------------------------------------------------------------- test (runs the full suite with every engine present)
FROM runtime AS test
USER root
RUN --mount=type=bind,from=wheels,target=/wheels pip install --no-index --find-links /wheels "pytest==8.3.4" "httpx==0.28.1" "pytest-cov==6.0.0"
COPY pyproject.toml /app/pyproject.toml
COPY tests /app/tests
COPY spikes /app/spikes
RUN chown -R oc:oc /app
USER oc
ENTRYPOINT []
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

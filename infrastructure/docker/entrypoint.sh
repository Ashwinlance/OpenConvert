#!/bin/sh
# OpenConvert container entry point.
#   server  - HTTP API + web UI (no conversion workers when OPENCONVERT_SERVER_RUN_WORKERS=0)
#   worker  - conversion workers only (meant to run with no network, read-only rootfs)
#   engines - print engine availability and exit
set -eu
cmd="${1:-server}"
shift || true
case "$cmd" in
  server)  exec openconvert-server --host 0.0.0.0 --port "${PORT:-8765}" "$@" ;;
  worker)  exec openconvert-worker "$@" ;;
  engines) exec openconvert engines ;;
  *)       exec "$cmd" "$@" ;;
esac

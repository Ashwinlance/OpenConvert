"""Optional apt relay for networks where containers cannot reach the Debian archive directly.

    python infrastructure/ffmpeg/apt_https_relay.py [--port 3142]
    docker build --build-arg APT_PROXY=http://host.docker.internal:3142 ...

apt inside the build container sends plain-HTTP proxy requests for snapshot.debian.org /
deb.debian.org; the relay fetches the same path over HTTPS on the host, with TLS verified against
the host's trust store (verification stays ON), and returns it. apt still verifies the signed
Release files and every package hash, so the relay cannot alter what is installed. Only GET for the
two Debian hosts is relayed; anything else is refused. Listens on 127.0.0.1 only. Not needed in CI
or on networks where the container can reach the archive itself.
"""
from __future__ import annotations

import argparse
import http.server
import urllib.parse
import urllib.request

ALLOWED = {"snapshot.debian.org", "deb.debian.org"}


class Relay(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        url = urllib.parse.urlsplit(self.path)
        if url.scheme != "http" or url.hostname not in ALLOWED:
            self.send_error(403, "only Debian archive hosts are relayed")
            return
        target = urllib.parse.urlunsplit(("https", url.hostname, url.path, url.query, ""))
        try:
            with urllib.request.urlopen(target, timeout=300) as r:  # noqa: S310 (fixed https hosts)
                self.send_response(200)
                length = r.headers.get("Content-Length")
                if length:
                    self.send_header("Content-Length", length)
                self.send_header("Content-Type", r.headers.get("Content-Type", "application/octet-stream"))
                self.end_headers()
                while chunk := r.read(1 << 16):
                    self.wfile.write(chunk)
        except urllib.error.HTTPError as e:
            self.send_error(e.code, str(e.reason)[:100])
        except Exception as e:  # noqa: BLE001
            self.send_error(502, str(e)[:100])

    def log_message(self, fmt, *args):
        print("relay:", fmt % args, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=3142)
    port = ap.parse_args().port
    print(f"apt relay on 127.0.0.1:{port} for {sorted(ALLOWED)}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Relay).serve_forever()


if __name__ == "__main__":
    main()

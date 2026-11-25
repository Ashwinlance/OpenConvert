"""Sessions, optional bearer-token auth, CSRF guard, signed download URLs, rate limiting."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

SESSION_COOKIE = "oc_session"
CSRF_HEADER = "x-openconvert-request"  # custom header: cross-site forms cannot send it, CORS preflight blocks fetch


def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def owner_of(session_id: str) -> str:
    # The DB stores only a hash, so a leaked DB does not leak live session cookies.
    return hashlib.sha256(session_id.encode()).hexdigest()


def token_matches(given: str | None, expected: str) -> bool:
    return given is not None and hmac.compare_digest(given.encode(), expected.encode())


class Signer:
    def __init__(self, key: bytes):
        self.key = key

    def sign(self, file_id: str, expires: int) -> str:
        mac = hmac.new(self.key, f"dl:{file_id}:{expires}".encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(mac).decode().rstrip("=")

    def verify(self, file_id: str, expires: int, sig: str, now: float | None = None) -> bool:
        if (now or time.time()) > expires:
            return False
        return hmac.compare_digest(self.sign(file_id, expires), sig)


class RateLimiter:
    """Sliding one-minute window per key. Configurable; 0 disables. Abuse control, not a quota."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        if self.per_minute <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                return False
            q.append(now)
            return True

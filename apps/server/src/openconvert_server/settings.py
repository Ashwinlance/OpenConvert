"""Server settings. Every value can be overridden with OPENCONVERT_SERVER_<NAME>."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field, fields, replace
from pathlib import Path


def _default_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "OpenConvert" / "server"


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=_default_data_dir)
    static_dir: Path | None = None            # built web UI (apps/web/dist); None = API only
    retention_s: int = 3600                   # uploads + outputs deleted after this (privacy default)
    download_ttl_s: int = 900                 # signed download links expire after 15 min
    max_upload_bytes: int = 8 * 1024**3
    auth_token: str | None = None             # set => every API call needs "Authorization: Bearer <token>"
    uploads_per_minute: int = 300             # per session; 0 = unlimited
    jobs_per_minute: int = 300
    janitor_interval_s: float = 60.0
    secure_cookies: bool = False              # True behind HTTPS
    workers: int = 0                          # 0 = policy.concurrency
    run_workers: bool = True                  # False = API-only (conversions run in separate worker containers)
    database_url: str | None = None           # None = SQLite in data_dir; or postgresql://user:pass@host/db
    allowed_hosts: str = ""                    # comma list; if set, other Host headers are refused (DNS rebinding)
    desktop: bool = False                     # desktop app sidecar (local files, per-launch token)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **overrides) -> "Settings":
        env = os.environ if env is None else env
        base = cls()
        changes = {}
        for f in fields(cls):
            raw = env.get(f"OPENCONVERT_SERVER_{f.name.upper()}")
            if raw is None:
                continue
            cur = getattr(base, f.name)
            if f.name in ("data_dir", "static_dir"):
                changes[f.name] = Path(raw)
            elif isinstance(cur, bool):
                changes[f.name] = raw.lower() in ("1", "true", "yes")
            elif cur is None:
                changes[f.name] = raw
            else:
                changes[f.name] = type(cur)(raw)
        return replace(base, **{**changes, **overrides})


def load_secret(data_dir: Path) -> bytes:
    """Per-installation HMAC key for signed downloads, created once with owner-only permissions."""
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "secret.key"
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(secrets.token_bytes(32))
    return path.read_bytes()

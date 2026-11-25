"""Resource policy: hardware-derived defaults, overridable by the owner. Not a paywall."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, fields, replace


@dataclass(frozen=True)
class Policy:
    max_input_bytes: int = 8 * 1024**3            # 8 GiB per input
    max_output_bytes: int = 16 * 1024**3
    task_timeout_s: float = 3600.0                # wall clock per task
    task_memory_mb: int = 2048                    # per engine process (Job Object / RLIMIT_AS)
    max_image_pixels: int = 250_000_000           # Pillow bomb limit (250 MP); exceeded -> rejected
    archive_max_members: int = 10_000
    archive_max_total_bytes: int = 8 * 1024**3
    archive_max_ratio: float = 100.0              # declared size / compressed size
    concurrency: int = field(default_factory=lambda: max(1, (os.cpu_count() or 2) // 2))

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Policy":
        """OPENCONVERT_<FIELD>=value overrides, e.g. OPENCONVERT_TASK_MEMORY_MB=4096."""
        env = os.environ if env is None else env
        base = cls()
        changes = {}
        for f in fields(cls):
            raw = env.get(f"OPENCONVERT_{f.name.upper()}")
            if raw is not None:
                typ = type(getattr(base, f.name))
                changes[f.name] = typ(raw)
        return replace(base, **changes)

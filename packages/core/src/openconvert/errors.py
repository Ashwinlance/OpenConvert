"""Stable error codes. Codes are API: never rename, only add."""
from __future__ import annotations

UNSUPPORTED_FORMAT = "unsupported_format"      # input bytes are not a format we know
FORMAT_MISMATCH = "format_mismatch"            # detected format not accepted by the requested operation
UNSUPPORTED_PAIR = "unsupported_pair"          # no engine can do in -> out / operation
ENGINE_UNAVAILABLE = "engine_unavailable"
INVALID_OPTIONS = "invalid_options"
INPUT_TOO_LARGE = "input_too_large"
INPUT_CORRUPT = "input_corrupt"
UNSAFE_ARCHIVE = "unsafe_archive"              # traversal, links, bomb ratio, too many members
PASSWORD_REQUIRED = "password_required"
WRONG_PASSWORD = "wrong_password"
ENGINE_TIMEOUT = "engine_timeout"
RESOURCE_LIMIT = "resource_limit"              # memory / output size limit hit
ENGINE_FAILED = "engine_failed"
OUTPUT_INVALID = "output_invalid"              # verification rejected the engine's output
CANCELLED = "cancelled"

RETRYABLE = frozenset({ENGINE_TIMEOUT})


class ConversionError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

"""Validation for the typed JSON-Schema subset used by engine options.

Supported per property: type (integer|number|string|boolean), enum, minimum,
maximum, pattern, default, description. Objects are flat. Unknown keys are
rejected so that no value can slip through to an engine unvalidated.
"""
from __future__ import annotations

import re
from typing import Any

from .errors import INVALID_OPTIONS, ConversionError

_TYPES = {"integer": int, "number": (int, float), "string": str, "boolean": bool}


def _coerce(name: str, spec: dict, value: Any) -> Any:
    t = spec.get("type")
    if isinstance(value, str) and t in ("integer", "number", "boolean"):
        try:
            if t == "integer":
                value = int(value)
            elif t == "number":
                value = float(value)
            else:
                low = value.lower()
                if low not in ("true", "false", "1", "0", "yes", "no"):
                    raise ValueError
                value = low in ("true", "1", "yes")
        except ValueError:
            raise ConversionError(INVALID_OPTIONS, f"{name}: expected {t}, got {value!r}") from None
    if t:
        ok = isinstance(value, _TYPES[t]) and not (t in ("integer", "number") and isinstance(value, bool))
        if not ok:
            raise ConversionError(INVALID_OPTIONS, f"{name}: expected {t}, got {type(value).__name__}")
    if "enum" in spec and value not in spec["enum"]:
        raise ConversionError(INVALID_OPTIONS, f"{name}: must be one of {spec['enum']}")
    if "minimum" in spec and value < spec["minimum"]:
        raise ConversionError(INVALID_OPTIONS, f"{name}: must be >= {spec['minimum']}")
    if "maximum" in spec and value > spec["maximum"]:
        raise ConversionError(INVALID_OPTIONS, f"{name}: must be <= {spec['maximum']}")
    if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
        raise ConversionError(INVALID_OPTIONS, f"{name}: invalid format")
    return value


def validate(schema: dict, values: dict[str, Any] | None) -> dict[str, Any]:
    """Return a complete, validated options dict (defaults filled in)."""
    props: dict = schema.get("properties", {})
    values = dict(values or {})
    unknown = set(values) - set(props)
    if unknown:
        raise ConversionError(INVALID_OPTIONS, f"unknown option(s): {', '.join(sorted(unknown))}")
    out: dict[str, Any] = {}
    for name, spec in props.items():
        if name in values and values[name] is not None:
            out[name] = _coerce(name, spec, values[name])
        elif name in schema.get("required", []):
            raise ConversionError(INVALID_OPTIONS, f"{name}: required")
        elif "default" in spec:
            out[name] = spec["default"]
    return out


def schema(**props: dict) -> dict:
    return {"type": "object", "properties": props, "additionalProperties": False}

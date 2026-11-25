"""Capability registry built from the engines that actually work on this host.

A capability is listed only if its engine's probe() passed, so the catalogue never
advertises something the machine cannot do (ADR-005).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import errors as E
from .engines import default_adapters
from .engines.base import Adapter, Capability, EngineInfo
from .errors import ConversionError


@dataclass
class Registry:
    adapters: dict[str, Adapter] = field(default_factory=dict)
    engines: dict[str, EngineInfo] = field(default_factory=dict)
    capabilities: list[Capability] = field(default_factory=list)

    @classmethod
    def build(cls, adapters: list[Adapter] | None = None) -> "Registry":
        reg = cls()
        for ad in adapters if adapters is not None else default_adapters():
            info = ad.probe()
            reg.adapters[ad.id] = ad
            reg.engines[ad.id] = info
            if info.available:
                reg.capabilities.extend(ad.capabilities(info))
        return reg

    def operations(self) -> list[str]:
        return sorted({c.operation for c in self.capabilities})

    def targets(self, fmt: str) -> dict[str, list[str]]:
        """{operation: [targets]} available for an input format."""
        out: dict[str, list[str]] = {}
        for c in self.capabilities:
            if c.accepts(fmt):
                outs = [fmt if t == "same" else t for t in c.outputs]
                out.setdefault(c.operation, [])
                out[c.operation] += [t for t in outs if t not in out[c.operation]]
        return out

    def find(self, operation: str, input_formats: list[str], target: str | None) -> tuple[Capability, str]:
        """Return (capability, resolved target). Raise a precise error otherwise."""
        cands = [c for c in self.capabilities if c.operation == operation]
        if not cands:
            missing = [f"{i.id}: {i.reason}" for i in self.engines.values() if not i.available]
            hint = f"; unavailable engines: {'; '.join(missing)}" if missing else ""
            raise ConversionError(E.UNSUPPORTED_PAIR, f"operation {operation!r} is not available on this host "
                                                      f"(available: {', '.join(self.operations())}){hint}")
        multi = len(input_formats) > 1
        for c in cands:
            if multi and not c.multi_input:
                continue
            if not all(c.accepts(f) for f in input_formats):
                continue
            if len(input_formats) < c.min_inputs:
                continue
            if c.outputs == ("same",):
                if target in (None, input_formats[0]):
                    return c, input_formats[0]
                continue
            if target is None and len(c.outputs) == 1:
                return c, c.outputs[0]
            if target in c.outputs:
                return c, target
        accepted = sorted({f for c in cands for f in c.inputs})
        if not any(c.accepts(f) for c in cands for f in input_formats):
            raise ConversionError(E.FORMAT_MISMATCH, f"{operation} does not accept {', '.join(input_formats)} "
                                                     f"(accepts: {', '.join(accepted)})")
        if multi and not any(c.multi_input for c in cands):
            raise ConversionError(E.INVALID_OPTIONS, f"{operation} takes one file at a time; "
                                                     f"submit files as separate tasks")
        mins = [c.min_inputs for c in cands if c.multi_input]
        if mins and len(input_formats) < min(mins):
            raise ConversionError(E.INVALID_OPTIONS, f"{operation} needs at least {min(mins)} files")
        possible = self.targets(input_formats[0]).get(operation, [])
        raise ConversionError(E.UNSUPPORTED_PAIR, f"cannot {operation} {input_formats[0]} to {target} "
                                                  f"(possible: {', '.join(possible) or 'none'})")

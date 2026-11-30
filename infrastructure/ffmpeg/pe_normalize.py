"""Make a Windows PE binary reproducible: `python3 pe_normalize.py ffmpeg.exe`.

`strip` writes the current time into the PE header's TimeDateStamp, so two otherwise identical
builds differ in that field and in the header CheckSum that depends on it (verified: 4 bytes in
the M5 builds). This sets TimeDateStamp to 0 (what `ld --no-insert-timestamp` produces) and
recomputes CheckSum with the algorithm from the Microsoft PE/COFF specification. No code or
data is changed.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path


def pe_checksum(data: bytes, checksum_offset: int) -> int:
    total = 0
    padded = data + (b"\0" if len(data) % 2 else b"")
    for i in range(0, len(padded), 2):
        if i == checksum_offset or i == checksum_offset + 2:
            continue  # the CheckSum field itself counts as zero
        total += padded[i] | (padded[i + 1] << 8)
        total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return (total + len(data)) & 0xFFFFFFFF


def normalize(path: Path) -> tuple[int, int]:
    data = bytearray(path.read_bytes())
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit(f"{path}: not a PE file")
    old = struct.unpack_from("<I", data, pe + 8)[0]
    struct.pack_into("<I", data, pe + 8, 0)                    # COFF TimeDateStamp
    checksum_offset = pe + 24 + 64                             # OptionalHeader.CheckSum (PE32 and PE32+)
    struct.pack_into("<I", data, checksum_offset, 0)
    struct.pack_into("<I", data, checksum_offset, pe_checksum(bytes(data), checksum_offset))
    path.write_bytes(bytes(data))
    return old, struct.unpack_from("<I", data, checksum_offset)[0]


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        old, csum = normalize(Path(arg))
        print(f"{arg}: TimeDateStamp {old} -> 0, CheckSum 0x{csum:08x}")

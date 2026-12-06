"""Builds tiny PNGs with an embedded `railsight:fixture` chunk (the API has no Pillow)."""

import json
import struct
import zlib


def _chunk(ctype: bytes, body: bytes) -> bytes:
    return (
        struct.pack(">I", len(body))
        + ctype
        + body
        + struct.pack(">I", zlib.crc32(ctype + body) & 0xFFFFFFFF)
    )


def png(fixture: dict | None = None, *, compressed: bool = False) -> bytes:
    out = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    if fixture is not None:
        text = json.dumps(fixture).encode("latin-1")
        if compressed:
            out += _chunk(b"zTXt", b"railsight:fixture\x00\x00" + zlib.compress(text))
        else:
            out += _chunk(b"tEXt", b"railsight:fixture\x00" + text)
    return out + _chunk(b"IDAT", zlib.compress(b"\x00\x00")) + _chunk(b"IEND", b"")


def fixture(*findings: dict, quality_ok: bool = True) -> dict:
    return {
        "schema_version": "1",
        "quality_ok": quality_ok,
        "quality": 0.9,
        "findings": list(findings),
    }


def finding(component: str, defect_type: str, severity: int, x: float = 0.4) -> dict:
    return {
        "component": component,
        "defect_type": defect_type,
        "geometry": {"type": "bbox", "x": x, "y": 0.5, "w": 0.08, "h": 0.06},
        "confidence": 0.93,
        "severity": severity,
    }

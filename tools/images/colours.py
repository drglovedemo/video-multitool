"""The colours of an HEIC or AVIF that says them by number only, without a colour profile. No Qt.

Other formats need a profile for that: without it, a photo in the wide colours of a phone would look dull.
"""
from __future__ import annotations

import re
import struct
from functools import cache
from pathlib import Path

SUFFIXES = ('.heic', '.heif', '.avif')
_HEAD = 1 << 20                     # bytes; the numbers stand in the list at the beginning of the file
_STATED = re.compile(rb'colrnclx(..)(..)', re.DOTALL)
_HDR = (16, 18)                     # the curves of HDR pictures, PQ and HLG
# number -> (name, red, green and blue as the colour profiles of the whole world count them: XYZ for a D50 white)
_WIDE = {12: ('Display P3', (0.51512, 0.24120, -0.00105), (0.29198, 0.69225, 0.04189), (0.15710, 0.06657, 0.78407)),
         9: ('BT.2020 colours', (0.67348, 0.27904, -0.00194), (0.16566, 0.67534, 0.02998), (0.12505, 0.04561, 0.79686))}
_WHITE = (0.96420, 1.0, 0.82491)
_SRGB_CURVE = (2.4, 1 / 1.055, 0.055 / 1.055, 1 / 12.92, 0.04045)


def _fixed(*values: float) -> bytes:
    return b''.join(struct.pack('>i', round(value * 65536)) for value in values)


@cache
def profile(primaries: int) -> bytes | None:
    """A small colour profile for these colours; None for the usual ones."""
    if primaries not in _WIDE:
        return None
    name, red, green, blue = _WIDE[primaries]

    def text(words: str) -> bytes:
        raw = words.encode('utf-16-be')
        return b'mluc' + struct.pack('>III', 0, 1, 12) + b'enUS' + struct.pack('>II', len(raw), 28) + raw
    curve = b'para' + struct.pack('>IHH', 0, 3, 0) + _fixed(*_SRGB_CURVE)
    parts = [(b'desc', text(name)), (b'cprt', text('No copyright, use freely')), (b'wtpt', b'XYZ \0\0\0\0' + _fixed(*_WHITE)),
             *((tag, b'XYZ \0\0\0\0' + _fixed(*value)) for tag, value in ((b'rXYZ', red), (b'gXYZ', green), (b'bXYZ', blue))),
             *((tag, curve) for tag in (b'rTRC', b'gTRC', b'bTRC'))]
    table, content, start = b'', b'', 132 + 12 * len(parts)
    for tag, body in parts:
        table += tag + struct.pack('>II', start + len(content), len(body))
        content += body + bytes(-len(body) % 4)
    head = struct.pack('>4s4sI4s4s4s12s4s4sIIIQI', b'\0\0\0\0', b'\0\0\0\0', 0x04300000, b'mntr', b'RGB ', b'XYZ ', struct.pack('>6H', 2024, 1, 1, 0, 0, 0),
                       b'acsp', b'\0\0\0\0', 0, 0, 0, 0, 0) + _fixed(*_WHITE) + bytes(48)
    whole = head + struct.pack('>I', len(parts)) + table + content
    return struct.pack('>I', len(whole)) + whole[4:]


def stated(path: Path) -> tuple[bytes | None, bool]:
    """(a profile for the colours the file states by number, whether it was made for HDR screens)."""
    if path.suffix.lower() not in SUFFIXES:
        return None, False
    with path.open('rb') as file:
        found = _STATED.search(file.read(_HEAD))
    if found is None:
        return None, False
    primaries, curve = (int.from_bytes(value, 'big') for value in found.groups())
    return profile(primaries), curve in _HDR

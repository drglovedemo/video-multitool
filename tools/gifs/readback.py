"""Reading a finished GIF or WebP back from its own bytes: size, pictures, their times. No Qt, nothing decoded.

ffmpeg cannot read an animated WebP at all, and only the file itself says for certain what each picture's time is.
``ValueError``: the file is cut off or is not one.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Animation:
    width: int
    height: int
    frames: int             # 1 for a still picture
    seconds: float          # 0 for a still picture
    loops: int | None       # how often it plays; 0: for ever; None: once (a GIF without a loop mark) or a still


def read(path) -> Animation:
    data = Path(path).read_bytes()
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return _gif(data)
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return _webp(data)
    raise ValueError('neither a GIF nor a WebP')


def _need(data: bytes, end: int):
    if end > len(data):
        raise ValueError('cut off')


def _gif(data: bytes) -> Animation:
    _need(data, 13)
    width, height = struct.unpack('<HH', data[6:10])
    at = 13 + _table(data[10])
    frames, hundredths, loops = 0, 0, None
    while True:
        _need(data, at + 1)
        block = data[at]
        if block == 0x3B:                       # the end
            break
        if block == 0x21:                       # an extension
            _need(data, at + 3)
            label, size = data[at + 1], data[at + 2]
            first = data[at + 3:at + 3 + size]
            _need(data, at + 3 + size)
            if label == 0xF9 and size >= 4:
                hundredths += struct.unpack('<H', first[1:3])[0]
            at += 2
            if label == 0xFF and first == b'NETSCAPE2.0':
                inner = at + 1 + size
                _need(data, inner + 4)
                loops = struct.unpack('<H', data[inner + 2:inner + 4])[0]
            at = _skip(data, at)
        elif block == 0x2C:                     # a picture
            _need(data, at + 10)
            at += 10 + _table(data[at + 9]) + 1
            at = _skip(data, at)
            frames += 1
        else:
            raise ValueError('not a GIF block')
    if not frames:
        raise ValueError('no picture')
    return Animation(width, height, frames, hundredths / 100 if frames > 1 else 0.0, loops)


def _table(flags: int) -> int:
    return 3 * (2 << (flags & 7)) if flags & 0x80 else 0


def _skip(data: bytes, at: int) -> int:
    """Past a chain of sub-blocks, each led by its length, ended by a 0."""
    while True:
        _need(data, at + 1)
        size = data[at]
        at += size + 1
        if not size:
            return at


def _webp(data: bytes) -> Animation:
    total = struct.unpack('<I', data[4:8])[0] + 8
    _need(data, total)
    at, width, height, loops, times = 12, 0, 0, None, []
    while at + 8 <= total:
        tag, size = data[at:at + 4], struct.unpack('<I', data[at + 4:at + 8])[0]
        body = data[at + 8:at + 8 + size]
        _need(data, at + 8 + size)
        if tag == b'VP8X':
            width = int.from_bytes(body[4:7], 'little') + 1
            height = int.from_bytes(body[7:10], 'little') + 1
        elif tag == b'ANIM':
            loops = struct.unpack('<H', body[4:6])[0]
        elif tag == b'ANMF':
            times.append(int.from_bytes(body[12:15], 'little'))
        elif tag == b'VP8 ' and not width:          # a still picture: the key frame's own header
            width, height = (number & 0x3FFF for number in struct.unpack('<HH', body[6:10]))
        elif tag == b'VP8L' and not width:
            bits = int.from_bytes(body[1:5], 'little')
            width, height = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        at += 8 + size + (size & 1)
    if not width or not height:
        raise ValueError('no picture')
    return Animation(width, height, len(times) or 1, sum(times) / 1000, loops)

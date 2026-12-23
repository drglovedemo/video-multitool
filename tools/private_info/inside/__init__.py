"""A look through a file's own structure, for what ffprobe does not report. No Qt.

"Nothing found" may only be said of a file whose every part is either known or listed. ``look`` adds what it finds to
the findings and says whether it could look at the whole file. It reads only, through a map of the file, so a large
file or a nonsense size fills no memory.
"""
from __future__ import annotations

import mmap
import struct
from pathlib import Path

from . import audio, matroska, mp4, ogg, riff
from .notes import Notes

MP4_FIRST = (b'ftyp', b'moov', b'mdat', b'wide', b'free', b'skip', b'pnot')
_ODD = (struct.error, IndexError, ValueError, OverflowError, KeyError, UnicodeError, RecursionError)


def _walker(data):
    head = bytes(data[:12])
    if head[4:8] in MP4_FIRST:
        return mp4.walk
    if head[:4] == b'\x1aE\xdf\xa3':
        return matroska.walk
    if (head[:4], head[8:]) in ((b'RIFF', b'AVI '), (b'RIFF', b'WAVE'), (b'FORM', b'AIFF'), (b'FORM', b'AIFC')):
        return riff.walk
    if head[:4] == b'OggS':
        return ogg.walk
    if head[:4] == b'fLaC' or head[:3] == b'ID3' or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return audio.walk
    return None


def look(path: Path, findings: list, cancel=None) -> bool:
    """Add what the file's structure tells. False: this kind of file, or this file, cannot be looked at fully."""
    notes = Notes(findings, cancel)
    with path.open('rb') as handle:
        if not path.stat().st_size:
            return False
        with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
            walk = _walker(data)
            if walk is None:
                return False
            try:
                walk(data, notes)
            except _ODD:                        # built in a way nobody foresaw: it was not all looked at
                notes.full = False
    return notes.full

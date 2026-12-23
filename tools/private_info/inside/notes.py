"""What a walk through a file writes down, and what the walks share: blocks of XMP, zeros, names of parts. No Qt."""
from __future__ import annotations

import re

from .. import tags, texts
from ..findings import add

MOST_FINDINGS = 200
MOST_TEXT = 1 << 20             # bytes of one block of text that are read
STEP = 1 << 20

_XMP = (
    ('place', r'GPS(?:Latitude|Longitude)\s*(?:=\s*"([^"]+)"|>\s*([^<]+?)\s*<)'),
    ('device', r'tiff:(?:Make|Model)\s*(?:=\s*"([^"]+)"|>\s*([^<]+?)\s*<)'),
    ('serial', r'(?:Body|Lens)?SerialNumber\s*(?:=\s*"([^"]+)"|>\s*([^<]+?)\s*<)'),
    ('date', r'(?:CreateDate|ModifyDate|DateTimeOriginal)\s*(?:=\s*"([^"]+)"|>\s*([^<]+?)\s*<)'),
)
_LISTS = (('name', r'dc:creator'), ('text', r'dc:title|dc:description|dc:subject'))
_PATH = re.compile(r'(?:\b[A-Za-z]:\\|\\\\[^\\/<>"\s]+\\|/Users/|/home/)[^<>"\r\n\x00]{1,180}')


def name_of(kind) -> str:
    """The name of a part of a file, readable whatever bytes it has."""
    raw = bytes(kind)
    if all(32 <= byte < 127 or byte == 0xA9 for byte in raw):
        return raw.decode('latin-1').strip()
    return f'0x{raw.hex().upper()}'


def zeros(data, start: int, end: int) -> bool:
    while start < end:
        piece = data[start:min(end, start + STEP)]
        if piece.count(0) != len(piece):
            return False
        start += STEP
    return True


def words(raw: bytes, coding: str = 'utf-8') -> str:
    return raw[:4000].decode(coding, 'replace').strip('\x00 \r\n\t')


class Notes:
    def __init__(self, findings: list, cancel=None):
        self.findings = findings
        self.cancel = cancel
        self.full = True                # until something cannot be looked at
        self.steps = 0

    def step(self):
        """Once for each part of a file, so a long walk can be stopped."""
        self.steps += 1
        if not self.steps % 4096 and self.cancel is not None:
            self.cancel.check()

    def add(self, kind: str, says, raw: str = ''):
        if len(self.findings) < MOST_FINDINGS:
            add(self.findings, kind, says, raw[:200])

    def tag(self, key: str, value):
        if len(self.findings) < MOST_FINDINGS:
            tags.tag(self.findings, key, str(value)[:200])

    def unread(self, where: str):
        self.add('other', texts.UNREAD.format(where=where or texts.END_OF_FILE))

    def xmp(self, raw: bytes, where: str):
        """A block of details as editing programs write it: what is recognised is named."""
        self.add('other', texts.BLOCK_DETAILS)
        if len(raw) > MOST_TEXT:
            self.unread(where)
        text = raw[:MOST_TEXT].decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8', 'replace')
        for kind, pattern in _XMP:
            for found in re.finditer(pattern, text):
                value = (found[1] or found[2] or '').strip()
                self.add(kind, value, value)
        for kind, names in _LISTS:
            for block in re.finditer(rf'<(?:{names})\b.{{0,4000}}?</(?:{names})>', text, re.DOTALL):
                for found in re.finditer(r'<rdf:li[^>]*>([^<]+)</rdf:li>', block[0]):
                    self.add(kind, found[1], found[1].strip())
        for found in _PATH.finditer(text):
            self.add('path', found[0], found[0].strip())

"""The details of a video that this app can edit, whatever kind of file keeps them."""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass

from .. import words
from ..errors import MultitoolError
from . import texts

FIELDS = ('title', 'year', 'show', 'season', 'episode', 'cover')
NUMBERS = ('season', 'episode')
MOST_LETTERS = 1000
MOST_COVER = 20_000_000


class BadDetail(MultitoolError):
    """A value that cannot be a title, a year... ``field``: which one."""

    def __init__(self, message: str, field: str = ''):
        super().__init__(message)
        self.field = field


def given(value) -> bool:
    """Season 0 is a value; an empty text is not."""
    return value is not None and value != ''


@dataclass(frozen=True)
class Cover:
    data: bytes
    kind: str           # 'jpeg', 'png'

    @classmethod
    def of(cls, data: bytes) -> Cover | None:
        """The picture, if these bytes are a JPG or PNG."""
        if data[:3] == b'\xff\xd8\xff':
            return cls(data, 'jpeg')
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return cls(data, 'png')
        return None

    def __repr__(self):
        return f'Cover({self.kind}, {len(self.data)} bytes)'

    @property
    def size(self) -> tuple[int, int] | None:
        """Width and height as the picture states them."""
        if self.kind == 'png':
            return struct.unpack_from('>II', self.data, 16) if len(self.data) >= 24 else None
        at = 2
        while at + 9 <= len(self.data) and self.data[at] == 0xFF:
            mark = self.data[at + 1]
            if mark == 0xFF:
                at += 1
            elif 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack_from('>HH', self.data, at + 5)
                return width, height
            else:
                at += 2 + struct.unpack_from('>H', self.data, at + 2)[0]
        return None


@dataclass(frozen=True)
class Details:
    title: str = ''
    year: str = ''          # as the file has it: "2024", sometimes a whole date
    show: str = ''
    season: int | None = None
    episode: int | None = None
    cover: Cover | None = None

    def with_changes(self, changes: dict) -> Details:
        now = {name: changes.get(name, getattr(self, name)) for name in FIELDS}
        return Details(**{name: value for name, value in now.items() if given(value)})


def read_cover(path) -> Cover:
    """A picture file chosen as cover."""
    with open(path, 'rb') as file:
        data = file.read(MOST_COVER + 1)
    if len(data) > MOST_COVER:
        raise BadDetail(texts.COVER_TOO_BIG.format(size=words.size(os.path.getsize(path)), most=words.size(MOST_COVER)), 'cover')
    cover = Cover.of(data)
    if cover is None or not cover.size or not all(cover.size):
        raise BadDetail(texts.COVER_NOT_PICTURE, 'cover')
    return cover


def checked(changes: dict) -> dict:
    """The changes with every value in the form it is stored in (None: take it out), or BadDetail."""
    clean = {}
    for name, value in changes.items():
        if name not in FIELDS:
            raise ValueError(name)
        if name == 'cover':
            clean[name] = value
            continue
        text = ' '.join(''.join(letter if letter.isprintable() else ' ' for letter in str('' if value is None else value)).split())
        if not text:
            clean[name] = None
        elif name in NUMBERS:
            if not (text.isascii() and text.isdigit() and len(text) <= 9 and int(text) <= 9999):
                raise BadDetail(texts.BAD_NUMBER, name)
            clean[name] = int(text)
        elif name == 'year':
            if not (text.isascii() and text.isdigit() and len(text) == 4 and int(text) >= 1000):
                raise BadDetail(texts.BAD_YEAR, name)
            clean[name] = text
        else:
            clean[name] = text[:MOST_LETTERS].strip()
    return clean

"""The details inside a video file: title, year, show, season, episode and cover. No Qt.

``read`` finds them, ``write`` makes a new file that differs from the old one in nothing else, ``stores`` says which ones a
file can hold. Contract: docs/contracts/tags.md. Whether a new file may take an original's place is not decided here but by
``core.proof``.
"""
from __future__ import annotations

import os
import struct
from contextlib import contextmanager
from pathlib import Path

from ..errors import MultitoolError
from . import avi, matroska, mp4, texts
from .model import FIELDS, NUMBERS, BadDetail, Cover, Details, checked, given
from .pictures import cover_of, read_cover
from .pieces import Unusual, assemble

__all__ = ['FIELDS', 'NUMBERS', 'BadDetail', 'CannotHold', 'Cover', 'Details', 'Unusual', 'checked', 'check_kind', 'cover_of', 'cover_pictures', 'family', 'from_clip',
           'given', 'read', 'read_cover', 'stores', 'stores_by_name', 'write']

# What each kind of file can hold, by what is in the file and not by its name.
_HOLDS = {'mp4': frozenset(FIELDS), 'mkv': frozenset(FIELDS), 'webm': frozenset(FIELDS) - {'cover'},
          'mov': frozenset(('title', 'year')), 'avi': frozenset(('title', 'year')), '': frozenset()}
_ENDINGS = {'.mp4': 'mp4', '.m4v': 'mp4', '.f4v': 'mp4', '.3gp': 'mp4', '.3g2': 'mp4', '.mov': 'mov', '.qt': 'mov', '.mkv': 'mkv', '.mk3d': 'mkv',
            '.webm': 'webm', '.avi': 'avi', '.divx': 'avi'}
_EDITORS = {'mp4': mp4, 'mov': mp4, 'mkv': matroska, 'webm': matroska, 'avi': avi}
_FIRST_BOXES = (b'ftyp', b'moov', b'mdat', b'wide', b'free', b'skip', b'pnot')


class CannotHold(MultitoolError):
    """This kind of file has no place for these details."""


def family(path) -> str:
    """'mp4', 'mov', 'mkv', 'webm', 'avi', or '' for files this app writes no details into (TS, WMV, FLV, MPG...)."""
    with open(path, 'rb') as file:
        head = file.read(64)
        if head[4:8] in _FIRST_BOXES:
            return 'mov' if mp4.quicktime(file) else 'mp4'
    if head[:4] == b'\x1a\x45\xdf\xa3':
        return 'webm' if b'webm' in head else 'mkv'
    if head[:4] == b'RIFF' and head[8:12] == b'AVI ':
        return 'avi'
    return ''


@contextmanager
def _well_built():
    """A damaged file that leads the reading astray is ``Unusual``, like one that is only built in another way."""
    try:
        yield
    except (struct.error, LookupError, ValueError, RecursionError, OverflowError) as error:
        raise Unusual(f'damaged: {type(error).__name__}') from error


def stores(family_or_path) -> frozenset[str]:
    """The details a file can hold (names from ``FIELDS``)."""
    return _HOLDS[family_or_path if family_or_path in _HOLDS else family(family_or_path)]


def stores_by_name(path) -> frozenset[str]:
    """The same without looking into the file, from its ending: for a list of thousands. Saving looks into it."""
    return _HOLDS[_ENDINGS.get(os.path.splitext(path)[1].lower(), '')]


def read(path) -> Details:
    """The details in a file, read by this app itself. A file it cannot read this way (``Unusual``) says so."""
    kind = family(path)
    if not kind:
        return Details()
    with open(path, 'rb') as file, _well_built():
        return _EDITORS[kind].read(file, os.fstat(file.fileno()).st_size)


# ffprobe's names for the same details: a second opinion, and the only one for the kinds of files not written here.
ALSO = {'title': ('title', 'com.apple.quicktime.title'),
         'year': ('date_released', 'date', 'year', 'com.apple.quicktime.year'),
         'show': ('show', 'collection/title'), 'season': ('season_number', 'season/part_number'),
         'episode': ('episode_sort', 'episode/part_number')}


def from_clip(clip) -> Details:
    """The details as ffprobe read them (``core.media.Clip``), without the cover's picture."""
    tags, found = {str(key).lower(): str(value).strip() for key, value in clip.tags.items()}, {}
    for field, names in ALSO.items():
        text = next((tags[name] for name in names if tags.get(name)), '')
        if field in NUMBERS:
            found[field] = int(text) if text.isascii() and text.isdigit() and len(text) < 10 else None
        else:
            found[field] = text
    return Details(**found)


def cover_pictures(clip) -> int:
    """How many pictures of the file ``write`` takes out when the cover changes: in MP4 all covers, in MKV those with a cover's name."""
    kind = family(clip.path)
    if 'cover' not in stores(kind):
        return 0
    if kind == 'mp4':
        return len(clip.covers)
    names = [str(value) for stream in clip.info.get('streams', []) if stream['index'] in clip.covers
             for key, value in (stream.get('tags') or {}).items() if key.lower() == 'filename']
    return sum(os.path.splitext(name.lower())[0] in matroska.COVERS for name in names)


def check_kind(path, changes: dict):
    """CannotHold when the file has no place for one of these details (taking one out that is not there is fine)."""
    holds = stores(path)
    if not holds:
        raise CannotHold(texts.NO_PLACE)
    missing = [name for name, value in changes.items() if name not in holds and given(value)]
    if missing:
        raise CannotHold(texts.NOT_THESE.format(fields=', '.join(texts.FIELD_NAMES[name] for name in missing)))


def write(source, target, changes: dict, *, cancel=None, moved=lambda count: None) -> Path:
    """Make the new file ``target`` (in a workspace) from ``source`` with these details changed. ``changes`` as ``checked``
    returns them. ``Unusual`` when the file's build does not allow it; nothing is left behind then."""
    check_kind(source, changes)
    holds, target = stores(source), Path(target)
    changes = {name: value for name, value in changes.items() if name in holds}
    with open(source, 'rb') as file, _well_built():
        size = os.fstat(file.fileno()).st_size
        pieces = _EDITORS[family(source)].plan(file, size, changes)
    with open(source, 'rb') as file:
        assemble(file, target, pieces, cancel=cancel, moved=moved)
    return target

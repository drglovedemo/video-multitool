"""The tags of sound files: ID3 before or after the sound, ID3v1 and APE at its end. No Qt."""
from __future__ import annotations

import re
import struct

from .. import texts
from .notes import Notes, words

_CODINGS = ('latin-1', 'utf-16', 'utf-16-be', 'utf-8')
KEYS = {'TIT2': 'title', 'TIT1': 'title', 'TIT3': 'title', 'TPE1': 'artist', 'TPE2': 'album_artist', 'TPE3': 'performer',
        'TALB': 'album', 'TCOM': 'composer', 'TEXT': 'author', 'TCOP': 'copyright', 'TPUB': 'publisher',
        'TOWN': 'owner', 'TYER': 'date', 'TDRC': 'date', 'TDAT': 'date', 'TIME': 'time', 'TDEN': 'date',
        'TDTG': 'date', 'TDOR': 'date', 'TCON': 'genre', 'TSSE': 'encoder', 'TENC': 'encoded_by', 'TRCK': 'track',
        'TPOS': 'disc'}
_OLD = {'TT2': 'TIT2', 'TP1': 'TPE1', 'TAL': 'TALB', 'TCM': 'TCOM', 'TYE': 'TYER', 'TCO': 'TCON', 'TSS': 'TSSE',
        'TEN': 'TENC', 'TRK': 'TRCK', 'COM': 'COMM', 'PIC': 'APIC', 'GEO': 'GEOB', 'ULT': 'USLT', 'TXX': 'TXXX'}


def _syncsafe(raw: bytes) -> int:
    return sum(byte << shift for byte, shift in zip(raw, (21, 14, 7, 0)))


def id3_length(data, place: int) -> int:
    """How many bytes the ID3 tag at ``place`` takes, or 0."""
    head = bytes(data[place:place + 10])
    if len(head) < 10 or head[:3] != b'ID3' or any(byte & 0x80 for byte in head[6:10]):
        return 0
    return 10 + _syncsafe(head[6:10]) + (10 if head[5] & 0x10 else 0)


def _texts(body: bytes) -> list[str]:
    """The words of a frame that starts with the byte that says how they are written."""
    if not body:
        return []
    coding = _CODINGS[body[0]] if body[0] < 4 else 'latin-1'
    return [one for one in body[1:2000].decode(coding, 'replace').replace('\ufeff', '').split('\0') if one.strip()]


def id3v2(raw: bytes, notes: Notes):
    """One tag, from its "ID3" head on. Every frame is named."""
    total = id3_length(raw, 0)
    if not total or total > len(raw):
        notes.unread('ID3')
        return
    version, flags = raw[3], raw[5]
    body = raw[10:10 + _syncsafe(raw[6:10])]
    if flags & 0x80 and version < 4:
        body = body.replace(b'\xff\x00', b'\xff')
    place = 0
    if flags & 0x40 and version > 2:
        place = _syncsafe(body[:4]) if version == 4 else 4 + int.from_bytes(body[:4], 'big')
    short = version == 2
    head = 6 if short else 10
    while place + head <= len(body) and body[place]:
        name = body[place:place + (3 if short else 4)]
        if not re.fullmatch(rb'[A-Z0-9]+', name):
            break
        length = body[place + 3:place + 6] if short else body[place + 4:place + 8]
        size = _syncsafe(length) if version == 4 else int.from_bytes(length, 'big')
        if size > len(body) - place - head:
            break
        notes.step()
        _frame(name.decode(), body[place + head:place + head + size], notes)
        place += head + size
    if body[place:].strip(b'\0'):
        notes.unread('ID3')


def _frame(name: str, content: bytes, notes: Notes):
    name = _OLD.get(name, name)
    if name == 'TXXX':
        found = _texts(content)
        if len(found) == 1:                         # words without a name, or a name without words: both are words
            notes.tag('comment', found[0])
        elif found:
            notes.tag(found[0], ' '.join(found[1:]))
    elif name.startswith('T'):
        notes.tag(KEYS.get(name, f'ID3 {name}'), ' '.join(_texts(content)))
    elif name.startswith('W'):
        url = words(content)
        notes.add('text', url, url)
    elif name in ('COMM', 'USLT'):
        found = _texts(content[:1] + content[4:])
        notes.tag('comment' if name == 'COMM' else 'lyrics', ' '.join(found))
    elif name == 'APIC':
        notes.add('picture', texts.COVER)
    elif name == 'GEOB':
        parts = re.split(rb'\0+', content[1:600])
        notes.add('file', words(parts[1] if len(parts) > 1 else parts[0]) or 'GEOB')
    elif name == 'PRIV':
        notes.add('other', texts.APP_DATA.format(owner=words(content.split(b'\0')[0][:80])))
    elif name == 'UFID':
        notes.add('serial', words(content.replace(b'\0', b' ')[:80]))
    elif name == 'POPM':
        notes.add('name', words(content.split(b'\0')[0][:80]))
    elif name in ('CHAP', 'CTOC'):
        notes.add('text', texts.CHAPTERS)
    elif content.strip(b'\0'):                    # (a counter that stands at 0 says nothing)
        notes.add('other', f'ID3 {name}')


def id3v1(raw: bytes, notes: Notes):
    for key, start, end in (('title', 3, 33), ('artist', 33, 63), ('album', 63, 93), ('date', 93, 97),
                            ('comment', 97, 127)):
        text = words(raw[start:end].split(b'\0')[0], 'latin-1')
        if text:
            notes.tag(key, text)


def tail(data, start: int, end: int, notes: Notes) -> int:
    """Read the tags at the end of a sound file; returns where the sound ends."""
    while True:
        if end - start >= 128 and data[end - 128:end - 125] == b'TAG':
            id3v1(bytes(data[end - 128:end]), notes)
            end -= 128
        elif end - start >= 32 and data[end - 32:end - 24] == b'APETAGEX':
            size, count, flags = struct.unpack_from('<III', data, end - 20)
            whole = size + (32 if flags & 0x80000000 else 0)
            if size < 32 or whole > end - start or size > 16 << 20:
                notes.unread('APE')
                return end - 32
            _ape(bytes(data[end - size:end - 32]), count, notes)
            end -= whole
        elif end - start >= 20 and data[end - 10:end - 7] == b'3DI':
            size = _syncsafe(bytes(data[end - 4:end])) + 20
            if size > end - start:
                return end
            id3v2(b'ID3' + bytes(data[end - size + 3:end - 10]), notes)
            end -= size
        else:
            return end


def _ape(body: bytes, count: int, notes: Notes):
    place = 0
    for _ in range(min(count, 500)):
        if place + 8 > len(body):
            break
        size, flags = struct.unpack_from('<II', body, place)
        key_end = body.find(b'\0', place + 8)
        if key_end < 0 or size > len(body) - key_end - 1:
            break
        key = words(body[place + 8:key_end][:80])
        if flags & 6:
            notes.unread(f'APE/{key}')
        else:
            notes.tag(key, words(body[key_end + 1:key_end + 1 + size]))
        place = key_end + 1 + size
    if body[place:].strip(b'\0'):
        notes.unread('APE')

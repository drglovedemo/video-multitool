"""Details in AVI files: title and year, in the list "INFO". It is written into the empty room that nearly every AVI file has
before its pictures, so nothing else moves: the places noted in the file stay right."""
from __future__ import annotations

import struct

from .model import Details, given
from .pieces import Span, Unusual, read_at, zeros

_CODES = {'title': b'INAM', 'year': b'ICRD'}
MOST_LIST = 1 << 20


def chunks(file, size: int) -> list[tuple[bytes, int, int, int]]:
    """(kind, start, start of what is in it, end) of the chunks before the pictures; a list's kind is its own name."""
    head = read_at(file, 0, 12)
    if head[:4] != b'RIFF' or head[8:] != b'AVI ':
        raise Unusual('not an AVI')
    found, begin = [], 12
    while begin + 12 <= size:
        kind, length = struct.unpack('<4sI', read_at(file, begin, 8))
        inside = begin + 8
        if kind == b'LIST':
            kind = b'LIST ' + read_at(file, inside, 4)
        if kind == b'LIST movi':
            return [*found, (kind, begin, inside, inside)]
        end = inside + length + (length & 1)
        if end > size:
            raise Unusual('a chunk does not fit')
        found.append((kind, begin, inside, end))
        begin = end
    raise Unusual('no pictures')


def _entries(data: bytes) -> list[tuple[bytes, bytes, bytes]]:
    """(code, value, all of it) of what stands in "INFO"."""
    found, at = [], 0
    while at + 8 <= len(data):
        code, length = struct.unpack_from('<4sI', data, at)
        end = at + 8 + length
        if end > len(data):
            raise Unusual('a detail is cut off')
        found.append((code, data[at + 8:end], data[at:end] + bytes(length & 1)))
        at = end + (length & 1)
    return found


def _region(file, found):
    """The list and the free room beside it, as one stretch: (its start, its end, what is in the list)."""
    def free(chunk):
        return chunk[0] == b'JUNK' and zeros(file, chunk[2], chunk[3])
    lists = [number for number, chunk in enumerate(found) if chunk[0] == b'LIST INFO']
    if len(lists) > 1:
        raise Unusual('two lists of details')
    if lists:
        first = last = lists[0]
        if found[first][3] - found[first][2] > MOST_LIST:
            raise Unusual('a huge list of details')
        listed = read_at(file, found[first][2] + 4, found[first][3] - found[first][2] - 4)
    else:
        rooms = [number for number, chunk in enumerate(found) if free(chunk)]
        if not rooms:
            raise Unusual('no room for details')
        first = last = rooms[-1]
        listed = b''
    while first > 0 and free(found[first - 1]):
        first -= 1
    while last + 1 < len(found) and free(found[last + 1]):
        last += 1
    return found[first][1], found[last][3], listed


def read(file, size: int) -> Details:
    listed = next((chunk for chunk in chunks(file, size) if chunk[0] == b'LIST INFO'), None)
    if listed is None or listed[3] - listed[2] > MOST_LIST:
        return Details()
    found = {}
    for code, value, _all in _entries(read_at(file, listed[2] + 4, listed[3] - listed[2] - 4)):
        for field, known in _CODES.items():
            if code == known:
                raw = value.split(b'\0')[0]
                try:
                    found.setdefault(field, raw.decode('utf-8').strip())
                except UnicodeDecodeError:          # older programs wrote Windows' letters
                    found.setdefault(field, raw.decode('cp1252', 'replace').strip())
    return Details(**found)


def plan(file, size: int, changes: dict) -> list:
    begin, end, listed = _region(file, chunks(file, size))
    codes = {_CODES[name]: value for name, value in changes.items()}
    out = [whole for code, _value, whole in _entries(listed) if code not in codes]
    for code, value in codes.items():
        if given(value):
            raw = value.encode('utf-8') + b'\0'
            out.append(struct.pack('<4sI', code, len(raw)) + raw + bytes(len(raw) & 1))
    body = b'INFO' + b''.join(out) if out else b''
    new = struct.pack('<4sI', b'LIST', len(body)) + body if body else b''
    room = end - begin - len(new)
    if room and room < 8:
        raise Unusual('no room for these details')
    return [Span(0, begin), new, struct.pack('<4sI', b'JUNK', room - 8) + bytes(room - 8) if room else b'', Span(end, size)]

"""Details in MP4 and MOV files. Only the boxes that hold them are rewritten; when that moves the stored picture and sound,
the tables that say where those are move along. Everything else is taken over byte for byte.

MP4 keeps details as Apple's list ("moov/udta/meta/ilst"), MOV as QuickTime's own words ("moov/udta/©nam"), and phones and
cameras also as "moov/meta" with named keys. A detail that stands in several of these is changed in all of them.
"""
from __future__ import annotations

import struct

from .model import Cover, Details, given
from .pieces import Span, Unusual, read_at, zeros

MOST_INDEX = 1 << 30        # bytes of "moov" taken into memory at most
_PARENTS = {b'trak', b'mdia', b'minf', b'stbl'}
_TEXT, _NUMBER, _KINDS = 1, 21, {'jpeg': 13, 'png': 14}
_ITEMS = {'title': b'\xa9nam', 'year': b'\xa9day', 'show': b'tvsh', 'season': b'tvsn', 'episode': b'tves', 'cover': b'covr'}
_WORDS = {'title': b'\xa9nam', 'year': b'\xa9day'}
_KEYS = {'title': (b'com.apple.quicktime.title', b'title'), 'year': (b'com.apple.quicktime.year', b'year', b'date')}
_LIST_HEAD = struct.pack('>I4sII4s4sIIB', 33, b'hdlr', 0, 0, b'mdir', b'appl', 0, 0, 0)
_UNDEFINED, _FIRST_LANGUAGE = 0x55C4, 0x400        # "und"; below: a Macintosh language, written in Mac letters


def boxes(data: bytes, begin: int = 0, end: int | None = None) -> list[tuple[bytes, int, int, int]]:
    """(kind, start, start of what is in it, end) of the boxes that fill this stretch."""
    end, found = len(data) if end is None else end, []
    while begin < end:
        if end - begin < 8:
            if not any(data[begin:end]):            # QuickTime ends some lists with four zeros
                break
            raise Unusual('a box is cut off')
        size, kind = struct.unpack_from('>I4s', data, begin)
        inside = begin + 8
        if size == 1 and end - begin >= 16:
            size, inside = struct.unpack_from('>Q', data, inside)[0], begin + 16
        if size == 0 and not any(data[begin:end]):
            break
        if size < inside - begin or begin + size > end:
            raise Unusual('a box does not fit')
        found.append((kind, begin, inside, begin + size))
        begin += size
    return found


def outer(file, size: int) -> list[tuple[bytes, int, int, int]]:
    """The same for the file itself, without reading what is in the boxes."""
    found, begin = [], 0
    while begin < size:
        if size - begin < 8:
            raise Unusual('something stands after the end')
        head = read_at(file, begin, min(16, size - begin))
        length, kind = struct.unpack_from('>I4s', head)
        inside = begin + 8
        if length == 1 and len(head) == 16:
            length, inside = struct.unpack_from('>Q', head, 8)[0], begin + 16
        elif length == 0:                           # to the end of the file
            length = size - begin
        if length < inside - begin or begin + length > size:
            raise Unusual('a box does not fit')
        found.append((kind, begin, inside, begin + length))
        begin += length
    return found


def _box(kind: bytes, body: bytes) -> bytes:
    if len(body) + 8 >= 1 << 32:
        raise Unusual('a box grows too big')
    return struct.pack('>I4s', len(body) + 8, kind) + body


def _index(file, size: int):
    """The outer boxes and which of them is the one "moov"."""
    around = outer(file, size)
    places = [number for number, box in enumerate(around) if box[0] == b'moov']
    if len(places) != 1:
        raise Unusual('not exactly one index')
    if around[places[0]][3] - around[places[0]][1] > MOST_INDEX:
        raise Unusual('a huge index')
    return around, places[0]


def quicktime(file) -> bool:
    """MOV rather than MP4, by what the file says of itself and not by its name."""
    head = read_at(file, 0, 12)
    return head[4:8] != b'ftyp' or head[8:12] == b'qt  '


# ----- the lists of details -----

def _meta(data: bytes, inside: int, end: int):
    """What a "meta" box holds: (where its boxes begin, its kind: b'mdir', b'mdta' or another, its boxes)."""
    begin = inside if data[inside + 4:inside + 8] == b'hdlr' else inside + 4       # QuickTime's has no version before it
    parts = boxes(data, begin, end)
    head = next((part for part in parts if part[0] == b'hdlr'), None)
    return begin, data[head[2] + 8:head[2] + 12] if head else b'', parts


def _value(data: bytes, inside: int, end: int) -> tuple[int, bytes]:
    """(type, value) of a list item: its first "data" box."""
    for kind, _start, begin, stop in boxes(data, inside, end):
        if kind == b'data' and stop - begin >= 8:
            return struct.unpack_from('>I', data, begin)[0] & 0xFFFFFF, data[begin + 8:stop]
    return 0, b''


def _words(raw: bytes) -> str:
    """One of QuickTime's own texts: length, language, letters."""
    if len(raw) < 4:
        return ''
    length, language = struct.unpack_from('>HH', raw)
    raw = raw[4:4 + length]
    if language < _FIRST_LANGUAGE:
        return raw.decode('mac_roman').strip('\0')
    return raw.decode('utf-16' if raw[:2] in (b'\xfe\xff', b'\xff\xfe') else 'utf-8', 'replace').strip('\0')


def _keys(data: bytes, parts) -> list[bytes]:
    names = []
    for kind, _start, inside, end in parts:
        if kind == b'keys':
            names = [data[begin:stop] for _space, _at, begin, stop in boxes(data, inside + 8, end)]
    return names


def read(file, size: int) -> Details:
    around, place = _index(file, size)
    _kind, start, inside, end = around[place]
    data = read_at(file, inside, end - inside)
    found: dict = {}
    for kind, _start, begin, stop in boxes(data):
        if kind == b'udta':
            for part, _at, first, last in boxes(data, begin, stop):
                if part == b'meta':
                    _read_list(data, first, last, found)
                elif part in _WORDS.values():
                    field = next(name for name, code in _WORDS.items() if code == part)
                    found.setdefault(field, _words(data[first:last]))
        elif kind == b'meta':
            _read_list(data, begin, stop, found)
    return Details(**{name: value for name, value in found.items() if value not in ('', None)})


def _read_list(data, inside, end, found):
    _begin, kind, parts = _meta(data, inside, end)
    listed = next((part for part in parts if part[0] == b'ilst'), None)
    if listed is None:
        return
    keys = _keys(data, parts)
    for item, _start, first, last in boxes(data, listed[2], listed[3]):
        if kind == b'mdir':
            field = next((name for name, code in _ITEMS.items() if code == item), None)
        else:
            number = int.from_bytes(item, 'big')
            key = keys[number - 1] if 0 < number <= len(keys) else b''
            field = next((name for name, names in _KEYS.items() if key in names), None)
        if field is None or field in found:
            continue
        sort, value = _value(data, first, last)
        if field == 'cover':
            found[field] = Cover.of(value)
        elif field in ('season', 'episode'):
            found[field] = int.from_bytes(value, 'big') if 0 < len(value) <= 8 else None
        else:
            found[field] = value.decode('utf-16-be' if sort == 2 else 'utf-8', 'replace').strip('\0')


def _item(field: str, value) -> bytes:
    if field == 'cover':
        sort, raw = _KINDS[value.kind], value.data
    elif field in ('season', 'episode'):
        sort, raw = _NUMBER, struct.pack('>I', value)
    else:
        sort, raw = _TEXT, value.encode('utf-8')
    return _box(_ITEMS[field], _box(b'data', struct.pack('>II', sort, 0) + raw))


def _new_list(data: bytes, begin: int, end: int, changes: dict) -> bytes:
    """What stands in "ilst" afterwards: a changed detail in its old place, a new one at the end."""
    left, out = dict(changes), []
    codes = {code: name for name, code in _ITEMS.items() if name in changes}
    for kind, start, inside, stop in boxes(data, begin, end):
        if kind in codes:
            if given(value := left.pop(codes[kind], None)):
                out.append(_item(codes[kind], value))
        elif kind == b'stik' and changes.get('show'):
            continue
        else:
            out.append(data[start:stop])
    out += [_item(name, value) for name, value in left.items() if given(value)]
    if changes.get('show'):                         # "this is a TV show": how Apple's programs sort it
        out.append(_box(b'stik', _box(b'data', struct.pack('>II', _NUMBER, 0) + b'\x0a')))
    return b''.join(out)


def _new_named(data: bytes, parts, begin: int, end: int, changes: dict) -> bytes:
    """A "meta" with named keys: a changed detail that stands in it gets its new value there."""
    keys, out = _keys(data, parts), []
    for kind, start, inside, stop in parts:
        if kind != b'ilst':
            out.append(data[start:stop])
            continue
        items = []
        for item, first, within, last in boxes(data, inside, stop):
            number = int.from_bytes(item, 'big')
            key = keys[number - 1] if 0 < number <= len(keys) else b''
            field = next((name for name, names in _KEYS.items() if key in names and name in changes), None)
            if field is None:
                items.append(data[first:last])
            elif changes[field]:
                items.append(_box(item, _box(b'data', struct.pack('>II', _TEXT, 0) + changes[field].encode('utf-8'))))
        out.append(_box(b'ilst', b''.join(items)))
    return b''.join(out)


def _new_meta(data: bytes, inside: int, end: int, changes: dict) -> bytes:
    begin, kind, parts = _meta(data, inside, end)
    if kind == b'mdir':
        out = [data[inside:begin]]
        listed = False
        for part, start, first, last in parts:
            if part == b'ilst':
                if listed:
                    raise Unusual('two lists of details')
                listed = True
                out.append(_box(b'ilst', _new_list(data, first, last, changes)))
            else:
                out.append(data[start:last])
        if not listed:
            out.append(_box(b'ilst', _new_list(data, 0, 0, changes)))
        return _box(b'meta', b''.join(out))
    return _box(b'meta', data[inside:begin] + _new_named(data, parts, begin, end, changes))


def _new_details(data: bytes, changes: dict, mov: bool) -> bytes:
    """"moov" with these details changed, everything else as it was."""
    words = {name: value for name, value in changes.items() if name in _WORDS}
    out, seen = [], False
    for kind, start, inside, end in boxes(data):
        if kind == b'udta':
            if seen:
                raise Unusual('two places for details')
            seen = True
            out.append(_new_udta(data, inside, end, changes, words, mov))
        elif kind == b'meta':
            out.append(_new_meta(data, inside, end, words) if _meta(data, inside, end)[1] != b'mdir'
                       else _new_meta(data, inside, end, changes))
        else:
            out.append(data[start:end])
    if not seen and any(map(given, changes.values())):
        out.append(_new_udta(b'', 0, 0, changes, words, mov))
    return b''.join(out)


def _new_udta(data, inside, end, changes, words, mov) -> bytes:
    codes = {_WORDS[name] for name in words}
    out, listed = [], False
    for kind, start, first, last in boxes(data, inside, end):
        if kind == b'meta':
            if listed:
                raise Unusual('two lists of details')
            listed = True
            if not mov and _meta(data, first, last)[1] != b'mdir':
                raise Unusual('the details are kept in another way')
            out.append(_new_meta(data, first, last, changes))
        elif kind not in codes:
            out.append(data[start:last])
    if mov:
        for name, value in words.items():
            if value:
                raw = value.encode('utf-8')
                out.append(_box(_WORDS[name], struct.pack('>HH', len(raw), _UNDEFINED) + raw))
    elif not listed and any(map(given, changes.values())):
        out.append(_box(b'meta', bytes(4) + _LIST_HEAD + _box(b'ilst', _new_list(b'', 0, 0, changes))))
    return _box(b'udta', b''.join(out))


# ----- the whole file -----

def _moved_tables(data: bytes, after: int, by: int, begin=0, end=None) -> bytes:
    """"moov" with every place that lies behind ``after`` moved ``by`` bytes."""
    out = bytearray(data)

    def walk(first, last):
        for kind, _start, inside, stop in boxes(data, first, last):
            if kind in _PARENTS:
                walk(inside, stop)
            elif kind in (b'stco', b'co64'):
                letter, width = ('I', 4) if kind == b'stco' else ('Q', 8)
                count = struct.unpack_from('>I', data, inside + 4)[0]
                if inside + 8 + count * width > stop:
                    raise Unusual('a table is cut off')
                places = struct.unpack_from(f'>{count}{letter}', data, inside + 8)
                moved = [place + by if place >= after else place for place in places]
                if moved and max(moved) >= 1 << (8 * width):
                    raise Unusual('the places no longer fit in their table')
                struct.pack_into(f'>{count}{letter}', out, inside + 8, *moved)
    walk(begin, end)
    return bytes(out)


def plan(file, size: int, changes: dict) -> list:
    """The pieces of the new file. ``changes``: {detail: new value, or None to take it out}."""
    around, place = _index(file, size)
    _kind, start, inside, end = around[place]
    old = read_at(file, inside, end - inside)
    new = _new_details(old, changes, quicktime(file))
    by, rest = 8 + len(new) - (end - start), end
    if end == size:
        return [Span(0, start), _box(b'moov', new)]
    # Free space right behind the index takes up the difference: then nothing else has to move.
    behind = around[place + 1]
    room = behind[3] - behind[1] - by if behind[0] == b'free' and zeros(file, behind[2], behind[3]) else -1
    if by == 0:
        filler = b''
    elif room == 0 or 8 <= room < 1 << 32:
        filler, rest = _box(b'free', bytes(room - 8)) if room else b'', behind[3]
    elif by <= -8:
        filler = _box(b'free', bytes(-by - 8))
    else:
        if any(box[0] in (b'moof', b'mfra', b'sidx') for box in around):
            raise Unusual('in fragments')
        filler, new = b'', _moved_tables(new, end, by)
    return [Span(0, start), _box(b'moov', new), filler, Span(rest, size)]

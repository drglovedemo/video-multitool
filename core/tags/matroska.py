"""Details in MKV and WebM files.

The pictures and the sound ("clusters") stay at the very same place, so the index to them stays right. Only the front, up to the
first cluster, and what follows the last one are laid out anew: the list of contents, the title, the tags, the cover. What no
longer fits in the front goes behind the last cluster, as other programs do.

Written the way the format's own rules say (COLLECTION, SEASON and EPISODE tags) and also as the plain tags that programs
built on ffmpeg read and write (SHOW, SEASON_NUMBER, EPISODE_SORT, DATE), so both kinds see the same.
"""
from __future__ import annotations

import os
import zlib

from .model import Cover, Details, given
from .pieces import Span, Unusual, read_at

HEAD, SEGMENT, CLUSTER = 0x1A45DFA3, 0x18538067, 0x1F43B675
SEEK_HEAD, SEEK, SEEK_ID, SEEK_PLACE = 0x114D9B74, 0x4DBB, 0x53AB, 0x53AC
INFO, TITLE, TRACKS, CHAPTERS, CUES = 0x1549A966, 0x7BA9, 0x1654AE6B, 0x1043A770, 0x1C53BB6B
ATTACHMENTS, FILE, FILE_NAME, FILE_TYPE, FILE_DATA, FILE_ID = 0x1941A469, 0x61A7, 0x466E, 0x4660, 0x465C, 0x46AE
TAGS, TAG, TARGETS, LEVEL, LEVEL_NAME = 0x1254C367, 0x7373, 0x63C0, 0x68CA, 0x63CA
SIMPLE, NAME, TEXT = 0x67C8, 0x45A3, 0x4487
VOID, CHECKSUM, DOCTYPE = 0xEC, 0xBF, 0x4282
MOST_PART = 1 << 28             # bytes of one part (tags, attached files) taken into memory at most

# The tags of the whole file that hold a detail: (level, name). Level 50 is the film or episode itself, 60 its season, 70 its show.
STANDS_IN = {'title': {(50, 'TITLE')}, 'year': {(50, 'DATE_RELEASED'), (50, 'DATE')},
              'show': {(70, 'TITLE'), (50, 'SHOW')}, 'season': {(60, 'PART_NUMBER'), (50, 'SEASON_NUMBER')},
              'episode': {(50, 'PART_NUMBER'), (50, 'EPISODE_SORT')}, 'cover': set()}
COVERS = ('cover', 'small_cover', 'cover_land', 'small_cover_land')      # the names the format has for covers


def _number_at(data: bytes, at: int, keep_mark: bool) -> tuple[int, int, bool]:
    """(value, bytes used, all bits set: "unknown") of a number that states its own length."""
    if at >= len(data) or not data[at]:
        raise Unusual('not a number')
    width = 9 - data[at].bit_length()
    if at + width > len(data):
        raise Unusual('a number is cut off')
    whole = int.from_bytes(data[at:at + width], 'big')
    value = whole & ((1 << 7 * width) - 1)
    return whole if keep_mark else value, width, value == (1 << 7 * width) - 1


def parts(data: bytes, begin: int = 0, end: int | None = None) -> list[tuple[int, int, int, int]]:
    """(id, start, start of what is in it, end) of the elements that fill this stretch."""
    end, found = len(data) if end is None else end, []
    while begin < end:
        kind, used, _ = _number_at(data, begin, True)
        size, more, unknown = _number_at(data, begin + used, False)
        inside = begin + used + more
        if unknown or used > 4 or inside + size > end:
            raise Unusual('an element does not fit')
        found.append((kind, begin, inside, inside + size))
        begin = inside + size
    return found


def element(kind: int, body: bytes, width: int = 0) -> bytes:
    return kind.to_bytes((kind.bit_length() + 7) // 8, 'big') + _size(len(body), width) + body


def _size(value: int, width: int = 0) -> bytes:
    if not width:
        width = 1
        while value >= (1 << 7 * width) - 1:
            width += 1
    if value >= (1 << 7 * width) - 1:
        raise Unusual('a size does not fit')
    return (value | 1 << 7 * width).to_bytes(width, 'big')


def _whole(value: int) -> bytes:
    return value.to_bytes(max(1, (value.bit_length() + 7) // 8), 'big')


class Layout:
    """Where everything stands in a file: the elements of its one segment, places counted from the segment's start."""

    def __init__(self, file, size: int):
        self.file = file
        head = self._element(0, size)
        if head[0] != HEAD:
            raise Unusual('no head')
        inner = read_at(file, head[2], min(head[3] - head[2], 4096))
        self.doctype = next((inner[a:b].rstrip(b'\0') for kind, _s, a, b in parts(inner) if kind == DOCTYPE), b'matroska')
        segment = self._element(head[3], size)
        if segment[0] != SEGMENT or segment[3] != size:
            raise Unusual('not one segment to the end')
        self.at, self.start, self.end = segment[1], segment[2], size        # its head, what is in it, its end
        self.all, begin = [], self.start
        while begin < size:
            self.all.append(self._element(begin, size))
            if self.all[-1][0] == CHECKSUM:
                raise Unusual('a checksum over everything')
            begin = self.all[-1][3]
        clusters = [number for number, part in enumerate(self.all) if part[0] == CLUSTER]
        if not clusters:
            raise Unusual('no picture or sound')
        self.first, self.last = self.all[clusters[0]][1], self.all[clusters[-1]][3]
        self.front, self.back = self.all[:clusters[0]], self.all[clusters[-1] + 1:]
        self.between = [part for part in self.all[clusters[0]:clusters[-1]] if part[0] != CLUSTER]

    def _element(self, begin: int, limit: int):
        head = read_at(self.file, begin, min(12, limit - begin))
        kind, used, _ = _number_at(head, 0, True)
        size, more, unknown = _number_at(head, used, False)
        inside = begin + used + more
        if unknown:
            raise Unusual('a part does not state its length')
        if used > 4 or inside + size > limit:
            raise Unusual('a part does not fit')
        return kind, begin, inside, inside + size

    def one(self, kind: int):
        """The only element of this kind outside the clusters, or None."""
        found = [part for part in self.front + self.back if part[0] == kind]
        if len(found) > 1 or any(part[0] == kind for part in self.between):
            raise Unusual('a part stands there twice or between the pictures')
        return found[0] if found else None

    def body(self, part) -> bytes:
        if part is None:
            return b''
        if part[3] - part[2] > MOST_PART:
            raise Unusual('a huge part')
        return read_at(self.file, part[2], part[3] - part[2])


# ----- reading -----

def _simple(data: bytes, inside: int, end: int) -> tuple[str, str]:
    name = text = ''
    for kind, _start, begin, stop in parts(data, inside, end):
        if kind == NAME:
            name = data[begin:stop].decode('utf-8', 'replace').rstrip('\0').upper()
        elif kind == TEXT:
            text = data[begin:stop].decode('utf-8', 'replace').rstrip('\0')
    return name, text


def _level(data: bytes, inside: int, end: int) -> int:
    """What a tag speaks of: 50 the film or episode, 60, 70...; 0: a single track, chapter or attached file."""
    level = 50
    for kind, _start, begin, stop in parts(data, inside, end):
        if kind == TARGETS:
            for what, _s, first, last in parts(data, begin, stop):
                value = int.from_bytes(data[first:last], 'big')
                if what == LEVEL:
                    level = value or 50
                elif what not in (LEVEL_NAME, CHECKSUM, VOID) and value:
                    return 0
    return level


def _files(data: bytes) -> list[tuple[int, int, str, str, bytes, bytes]]:
    """(start, end, name, type, picture, id) of the attached files."""
    found = []
    for kind, start, inside, end in parts(data):
        if kind == FILE:
            about = {part[0]: data[part[2]:part[3]] for part in parts(data, inside, end)}
            found.append((start, end, about.get(FILE_NAME, b'').decode('utf-8', 'replace').rstrip('\0'),
                          about.get(FILE_TYPE, b'').decode('ascii', 'replace').rstrip('\0').lower(), about.get(FILE_DATA, b''),
                          about.get(FILE_ID, b'')))
    return found


def _covers(files) -> list:
    """The attached files that are the cover (small and wide ones of it too): the pictures with the names the format has for it."""
    pictures = [file for file in files if file[3].startswith('image/')]
    named = [file for file in pictures if os.path.splitext(file[2].lower())[0] in COVERS]
    named.sort(key=lambda file: COVERS.index(os.path.splitext(file[2].lower())[0]))
    return named


def read(file, size: int) -> Details:
    layout = Layout(file, size)
    info = layout.body(layout.one(INFO))
    found = {}
    title = next((info[a:b].decode('utf-8', 'replace').rstrip('\0') for kind, _s, a, b in parts(info) if kind == TITLE), '')
    if title:
        found['title'] = title
    data, listed = layout.body(layout.one(TAGS)), {}
    for kind, _start, inside, end in parts(data):
        if kind == TAG and (level := _level(data, inside, end)):
            for what, _s, begin, stop in parts(data, inside, end):
                if what == SIMPLE:
                    name, text = _simple(data, begin, stop)
                    listed.setdefault((level, name), text)
    for field, places in STANDS_IN.items():
        for place in sorted(places, key=lambda place: (place[1] not in ('SHOW', 'SEASON_NUMBER', 'EPISODE_SORT', 'DATE_RELEASED'))):
            text = listed.get(place, '').strip()
            if text and field in ('season', 'episode'):
                text = int(text) if text.isascii() and text.isdigit() and len(text) < 10 else ''
            if text != '' and field not in found:
                found[field] = text
    covers = _covers(_files(layout.body(layout.one(ATTACHMENTS))))
    if covers:
        found['cover'] = Cover.of(covers[0][4])
    return Details(**found)


# ----- writing -----

def _with_checksum(kind: int, had: bool, body: bytes) -> bytes:
    if had:
        body = element(CHECKSUM, zlib.crc32(body).to_bytes(4, 'little')) + body
    return element(kind, body)


def _kept(data: bytes) -> tuple[bool, list]:
    """Whether a checksum came first, and the parts without it and without empty room."""
    found = parts(data)
    return any(part[0] == CHECKSUM for part in found), [part for part in found if part[0] not in (CHECKSUM, VOID)]


def _new_info(data: bytes, title) -> bytes:
    had, found = _kept(data)
    out, new = [], element(TITLE, title.encode('utf-8')) if given(title) else b''
    for kind, start, _inside, end in found:
        out.append(new if kind == TITLE else data[start:end])
        if kind == TITLE:
            new = b''
    return _with_checksum(INFO, had, b''.join(out) + new)


def _tag(level: int, level_name: str, values) -> bytes:
    target = element(LEVEL, _whole(level)) + element(LEVEL_NAME, level_name.encode()) if level_name else b''
    return element(TAG, element(TARGETS, target) + b''.join(
        element(SIMPLE, element(NAME, name.encode()) + element(TEXT, str(value).encode('utf-8'))) for name, value in values))


# What an ordinary tag consists of: name, text, language, "default". Anything else would be lost unseen.
_ORDINARY = {NAME, TEXT, 0x447A, 0x447B, 0x4484, CHECKSUM, VOID}


def _new_tags(data: bytes, changes: dict) -> bytes:
    """All tags, without the ones that held a changed detail, and with its new value. b'' when nothing is left."""
    away = set().union(*(STANDS_IN[name] for name in changes))
    had, found = _kept(data)
    out, title_was_tag, values = [], False, {}
    for kind, start, inside, end in found:
        level = _level(data, inside, end) if kind == TAG else 0
        if not level:
            out.append(data[start:end])
            continue
        kept, dropped, said = [], False, False
        for what, begin, first, last in parts(data, inside, end):
            if what == SIMPLE and (level, _simple(data, first, last)[0]) in away:
                dropped = True
                name, text = _simple(data, first, last)
                if any(part[0] not in _ORDINARY for part in parts(data, first, last)) or values.setdefault((level, name), text) != text:
                    raise Unusual('more in a tag than its text')
                title_was_tag |= level == 50 and _simple(data, first, last)[0] == 'TITLE'
                continue
            if what not in (CHECKSUM, VOID):
                kept.append(data[begin:last])
                said |= what == SIMPLE
        if not dropped:
            out.append(data[start:end])
        elif said:
            out.append(element(TAG, b''.join(kept)))
    value = {name: new for name, new in changes.items() if given(new)}
    if 'show' in value:
        out.append(_tag(70, 'COLLECTION', [('TITLE', value['show'])]))
    if 'season' in value:
        out.append(_tag(60, 'SEASON', [('PART_NUMBER', value['season'])]))
    if 'episode' in value:
        out.append(_tag(50, 'EPISODE', [('PART_NUMBER', value['episode'])]))
    plain = [('TITLE', value['title'])] if title_was_tag and 'title' in value else []
    plain += [(tag, value[name]) for name, tag in (('year', 'DATE_RELEASED'), ('year', 'DATE'), ('show', 'SHOW'),
                                                   ('season', 'SEASON_NUMBER'), ('episode', 'EPISODE_SORT')) if name in value]
    if plain:
        out.append(_tag(0, '', plain))
    return _with_checksum(TAGS, had, b''.join(out)) if out else b''


def _new_files(data: bytes, cover: Cover | None) -> bytes:
    """The attached files with another cover, or without one."""
    had, found = _kept(data)
    files = _files(data)
    old = _covers(files)
    away = {file[0] for file in old}
    out = [data[start:end] for _kind, start, _inside, end in found if start not in away]
    if cover is not None:
        number = old[0][5] if old else int.from_bytes(os.urandom(7), 'big').to_bytes(8, 'big')
        name, sort = ('cover.jpg', 'image/jpeg') if cover.kind == 'jpeg' else ('cover.png', 'image/png')
        out.insert(0, element(FILE, element(FILE_NAME, name.encode()) + element(FILE_TYPE, sort.encode())
                              + element(FILE_DATA, cover.data) + element(FILE_ID, number or b'\x01')))
    return _with_checksum(ATTACHMENTS, had, b''.join(out)) if out else b''


def _room(size: int) -> bytes:
    """Empty room of exactly ``size`` bytes (not 1)."""
    width = 1 if size <= 128 else 8
    return element(VOID, bytes(size - 1 - width), width) if size else b''


_ENTRY = len(element(SEEK, element(SEEK_ID, bytes(4)) + element(SEEK_PLACE, bytes(8))))


def _contents(places: list[tuple[int, int]]) -> bytes:
    """The list of contents: (id, place counted from the segment's start)."""
    return element(SEEK_HEAD, b''.join(
        element(SEEK, element(SEEK_ID, kind.to_bytes(4, 'big')) + element(SEEK_PLACE, place.to_bytes(8, 'big')))
        for kind, place in places), 4)


def _lists_clusters(layout: Layout, part) -> bool:
    """Old programs wrote a second list of contents with every cluster in it. It is kept as it is, since the clusters stay."""
    data = layout.body(part)
    kinds = [data[a:b] for kind, _s, inside, end in parts(data) if kind == SEEK
             for what, _t, a, b in parts(data, inside, end) if what == SEEK_ID]
    clusters = kinds.count(CLUSTER.to_bytes(4, 'big'))
    if clusters and clusters != len(kinds):
        raise Unusual('a mixed list of contents')
    return bool(clusters)


def plan(file, size: int, changes: dict) -> list:
    """The pieces of the new file. ``changes``: {detail: new value, or None to take it out}."""
    layout = Layout(file, size)
    new = {}
    if 'title' in changes:
        if layout.one(INFO) is None:
            raise Unusual('no info')
        new[INFO] = _new_info(layout.body(layout.one(INFO)), changes['title'])
    tags = _new_tags(layout.body(layout.one(TAGS)), {name: value for name, value in changes.items() if name != 'cover'})
    if set(changes) - {'cover'}:
        new[TAGS] = tags
    if 'cover' in changes:
        new[ATTACHMENTS] = _new_files(layout.body(layout.one(ATTACHMENTS)), changes['cover'])

    def taken(stretch):
        """The elements of a stretch that stay, with the changed ones in their places: [id, piece, length]."""
        found = []
        for part in stretch:
            if part[0] == VOID or (part[0] == SEEK_HEAD and not _lists_clusters(layout, part)):
                continue
            piece = new.pop(part[0]) if part[0] in new else Span(part[1], part[3])
            if piece:
                found.append([part[0], piece, len(piece) if isinstance(piece, bytes) else part[3] - part[1]])
        return found
    front, back = taken(layout.front), taken(layout.back)
    back += [[kind, piece, len(piece)] for kind, piece in new.items() if piece]
    room = layout.first - layout.start

    def left() -> int:
        listed = [part for part in front + back if part[0] != CLUSTER]
        return room - (4 + 4 + _ENTRY * len(listed)) - sum(length for _kind, _piece, length in front)
    for kind in (TAGS, ATTACHMENTS, CUES, CHAPTERS):
        if left() >= 0 and left() != 1:
            break
        back = [part for part in front if part[0] == kind] + back
        front = [part for part in front if part[0] != kind]
    gap = left()
    if gap < 0 or gap == 1:
        raise Unusual('no room at the front')
    places, at = [], 4 + 4 + _ENTRY * len(front + back) + gap
    for kind, _piece, length in front:
        places.append((kind, at))
        at += length
    at = layout.last - layout.start
    for kind, _piece, length in back:
        places.append((kind, at))
        at += length
    width = layout.start - layout.at - 4            # of the segment's own size: as before, if the new one fits
    if at >= (1 << 7 * width) - 1:
        width = 8
    return [Span(0, layout.at), SEGMENT.to_bytes(4, 'big') + _size(at, width), _contents(places), _room(gap),
            *(piece for _kind, piece, _length in front), Span(layout.first, layout.last),
            *(piece for _kind, piece, _length in back)]

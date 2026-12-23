"""MP4 and MOV: every box of the old file is in the new one, in the same order and with the same bytes. Allowed to differ: the
boxes of the edited details, empty room, and the tables of places, which must point at the same picture and sound."""
from __future__ import annotations

import bisect
import struct

from .common import Same, Unproven, empty, need, only_words, take

_CODES = {'title': {b'\xa9nam'}, 'year': {b'\xa9day'}, 'show': {b'tvsh', b'stik'}, 'season': {b'tvsn'}, 'episode': {b'tves'},
          'cover': {b'covr'}}
_KEYS = {'title': {b'com.apple.quicktime.title', b'title'}, 'year': {b'com.apple.quicktime.year', b'year', b'date'}}
_ROOM = (b'free', b'skip')
_MOST_WORDS = 1 << 24
_NEW_HEAD = bytes(8) + b'mdirappl' + bytes(9)
# When the stored picture and sound move, every table with a place in it must be known. These boxes have none, or one that
# is checked below; with any other box inside, nothing is proven (dashcams keep a list of places of their own, for example).
_KNOWN = {
    b'moov': {b'mvhd', b'trak', b'udta', b'iods', b'meta'},
    b'trak': {b'tkhd', b'edts', b'tref', b'mdia', b'udta', b'tapt', b'load', b'meta'},
    b'mdia': {b'mdhd', b'hdlr', b'minf', b'elng'},
    b'minf': {b'vmhd', b'smhd', b'hmhd', b'nmhd', b'gmhd', b'sthd', b'hdlr', b'dinf', b'stbl'},
    b'stbl': {b'stsd', b'stts', b'ctts', b'cslg', b'stsc', b'stsz', b'stz2', b'stco', b'co64', b'stss', b'stsh', b'padb', b'stdp',
              b'sdtp', b'sbgp', b'sgpd', b'subs'}}
_MAY_MOVE = (b'mdat', b'wide')
_NO_PLACES = (b'ftyp', b'styp', *_MAY_MOVE)             # of the file's own boxes; others may hold places (pictures' "iloc", GPS lists)
# What programs put into "udta" that is known to hold no place; so do QuickTime's texts, whose names begin with (c).
_KNOWN_DETAILS = {b'meta', b'name', b'cprt', b'titl', b'dscp', b'perf', b'auth', b'gnre', b'rtng', b'clsf', b'kywd', b'loci', b'albm',
                  b'yrrc', b'hnti', b'hinf', b'chpl', b'ID32', b'Xtra', b'AllF', b'SDLN', b'LOOP', b'SelO', b'WLOC', b'ptv ', b'tsel',
                  b'cdis', b'tagc', b'hinv', b'TAGS'}


def _split(data: bytes, begin: int, end: int):
    """(kind, start, inside, end) of the boxes in a stretch that must be filled by them exactly."""
    while begin < end:
        if not any(data[begin:min(end, begin + 8)]) and not any(data[begin:end]):
            return                                      # zeros at the end of a list
        need(end - begin >= 8, 'build', 'a box is cut off')
        size, inside = int.from_bytes(data[begin:begin + 4], 'big'), begin + 8
        if size == 1:
            size, inside = int.from_bytes(data[begin + 8:begin + 16], 'big'), begin + 16
        need(inside - begin <= size <= end - begin, 'build', 'a box does not fit')
        yield data[begin + 4:begin + 8], begin, inside, begin + size
        begin += size


def _top(file, size: int):
    """The file's own boxes without the empty ones, and the index."""
    begin, found = 0, []
    while begin < size:
        head = take(file, begin, min(begin + 16, size))
        need(len(head) >= 8, 'build', 'something stands after the end')
        length, inside, kind = int.from_bytes(head[:4], 'big'), begin + 8, head[4:8]
        if length == 1:
            length, inside = int.from_bytes(head[8:16], 'big'), begin + 16
        elif length == 0:
            length = size - begin
        need(inside - begin <= length <= size - begin, 'build', 'a box does not fit')
        if not (kind in _ROOM and empty(file, inside, begin + length)):
            found.append((kind, begin, inside, begin + length))
        begin += length
    need(sum(box[0] == b'moov' for box in found) == 1, 'build', 'not exactly one index')
    return found


class _Index:
    """The index of one file as a flat list of (where, bytes), without the edited details."""

    def __init__(self, data: bytes, changed, place=None):
        self.data, self.changed, self.place = data, changed, place
        self.codes = set().union(*(_CODES[name] for name in changed))
        self.keys = set().union(*(_KEYS.get(name, ()) for name in changed))
        self.leaves: list[tuple] = []
        self.edited: list[bytes] = []
        self.listed = False                             # there is a list of details as MP4 has it
        self._level(b'moov', 0, len(data), ())

    def _level(self, kind, begin, end, path):
        for number, (box, start, inside, stop) in enumerate(_split(self.data, begin, end)):
            here = (*path, box)
            if self.place is not None and box not in _ROOM:
                need(box in _KNOWN[kind], 'build', f'unknown box {box!r} while the data moves')
            if box in _KNOWN and box != b'moov':
                self.leaves.append((here, b'{'))
                self._level(box, inside, stop, here)
                self.leaves.append((here, b'}'))
            elif box in _ROOM and not any(self.data[inside:stop]):
                continue
            elif box in _ROOM and self.place is not None:
                need(only_words(self.data[inside:stop]), 'build', 'unknown data in an empty box while the data moves')
                self.leaves.append((here, self.data[inside:stop]))
            elif kind == b'moov' and box == b'udta':
                self._details(inside, stop)
            elif kind == b'moov' and box == b'meta':
                self._meta(inside, stop, here)
            elif box in (b'stco', b'co64') and self.place is not None:
                self.leaves.append((here[:-1], self._places(box, inside, stop)))
            else:
                if self.place is not None and box in (b'meta', b'dinf'):
                    self._no_places(box, inside, stop)
                elif self.place is not None and box == b'udta':
                    for part, _s, c, d in _split(self.data, inside, stop):
                        self._known_detail(part, c, d)
                self.leaves.append((here, self.data[inside:stop]))

    def _details(self, begin, end):
        for box, _start, inside, stop in _split(self.data, begin, end):
            if box == b'meta':
                self._meta(inside, stop, (b'udta', b'meta'))
            elif box in _ROOM and not any(self.data[inside:stop]):
                continue
            elif box in self.codes and box[:1] == b'\xa9':
                self.edited.append(box)
            else:
                self._known_detail(box, inside, stop)
                self.leaves.append(((b'udta', box), self.data[inside:stop]))

    def _known_detail(self, box, inside, stop):
        need(self.place is None or box in _KNOWN_DETAILS or box[:1] == b'\xa9' or only_words(self.data[inside:stop]), 'build',
             f'unknown detail {box!r} while the data moves')
        if box == b'meta' and self.place is not None:
            self._no_places(box, inside, stop)

    def _meta(self, begin, end, path):
        data = self.data
        first = begin if data[begin + 4:begin + 8] == b'hdlr' else begin + 4
        parts = list(_split(data, first, end))
        head = [part for part in parts if part[0] == b'hdlr']
        need(len(head) == 1, 'build', 'a list of details without its kind')
        apple = data[head[0][2] + 8:head[0][2] + 12] == b'mdir'
        names = [data[c:d] for part in parts if part[0] == b'keys' for _a, _b, c, d in _split(data, part[2] + 8, part[3])]
        if apple:
            need(not self.listed or path[0] != b'udta', 'build', 'two lists of details')
            self.listed |= path[0] == b'udta'
        self.leaves.append((path, data[begin:first]))
        for box, _start, inside, stop in parts:
            if box != b'ilst':
                need(box != b'iloc' or self.place is None, 'build', 'a list of places')
                if not (box in _ROOM and not any(data[inside:stop])):
                    self.leaves.append(((*path, box), data[inside:stop]))
                continue
            for item, _s, c, d in _split(data, inside, stop):
                number = int.from_bytes(item, 'big')
                if apple and item in self.codes:
                    need(item != b'stik' or data[c:d][-1:] == b'\x0a' or b'stik' not in self.edited, 'details', 'another kind of video')
                    self.edited.append(item)
                elif not apple and 0 < number <= len(names) and names[number - 1] in self.keys:
                    self.edited.append(b'key ' + names[number - 1])
                else:
                    self.leaves.append(((*path, box, item), data[c:d]))

    def _places(self, box, inside, stop) -> tuple:
        width = 4 if box == b'stco' else 8
        count = int.from_bytes(self.data[inside + 4:inside + 8], 'big')
        need(inside + 8 + count * width == stop, 'build', 'a table of the wrong length')
        listed = struct.unpack_from(f'>{count}{"I" if width == 4 else "Q"}', self.data, inside + 8)
        return box, self.data[inside:inside + 8], tuple(self.place(where) for where in listed)

    def _no_places(self, box, inside, stop):
        """A track's own details must hold no places, and its picture or sound must be in this file, not in another."""
        first = inside + 4 if box == b'meta' and self.data[inside + 4:inside + 8] != b'hdlr' else inside
        for part, _start, begin, end in _split(self.data, first, stop):
            need(part != b'iloc', 'build', 'a list of places')
            if part == b'dref':
                for _kind, _s, c, _d in _split(self.data, begin + 8, end):
                    need(self.data[c + 3] & 1, 'build', 'the data is in another file')


def _finder(boxes):
    """Turns a place in the file into (which box, how far into it)."""
    starts = [box[1] for box in boxes]

    def place(where: int):
        number = bisect.bisect_right(starts, where) - 1
        if number < 0 or not boxes[number][2] <= where < boxes[number][3] or boxes[number][0] != b'mdat':
            raise Unproven('build', 'a place outside the stored data')
        return number, where - boxes[number][1]
    return place


def same(old, old_size: int, new, new_size: int, changed) -> list[Same]:
    before, after = _top(old, old_size), _top(new, new_size)
    need([box[0] for box in before] == [box[0] for box in after], 'build', 'other boxes')
    ranges, shifts = [], set()
    for a, b in zip(before, after):
        if a[0] == b'moov':
            old_index, new_index = a, b
            continue
        need(a[3] - a[1] == b[3] - b[1] and a[2] - a[1] == b[2] - b[1], 'data', 'a box has another length')
        ranges.append(Same(b[1], a[1], a[3] - a[1]))
        shifts.add(b[1] - a[1])
    moved = shifts - {0}
    if moved:
        for kind, _start, inside, end in before:        # what does not move itself may still say where the moved data is
            if kind in _NO_PLACES or kind == b'moov':
                continue
            skip = 16 if kind == b'uuid' else 0
            need(kind in (*_ROOM, b'uuid') and end - inside <= _MOST_WORDS and only_words(take(old, min(inside + skip, end), end)),
                 'build', f'unknown box {kind!r} while the data moves')
    need(len(moved) <= 1, 'build', 'parts moved by different lengths')
    indexes = []
    for file, box, top in ((old, old_index, before), (new, new_index, after)):
        indexes.append(_Index(take(file, box[2], box[3]), changed, _finder(top) if moved else None))
    _compare(*indexes)
    return ranges


def _compare(old: _Index, new: _Index):
    after = new.leaves
    if new.listed and not old.listed:                   # the list was made for the edited details: its head is known
        for leaf in (((b'udta', b'meta'), bytes(4)), ((b'udta', b'meta', b'hdlr'), _NEW_HEAD)):
            need(leaf in after, 'details', 'an unknown list of details')
            after = [other for other in after if other != leaf]
    need(all(new.edited.count(code) <= max(1, old.edited.count(code)) for code in new.edited), 'details', 'a detail stands there twice')
    if old.leaves == after:
        return
    first = next((number for number, (a, b) in enumerate(zip(old.leaves, after)) if a != b), min(len(old.leaves), len(after)))
    path = (old.leaves if first < len(old.leaves) else after)[first][0]
    names = b'/'.join(path).decode('latin-1')
    what = ('details' if path[0] in (b'udta', b'meta') else 'data' if path[-1] in (b'stbl', b'stsc', b'stsz') else
            'times' if path[-1] in (b'edts', b'stts', b'ctts', b'mvhd', b'mdhd') else 'tracks' if path[-1] == b'trak' else 'about')
    raise Unproven(what, f'differs at {names}')

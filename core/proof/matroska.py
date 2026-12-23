"""MKV and WebM: the clusters (picture, sound, subtitles, with their times) are one stretch of the same bytes at the same place;
tracks, chapters, the index and every other part are the same bytes too. Allowed to differ: where those parts stand, the list
of contents, which must be right, empty room, and the edited details."""
from __future__ import annotations

import os
import zlib

from ..tags.matroska import (ATTACHMENTS, CHAPTERS, CHECKSUM, CLUSTER, COVERS, CUES, FILE, FILE_NAME, FILE_TYPE, HEAD, INFO, LEVEL,
                             LEVEL_NAME, NAME, SEEK, SEEK_HEAD, SEEK_ID, SEEK_PLACE, SEGMENT, SIMPLE, STANDS_IN, TAG, TAGS, TARGETS,
                             TITLE, TRACKS, VOID)
from .common import Same, Unproven, need, take

_ONCE = (INFO, TRACKS, CHAPTERS, ATTACHMENTS, TAGS)
_WHAT = {TRACKS: 'about', CHAPTERS: 'chapters', ATTACHMENTS: 'attachments', TAGS: 'details', INFO: 'details'}


def _head(data: bytes, at: int, end: int) -> tuple[int, int, int]:
    """(id, where its contents start, how long they are)."""
    need(at < end and data[at], 'build', 'not an element')
    width = next(n for n in range(1, 9) if data[at] >> (8 - n))
    need(width <= 4 and at + width < end and data[at + width], 'build', 'not an element')
    kind, at = int.from_bytes(data[at:at + width], 'big'), at + width
    width = next(n for n in range(1, 9) if data[at] >> (8 - n))
    need(at + width <= end, 'build', 'an element is cut off')
    length = int.from_bytes(data[at:at + width], 'big') - (1 << 7 * width)
    need(length != (1 << 7 * width) - 1, 'build', 'a length is not stated')
    return kind, at + width, length


def _inside(data: bytes) -> list[tuple[int, bytes, bytes]]:
    """(id, contents, the whole element) of everything in this one; it must be filled exactly."""
    found, at = [], 0
    while at < len(data):
        kind, begin, length = _head(data, at, len(data))
        need(begin + length <= len(data), 'build', 'an element does not fit')
        found.append((kind, data[begin:begin + length], data[at:begin + length]))
        at = begin + length
    return found


def _plain(data: bytes) -> list:
    """The same without empty room and without the checksum, which must be right."""
    found = _inside(data)
    for number, (kind, value, whole) in enumerate(found):
        if kind == CHECKSUM:
            need(number == 0 and zlib.crc32(data[len(whole):]).to_bytes(4, 'little') == value, 'build', 'a wrong checksum')
    return [part for part in found if part[0] not in (CHECKSUM, VOID)]


class _File:
    def __init__(self, file, size: int):
        self.file = file
        kind, begin, length = self._at(0, size)
        need(kind == HEAD, 'build', 'no head')
        self.segment = begin + length
        kind, self.start, length = self._at(self.segment, size)
        need(kind == SEGMENT and self.start + length == size, 'build', 'not one segment to the end')
        self.parts, at = [], self.start
        while at < size:
            kind, begin, length = self._at(at, size)
            need(begin + length <= size, 'build', 'a part does not fit')
            self.parts.append((kind, at, begin, begin + length))
            at = begin + length
        clusters = [part for part in self.parts if part[0] == CLUSTER]
        need(clusters, 'build', 'no picture or sound')
        self.first, self.last = clusters[0][1], clusters[-1][3]
        self.around = [part for part in self.parts if (part[1] < self.first or part[1] >= self.last) and part[0] != VOID]
        for kind in _ONCE:
            need(sum(part[0] == kind for part in self.parts) <= 1, 'build', 'a part stands there twice')
            need(not any(part[0] == kind for part in self.parts) or self.one(kind), 'build', 'a part between the pictures')

    def _at(self, at: int, size: int):
        data = take(self.file, at, min(at + 12, size))
        kind, begin, length = _head(data + bytes(1), 0, len(data) + 1)
        return kind, at + begin, length

    def one(self, kind: int):
        return next((part for part in self.around if part[0] == kind), None)

    def body(self, kind: int) -> bytes:
        part = self.one(kind)
        return take(self.file, part[2], part[3]) if part else b''

    def contents(self) -> tuple[list, list[bytes]]:
        """What the lists of contents say: [(id, place)], and the old lists of clusters as they are."""
        listed, clusters = [], []
        for part in self.around:
            if part[0] != SEEK_HEAD:
                continue
            found = []
            for kind, value, _whole in _plain(take(self.file, part[2], part[3])):
                need(kind == SEEK, 'build', 'something else in the list of contents')
                entry = {what: data for what, data, _w in _inside(value)}
                found.append((int.from_bytes(entry.get(SEEK_ID, b''), 'big'), self.start + int.from_bytes(entry.get(SEEK_PLACE, b''), 'big')))
            if found and all(kind == CLUSTER for kind, _place in found):
                clusters.append(take(self.file, part[1], part[3]))
            else:
                need(all(kind != CLUSTER for kind, _place in found), 'build', 'a mixed list of contents')
                listed += found
        return listed, clusters


def same(old, old_size: int, new, new_size: int, changed) -> list[Same]:
    a, b = _File(old, old_size), _File(new, new_size)
    need(take(old, 0, a.segment) == take(new, 0, b.segment), 'build', 'another head')
    need(a.first - a.start == b.first - b.start and a.last - a.first == b.last - b.first, 'data', 'the pictures moved')
    ranges = [Same(b.first, a.first, a.last - a.first)]
    free = {INFO} if 'title' in changed else set()
    free |= {TAGS} if set(changed) - {'cover'} else set()
    free |= {ATTACHMENTS} if 'cover' in changed else set()

    def rest(file):
        return sorted((part for part in file.around if part[0] not in free and part[0] != SEEK_HEAD), key=lambda part: part[0])
    left, right = rest(a), rest(b)
    need([part[0] for part in left] == [part[0] for part in right], 'tracks', 'other parts')
    for x, y in zip(left, right):
        what = _WHAT.get(x[0], 'build')
        need(x[3] - x[1] == y[3] - y[1], what, f'part {x[0]:x} has another length')
        ranges.append(Same(y[1], x[1], x[3] - x[1], what))
    _contents(a, b)
    if INFO in free:
        need(_info(a) == _info(b), 'details', 'the facts about the file')
        need(sum(part[0] == TITLE for part in _plain(b.body(INFO))) <= 1, 'details', 'two titles')
    if TAGS in free:
        need(_tags(a, changed) == _tags(b, changed), 'details', 'other tags')
    if ATTACHMENTS in free:
        need(_files(a, True) == _files(b, False), 'attachments', 'other attached files')
    return ranges


def _info(file: _File) -> list[bytes]:
    return [whole for kind, _value, whole in _plain(file.body(INFO)) if kind != TITLE]


def _tags(file: _File, changed) -> list:
    """All tags but those of the edited details; one that holds nothing else is left out."""
    edited = set().union(*(STANDS_IN[name] for name in changed))
    found = []
    for kind, value, whole in _plain(file.body(TAGS)):
        if kind != TAG:
            found.append(whole)
            continue
        parts, level = _plain(value), 50
        for target, about, _whole in parts:
            if target == TARGETS:
                for what, number, _w in _plain(about):
                    if what == LEVEL:
                        level = int.from_bytes(number, 'big') or 50
                    elif what != LEVEL_NAME and any(number):
                        level = 0
                        break
        kept = [part for part in parts if part[0] != SIMPLE or (level, _name(part[1])) not in edited]
        if len(kept) == len(parts) or any(part[0] == SIMPLE for part in kept):
            found.append([part[2] for part in kept])
    return found


def _name(value: bytes) -> str:
    return next((data.decode('utf-8', 'replace').rstrip('\0').upper() for kind, data, _w in _inside(value) if kind == NAME), '')


def _files(file: _File, first_is_cover: bool) -> list[bytes]:
    """The attached files without the cover: those with a cover's name, or in the old file else the first picture."""
    found, pictures, named = [], [], set()
    for number, (kind, value, whole) in enumerate(_plain(file.body(ATTACHMENTS))):
        found.append(whole)
        about = {what: data for what, data, _w in _inside(value)} if kind == FILE else {}
        if about.get(FILE_TYPE, b'').lower().startswith(b'image/'):
            pictures.append(number)
            if os.path.splitext(about.get(FILE_NAME, b'').decode('utf-8', 'replace').rstrip('\0').lower())[0] in COVERS:
                named.add(number)
    away = named or (set(pictures[:1]) if first_is_cover else set())
    return [whole for number, whole in enumerate(found) if number not in away]


def _contents(old: _File, new: _File):
    """The new list of contents is right and complete."""
    _listed, old_clusters = old.contents()
    listed, clusters = new.contents()
    need(clusters == old_clusters, 'build', 'another list of clusters')
    there = {(part[0], part[1]) for part in new.around}
    need(all(entry in there for entry in listed), 'build', 'the list of contents is wrong')
    for part in new.around:
        if part[0] in (*_ONCE, CUES):
            need((part[0], part[1]) in listed or not listed, 'build', 'the list of contents is not complete')


__all__ = ['same', 'Unproven']

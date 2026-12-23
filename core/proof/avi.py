"""AVI: the new file is as long as the old one and has the same bytes, except in one stretch before the pictures that held only
the list of details and empty room, and still does."""
from __future__ import annotations

from .common import Same, empty, need, take

_CODES = {'title': b'INAM', 'year': b'ICRD'}


def _stretch(file, size: int) -> tuple[int, int, list]:
    """(start, end) of the list of details with the empty room around it, and what is in the list."""
    need(take(file, 0, 4) == b'RIFF' and take(file, 8, 12) == b'AVI ', 'build', 'not an AVI')
    at, found = 12, []
    while True:
        need(at + 12 <= size, 'build', 'no pictures')
        head = take(file, at, at + 12)
        length = int.from_bytes(head[4:8], 'little')
        end = at + 8 + length + length % 2
        if head[:4] == b'LIST' and head[8:] == b'movi':
            break
        need(end <= size, 'build', 'a chunk does not fit')
        listed = head[:4] == b'LIST' and head[8:] == b'INFO'
        room = head[:4] == b'JUNK' and empty(file, at + 8, end)
        found.append((at, end, 'list' if listed else 'room' if room else ''))
        at = end
    runs, run = [], []
    for part in [*found, (at, at, '')]:
        if part[2]:
            run.append(part)
        elif run:
            runs.append(run)
            run = []
    lists = [run for run in runs if any(part[2] == 'list' for part in run)]
    need(len(lists) <= 1, 'build', 'two lists of details')
    chosen = lists[0] if lists else runs[-1] if runs else None
    need(chosen, 'build', 'no room for details')
    here = [part for part in chosen if part[2] == 'list']
    need(len(here) <= 1, 'build', 'two lists of details')
    return chosen[0][0], chosen[-1][1], _entries(take(file, here[0][0] + 12, here[0][1])) if here else []


def _entries(data: bytes) -> list[tuple[bytes, bytes]]:
    found, at = [], 0
    while at < len(data):
        need(at + 8 <= len(data), 'build', 'a detail is cut off')
        length = int.from_bytes(data[at + 4:at + 8], 'little')
        need(at + 8 + length <= len(data), 'build', 'a detail is cut off')
        found.append((data[at:at + 4], data[at + 8:at + 8 + length]))
        at += 8 + length + length % 2
    return found


def same(old, old_size: int, new, new_size: int, changed) -> list[Same]:
    need(old_size == new_size, 'data', 'another length')
    begin, end, before = _stretch(old, old_size)
    start, stop, after = _stretch(new, new_size)
    need((begin, end) == (start, stop), 'build', 'the details moved')
    edited = {_CODES[name] for name in changed if name in _CODES}
    need([part for part in before if part[0] not in edited] == [part for part in after if part[0] not in edited],
         'details', 'other details')
    need(all(sum(part[0] == code for part in after) <= 1 for code in edited), 'details', 'a detail stands there twice')
    return [Same(0, 0, begin), Same(end, end, old_size - end)]

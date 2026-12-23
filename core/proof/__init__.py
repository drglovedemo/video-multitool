"""The proof that a new file is the old one but for the edited details: strong enough to let it take an original's place.

Two independent looks, and both must agree:
1. the file's own structure, read by code of its own: every byte of both files is either the same in both, or belongs to an edited
   detail, to empty room, or to a table that says where things stand, which must be right;
2. ffprobe's view of both files: tracks, chapters, attached files, and every packet with its bytes, times and marks.

It shares no reading or writing code with ``core.tags``, but it does take some lists from there: the kinds of files, the names under
which a detail or a cover is stored, and the numbers of MKV's elements. A wrong name in those lists would be wrong here too: they
say which details may differ. ffprobe, which compares picture, sound and times once more, knows none of them.

Anything unknown, odd or merely unclear is "not proven". No Qt. Contract: docs/contracts/tags.md.
"""
from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass

from .. import tags
from . import avi, matroska, mp4, seen
from .common import Same, Unproven

__all__ = ['Proof', 'Unproven', 'prove']

_LOOKS = {'mp4': mp4.same, 'mov': mp4.same, 'mkv': matroska.same, 'webm': matroska.same, 'avi': avi.same}
_BLOCK = 4 * 1024 * 1024


@dataclass(frozen=True)
class Proof:
    """Only ``prove`` makes these. It speaks of two exact contents, by their SHA-256."""
    before: str
    after: str
    changed: frozenset


def prove(old, new, changed, *, cancel=None, moved=lambda share: None) -> Proof:
    """Compare the two files; ``changed``: the names of the edited details. ``Unproven`` when anything else differs or cannot be
    told. ``moved``: how far it is, 0 to 1. That the edited details say what was asked is not looked at here: read them back."""
    changed = frozenset(changed)
    kind = tags.family(old)
    if kind not in _LOOKS or tags.family(new) != kind:
        raise Unproven('build', 'no proof for this kind of file')
    try:
        with open(old, 'rb') as a, open(new, 'rb') as b:
            old_size, new_size = os.fstat(a.fileno()).st_size, os.fstat(b.fileno()).st_size
            ranges = _LOOKS[kind](a, old_size, b, new_size, changed)
            sums = _read_both(a, old_size, b, new_size, ranges, cancel, lambda share: moved(share * 0.5))
    except (LookupError, ValueError, StopIteration, struct.error, RecursionError, OverflowError) as error:            # a damaged file led the reading astray
        raise Unproven('build', type(error).__name__) from error
    # Packets of about 20 KB are usual; the share is only for the progress shown.
    likely = max(1, (old_size + new_size) / 20_000)
    done = [0, 0]

    def told(count):
        if count < done[1]:                 # the second file began
            done[0] += done[1]
        done[1] = count
        moved(0.5 + 0.5 * min(0.99, (done[0] + count) / likely))
    seen.same(old, new, changed, cancel=cancel, told=told)
    moved(1.0)
    return Proof(*sums, changed)


def _read_both(old, old_size, new, new_size, ranges, cancel, moved) -> tuple[str, str]:
    """The ranges compared byte by byte, and each file's SHA-256. The longest range (picture and sound) is compared while the
    checksums are made, so a big file is read once."""
    ranges = sorted(ranges, key=lambda part: part.length)
    longest = ranges.pop() if ranges else Same(0, 0, 0)
    done, total = 0, old_size + new_size + 2 * sum(part.length for part in ranges)

    def step(size):
        nonlocal done
        done += size
        moved(min(1.0, done / max(1, total)))
        if cancel is not None:
            cancel.check()

    def compare(part, *sums):
        old.seek(part.old)
        new.seek(part.new)
        left = part.length
        while left:
            size = min(_BLOCK, left)
            a, b = old.read(size), new.read(size)
            if a != b or len(a) != size:
                raise Unproven(part.what, 'other bytes')
            for digest in sums:
                digest.update(a)
            left -= size
            step(2 * size)

    def add(file, digest, start, end):
        file.seek(start)
        while start < end:
            block = file.read(min(_BLOCK, end - start))
            if not block:
                raise Unproven('reading', 'the file ends early')
            digest.update(block)
            start += len(block)
            step(len(block))
    for part in ranges:
        compare(part)
    before, after = hashlib.sha256(), hashlib.sha256()
    add(old, before, 0, longest.old)
    add(new, after, 0, longest.new)
    compare(longest, before, after)
    add(old, before, longest.old + longest.length, old_size)
    add(new, after, longest.new + longest.length, new_size)
    return before.hexdigest(), after.hexdigest()

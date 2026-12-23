"""What the three file editors share: a new file is a list of pieces, most of them "these bytes of the old file"."""
from __future__ import annotations

import os
from dataclasses import dataclass

from ..errors import MultitoolError
from . import texts

BLOCK = 4 * 1024 * 1024


class Unusual(MultitoolError):
    """The file is built in a way this app does not change in place. Nothing was written."""

    def __init__(self, why: str = ''):
        super().__init__(texts.UNUSUAL)
        self.why = why                      # for tests and the log: never a file's name


@dataclass(frozen=True)
class Span:
    """Bytes of the old file, taken over as they are."""
    start: int
    end: int


def read_at(file, start: int, length: int) -> bytes:
    file.seek(start)
    data = file.read(length)
    if len(data) != length:
        raise Unusual('the file ends early')
    return data


def zeros(file, start: int, end: int) -> bool:
    """Whether there is nothing but zeros here: only then is "free" space free (dashcams hide their GPS data in it)."""
    file.seek(start)
    while start < end:
        block = file.read(min(BLOCK, end - start))
        if not block or block.count(0) != len(block):
            return False
        start += len(block)
    return True


def assemble(file, target, pieces, *, cancel=None, moved=lambda count: None):
    """Write the pieces into a new file. ``moved``: bytes written so far."""
    out = open(target, 'xb')                    # refuses to touch a file that is there
    try:
        _fill(out, file, pieces, cancel, moved)
    except BaseException:
        os.unlink(target)
        raise


def _fill(out, file, pieces, cancel, moved):
    done = 0
    with out:
        for piece in pieces:
            if isinstance(piece, bytes):
                out.write(piece)
                done += len(piece)
                continue
            file.seek(piece.start)
            left = piece.end - piece.start
            while left:
                if cancel is not None:
                    cancel.check()
                block = file.read(min(BLOCK, left))
                if not block:
                    raise Unusual('the file ends early')
                out.write(block)
                left -= len(block)
                done += len(block)
                moved(done)
        out.flush()
        os.fsync(out.fileno())

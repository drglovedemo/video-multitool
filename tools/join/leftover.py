"""What a crash or a power cut left undone in Join: the clips in their order and the chosen picture size, written down while they are
joined and offered at the next start. No Qt; the file itself is core/unfinished.py's."""
from __future__ import annotations

from dataclasses import dataclass

from core import unfinished

PAGE = 'join'


def begin(paths, size: tuple[int, int] | None) -> unfinished.Work:
    return unfinished.begin(PAGE, paths, {'size': size})


@dataclass(frozen=True)
class Before:
    """What is left of an earlier start. ``size``: the chosen one, or None for the usual one."""
    files: list[str]
    size: tuple[int, int] | None
    left: unfinished.Left

    def forget(self):
        self.left.forget()


def found() -> Before | None:
    """Another version of the app may have written it, so the size is looked at. Whether it fits the clips is seen once they are read."""
    left = unfinished.left(PAGE)
    if left is None:
        return None
    size = left.choices.get('size')
    good = isinstance(size, list) and len(size) == 2 and all(type(side) is int and side > 0 for side in size)
    return Before(left.files, tuple(size) if good else None, left)

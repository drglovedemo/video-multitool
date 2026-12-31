"""What Undo and Redo take back: songs that came to the list or left it, and pictures taken off a song or moved. No Qt.

A step is one change, not a picture of the whole list: what was done since (a part marked, a fade, a picture added) stays. The order
of the steps is ``core/history.py``'s. A step is equal only to itself."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import logic


@dataclass(eq=False)
class Kept:
    """A song of the list that has no line at the moment: still on its way in, or taken off. ``state``: as rows.STATES."""
    key: int                                    # its place in the list: the lines stand in the order of their keys
    song: logic.Song
    state: str
    made: object = None                         # encode.Made
    error: object = None
    made_from: object = None                    # the logic.Order it was made from
    was_open: bool = False
    unread: bool = False                        # its reading was stopped while it was off the list

    def set_state(self, state: str, *, made=None, error=None):
        self.state, self.made, self.error = state, made, error


@dataclass(eq=False)
class Songs:
    """Songs came to the list (``added``) or were taken off it."""
    added: bool
    keys: tuple[int, ...]
    kept: list[Kept] = field(default_factory=list)      # the songs, while they are off the list


@dataclass(eq=False)
class Taken:
    """A picture was taken off a song."""
    key: int
    picture: logic.Source
    at: int

    def apply(self, pictures: list, *, back: bool) -> int | None:
        """Changes the song's ``pictures``; ``back``: undo. The place to look at, or None when there is nothing to do."""
        if back:
            if self.picture in pictures:
                return None
            at = min(self.at, len(pictures))
            pictures.insert(at, self.picture)
            return at
        if self.picture not in pictures:
            return None
        self.at = pictures.index(self.picture)
        del pictures[self.at]
        return max(0, min(self.at, len(pictures) - 1))


@dataclass(eq=False)
class Swapped:
    """Two pictures of a song changed places; ``moved`` is the one that was moved."""
    key: int
    moved: logic.Source
    other: logic.Source

    def apply(self, pictures: list, *, back: bool = False) -> int | None:
        """The same both ways. The new place of the one that was moved, or None when one of the two is gone."""
        if self.moved not in pictures or self.other not in pictures:
            return None
        a, b = pictures.index(self.moved), pictures.index(self.other)
        pictures[a], pictures[b] = self.other, self.moved
        return b

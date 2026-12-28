"""How many pictures are worked on at once: a few, and fewer when they are very large. No Qt.

An open picture takes far more memory than its file, so the pictures at work may have only so many pixels together. One that is
larger than that by itself is worked on alone.
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager

AT_ONCE = 3
ROOM = 80_000_000               # pixels of all pictures at work together: about 2.5 GB at the worst (HEIC and AVIF), 1 GB for JPG


def workers() -> int:
    return AT_ONCE if (os.cpu_count() or 1) >= 6 else 2 if (os.cpu_count() or 1) >= 3 else 1


class Crowd:
    """Lets the pictures in one after the other in the order of the list, each as soon as there is room for it."""

    def __init__(self, room: int = ROOM):
        self.room = room
        self._used, self._next = 0, 0
        self._changed = threading.Condition()

    @contextmanager
    def place(self, index: int, pixels: int):
        """``index``: 0, 1, 2… Every one of them has to come here, or those after it wait for ever."""
        with self._changed:
            # strictly in order: a later one with the same name waits for an earlier one, which must never wait for its room
            self._changed.wait_for(lambda: self._next == index and (not self._used or self._used + pixels <= self.room))
            self._next += 1
            self._used += pixels
            self._changed.notify_all()
        try:
            yield
        finally:
            with self._changed:
                self._used -= pixels
                self._changed.notify_all()

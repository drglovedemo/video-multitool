"""Many rows put into a list a few at a time, so that the window never stands still: it draws, scrolls and takes clicks in between.

    self.waiting = InGroups(self, self._put_in, self._all_in)

    def _found(self, paths):
        self.waiting.add(paths)             # the first ones are in the list when this returns, the others follow by themselves

    def _put_in(self, path): ...            # one row
    def _all_in(self): ...                  # nothing is left (also after a ``drop``): bring the page up to date once

A group is as large as fits in ``turn`` seconds, so a slow computer gets smaller ones.
"""
from __future__ import annotations

import time
from collections import deque

from PySide6.QtCore import QObject, QTimer

from . import motion

TURN = 0.008            # s of work in one go; a window that stands still for 0.05 s is noticed
AT_LEAST = 2
PATIENCE = 0.4          # s the second group waits at most for a movement on the page to end: both at once would make it jerk


class InGroups(QObject):
    def __init__(self, parent: QObject, put, done=None, *, turn: float = TURN):
        super().__init__(parent)
        self._put, self._done, self._turn = put, done, turn
        self._left: deque = deque()
        self._in_groups = False             # the first group was not all
        self._patience = 0.0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._go_on)

    @property
    def left(self) -> list:
        """What is still to be put in, in order."""
        return list(self._left)

    def __len__(self) -> int:
        return len(self._left)

    def __bool__(self) -> bool:
        return True                         # (an empty one is still there)

    def add(self, items):
        """Behind those that still wait. The first group goes in at once when none did."""
        waited = bool(self._left)
        self._left.extend(items)
        if not waited:
            self._patience = time.perf_counter() + PATIENCE
            self._go_on()

    def drop(self, which=None):
        """Forget those that still wait: all of them, or where ``which(item)`` says so."""
        self._left = deque(item for item in self._left if which is not None and not which(item))

    def stop(self):
        """The page closes: nothing more comes, and ``done`` is not called."""
        self._left.clear()
        self._in_groups = False
        self._timer.stop()

    def finish(self):
        """All the rest in one go: something needs the whole list now."""
        self._go_on(everything=True)

    def _go_on(self, everything: bool = False):
        self._timer.stop()
        later, self._in_groups = self._in_groups, False
        if later and not self._left:
            self._over()
            return
        if later and not everything and not motion.at_rest() and time.perf_counter() < self._patience:
            self._in_groups = True
            self._timer.start(motion.QUICK // 5)
            return
        end, count = time.perf_counter() + self._turn, 0
        while self._left and (everything or count < AT_LEAST or time.perf_counter() < end):
            self._put(self._left.popleft())
            count += 1
        if self._left or later and not everything:      # what comes after the last group has a turn of its own
            self._in_groups = True
            self._timer.start(0)
        else:
            self._over()

    def _over(self):
        if self._done is not None:
            self._done()

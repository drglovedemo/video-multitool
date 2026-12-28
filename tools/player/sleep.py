"""The sleep timer: playing stops after some minutes, or after the file that plays.

After minutes the sound gets softer over the last seconds, then it pauses, so Play goes on at the same place. The slider and the
saved volume never change: ``factor`` is one more step between them and the player. It is not kept when the app closes."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QObject, QTimer, Signal

MINUTES = (15, 30, 45, 60)
FILE = 'file'                           # after the file that plays
FADE = 20.0                             # seconds
_TICK, _TICK_FADING = 1000, 200         # ms


class Sleep(QObject):
    changed = Signal()                  # another choice, or a minute less
    softer = Signal()                   # ``factor``
    over = Signal()

    def __init__(self, parent=None, clock=time.monotonic):
        super().__init__(parent)
        self.choice: int | str | None = None        # minutes, FILE, or None: off
        self.factor = 1.0
        self._clock, self._ends = clock, 0.0        # (tests turn the clock by hand)
        self._timer = QTimer(self, timeout=self.tick)

    @property
    def minutes(self) -> int:
        """Left, rounded up."""
        return max(1, math.ceil((self._ends - self._clock()) / 60))

    def choose(self, choice: int | str | None):
        self.choice = choice
        if isinstance(choice, int):
            self._ends = self._clock() + 60 * choice
            self._timer.start(_TICK)
        else:
            self._timer.stop()
        self._fade(1.0)
        self.changed.emit()

    def tick(self):
        left, before = self._ends - self._clock(), self.minutes
        if left <= 0:
            self.over.emit()                        # it pauses first: else the sound would be loud again for a moment
            self.choose(None)
        elif left <= FADE:
            self._fade(left / FADE)
            self._timer.setInterval(_TICK_FADING)
        elif before != getattr(self, '_told', None):
            self._told = before
            self.changed.emit()

    def _fade(self, factor: float):
        if factor != self.factor:
            self.factor = factor
            self.softer.emit()

    def file_over(self) -> bool:
        """A file played to its end. True: that was to be the last one."""
        if self.choice != FILE:
            return False
        self.choose(None)
        return True

    def close(self):
        self._timer.stop()

"""The pictures of a playing video while it moves over the screen, made on a thread of their own: turning a large frame into colours takes
the window's thread longer than one picture of the movement may take.

    ahead = Ahead(player, size)     # size: how large it is painted at most, in pixels of the screen
    ahead.picture()                 # the newest one that is ready (the first time: of now). Never waits after that.
    ahead.end()

It is for the moment only: at rest, ``Picture`` makes its own pictures.

Qt itself never turns a frame into a picture on that thread, for Python's other threads stand still meanwhile and Qt may wait for one of them.
What only Qt can do (turned and mirrored videos, HDR) keeps its first picture until the movement is over.
"""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage

from .. import applog
from . import shrink


class Ahead:
    def __init__(self, player, size: QSize):
        self._player, self.size = player, size
        self._made: QImage | None = None    # the newest picture
        self._asked = None                  # the frame it is of, or the one that is being worked on
        self._next = None                   # a frame for the thread
        self._busy = self._over = self._told = False
        self._rests = 0.0                   # until then: as long as the last one took, for a 4K picture slows the movement down
        self._turn = threading.Condition()
        self._thread: threading.Thread | None = None

    def picture(self) -> QImage | None:
        """From the window's thread, for each picture of the movement."""
        frame = self._player.frame
        if self._player.still is not None or frame is None:
            return self._player.still or self._made
        if self._made is None:
            self._asked, self._made = frame, self._of(frame, by_qt=True)
        elif frame is not self._asked and not self._busy and not self._over and time.perf_counter() >= self._rests:
            self._asked = frame
            with self._turn:
                self._next, self._busy = frame, True
                self._turn.notify()
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name='pictures ahead', daemon=True)
                self._thread.start()
        return self._made

    def _of(self, frame, by_qt: bool = False) -> QImage | None:
        shape = frame.surfaceFormat().frameSize()
        if (frame.rotation().value + frame.surfaceFormat().rotation().value) % 180:
            shape.transpose()
        fitted = shape.scaled(self.size, shrink.KEEP)
        picture = shrink.coloured(frame, fitted)
        if picture is None and by_qt:
            picture = shrink.small(frame, fitted.width(), fitted.height()) or frame.toImage()
            if picture.isNull():
                picture = shrink.anyway(frame, fitted)
        return self._made if picture is None or picture.isNull() else picture

    def _work(self):
        while True:
            with self._turn:
                while self._next is None and not self._over:
                    self._turn.wait()
                if self._over:
                    break
                frame, self._next = self._next, None
            start = time.perf_counter()
            try:
                self._made = self._of(frame)
            except Exception as error:      # the picture before stays; the next frame may be better
                if not self._told:
                    self._told = True
                    applog.write(f'A picture of a moving video could not be made: {error!r}')
            finally:
                self._rests = 2 * time.perf_counter() - start
                del frame                   # a frame that is kept holds the memory of its whole video
                self._busy = False
        shrink.forget()

    def end(self):
        with self._turn:
            self._over, self._next = True, None
            self._turn.notify()
        self._made = self._asked = None

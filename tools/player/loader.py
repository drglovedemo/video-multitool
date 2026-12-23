"""Reads files for the Player in the background: the one to be opened at once, those in sight in the queue one after the
other (their length and one small picture)."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from core import frames, media, strip
from core.errors import Cancelled, MultitoolError, file_problem
from core.proc import CancelToken

from . import texts

PICTURE_HEIGHT = 80             # pixels: a row's picture on a sharp screen
MOST_WAITING = 40
AT = 0.2                        # which part of a video stands for it


class Loader(QObject):
    """From the window's thread. The signals arrive there too."""
    opened = Signal(object, object, str, bool)      # entry, its clip or None, why not, whether the file is gone
    looked = Signal(object, object, str, bool)      # the same for a file in sight
    pictured = Signal(object, QImage)               # entry, its picture

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._wanted: list = []
        self._thread: threading.Thread | None = None
        self._cancel, self._opening = CancelToken(), CancelToken()
        self._closed = False

    def open(self, entry):
        """Read this file now; an earlier one that is still being read is given up."""
        self._opening.cancel()
        self._opening = cancel = CancelToken()
        threading.Thread(target=self._read, args=(entry, cancel, self.opened), name='frames-open', daemon=True).start()

    def look_at(self, entry):
        """This file came into sight."""
        with self._lock:
            if self._closed:
                return
            wanted = [entry, *(other for other in self._wanted if other is not entry)]
            self._wanted = wanted[:MOST_WAITING]
            for far in wanted[MOST_WAITING:]:       # scrolled past: read when it is seen again
                far.looked = False
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name='frames-queue', daemon=True)
                self._thread.start()

    def close(self):
        self._closed = True
        self._cancel.cancel()
        self._opening.cancel()

    def _work(self):
        while True:
            with self._lock:
                if not self._wanted or self._closed:
                    self._thread = None
                    return
                entry = self._wanted.pop(0)
            clip = self._read(entry, self._cancel, self.looked)
            if clip is None or clip.video is None or not clip.seconds:
                continue
            try:
                made = frames.small(clip, clip.seconds * AT, height=PICTURE_HEIGHT, cancel=self._cancel)
                if made is not None:
                    self._tell(self.pictured, entry, strip.image(made))
            except (MultitoolError, OSError):       # stopped, or no ffmpeg: the place stays empty
                continue

    def _read(self, entry, cancel, signal):
        clip, why, gone = None, '', False
        try:
            gone = not entry.path.is_file()
            if gone:
                why = texts.GONE.format(name=entry.name)
            else:
                clip = media.read(entry.path, cancel=cancel)
        except Cancelled:
            return None
        except MultitoolError as error:
            why = str(error)
        except OSError as error:
            why = str(file_problem(error) or texts.UNREADABLE.format(name=entry.name))
        if not cancel.cancelled:
            self._tell(signal, entry, clip, why, gone)
        return clip

    @staticmethod
    def _tell(signal, *news):
        try:
            signal.emit(*news)
        except RuntimeError:                        # the window is gone
            pass

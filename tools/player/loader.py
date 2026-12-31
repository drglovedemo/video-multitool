"""Reads files for the Player in the background: the one to be opened at once, those in sight in the queue one after the
other (their length and one small picture), and quietly, on a thread of its own, the lengths of all the others. What takes longer than
opening may last comes after it: the files that follow in the folder, a song's cover."""
from __future__ import annotations

import threading
import time
from collections import deque

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from core import frames, media, motion, proc, strip
from core.errors import Cancelled, MultitoolError, file_problem
from core.proc import CancelToken
from core.subtitles import cues
from core.subtitles.files import beside
from core import early

from . import incoming, texts

PICTURE_HEIGHT = 80             # pixels: a row's picture on a sharp screen
MOST_WAITING = 40
AT = 0.2                        # which part of a video stands for it
COVER = 1200                    # pixels: a song's cover, at most
REST_S = 0.05                   # between two lengths: thousands of them must not be noticed


class Loader(QObject):
    """From the window's thread. The signals arrive there too."""
    opened = Signal(object, object, str, bool)      # entry, its clip or None, why not, whether the file is gone
    looked = Signal(object, object, str, bool)      # the same for a file in sight
    informed = Signal(object, object, str, bool)    # the same for a file somebody wants to know all about
    pictured = Signal(object, QImage)               # entry, its picture
    covered = Signal(object, object)                # the open entry, its song's cover (QImage), or None: it could not be read
    followed = Signal(object, object)               # the open entry, the files after it in its folder
    worded = Signal(object, object, object, str)    # entry, a subtitle file, its lines (core.subtitles.cues) or None, why not
    copied = Signal(object)                         # a whole picture, or None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._wanted: list = []
        self._thread: threading.Thread | None = None
        self._unread: deque = deque()                   # files whose length is not known, in the queue's order
        self._measuring: threading.Thread | None = None
        self._cancel, self._opening = CancelToken(), CancelToken()
        self._closed = False

    def open(self, entry):
        """Read this file now; an earlier one that is still being read is given up."""
        self._opening.cancel()
        self._opening = cancel = CancelToken()
        threading.Thread(target=self._open, args=(entry, cancel), name='frames-open', daemon=True).start()

    def _open(self, entry, cancel):
        clip = self._read(entry, cancel, self.opened, words=True)
        if clip is None or cancel.cancelled:
            return
        self._tell(self.followed, entry, incoming.following(entry.path))
        if clip.video is None and clip.covers:
            cover = cover_of(clip, COVER, cancel)
            if not cancel.cancelled:
                self._tell(self.covered, entry, cover)

    def inform(self, entry):
        """All about this file."""
        threading.Thread(target=self._read, args=(entry, self._cancel, self.informed), name='frames-inform', daemon=True).start()

    def measure(self, entries):
        """Find out how long these are, one after the other; those asked for before and not in it are left alone. A file on a disk that
        does not answer holds up only the others here, never one that is in sight."""
        with self._lock:
            self._unread = deque(entries)
            if self._unread and self._measuring is None and not self._closed:
                self._measuring = threading.Thread(target=self._measure, name='frames-lengths', daemon=True)
                self._measuring.start()

    def _measure(self):
        while True:
            with self._lock:
                entry = next(iter(self._unread), None) if not self._closed else None
                if entry is None:
                    self._measuring = None
                    return
                self._unread.popleft()
            if entry.unread:                        # else it was seen or opened meanwhile
                entry.asked = True
                motion.let_pass()
                self._read(entry, self._cancel, self.looked)
                time.sleep(REST_S)

    def read_words(self, entry, path):
        """A subtitle file, for this video."""
        def read():
            found, why = None, ''
            try:
                found = cues.read(path).cues
            except MultitoolError as error:
                why = str(error)
            except OSError as error:
                why = str(file_problem(error) or texts.UNREADABLE.format(name=path.name))
            self._tell(self.worded, entry, path, found, why)
        threading.Thread(target=read, name='frames-words', daemon=True).start()

    def copy(self, clip, seconds: float):
        """The picture of this moment, exactly and with all its pixels."""
        def make():
            picture = None
            try:
                picture = strip.image(frames.still(clip, seconds, max_width=clip.video.width, max_height=clip.video.height,
                                                   cancel=self._cancel)).copy()
            except (MultitoolError, OSError):
                pass
            self._tell(self.copied, picture)
        threading.Thread(target=make, name='frames-copy', daemon=True).start()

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
            if clip is None or not clip.seconds:
                continue
            if clip.video is None:
                if clip.covers and (cover := cover_of(clip, 2 * PICTURE_HEIGHT, self._cancel)) is not None:
                    self._tell(self.pictured, entry, cover)
                continue
            try:
                made = frames.small(clip, clip.seconds * AT, height=PICTURE_HEIGHT, cancel=self._cancel)
                if made is not None:
                    self._tell(self.pictured, entry, strip.image(made))
            except (MultitoolError, OSError):       # stopped, or no ffmpeg: the place stays empty
                continue

    def _read(self, entry, cancel, signal, words: bool = False):
        clip, why, gone = None, '', False
        try:
            gone = not entry.path.is_file()
            if gone:
                why = texts.GONE.format(name=entry.name)
            else:
                clip = early.take(entry.path, cancel) or media.read(entry.path, cancel=cancel)
                if words and clip.video is not None:
                    found = beside(entry.path)
                    entry.words = [path for path in entry.words if path not in found and path.is_file()] + found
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


def cover_of(clip, side: int, cancel) -> QImage | None:
    """The picture that comes with a song, no larger than this."""
    try:
        data = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-protocol_whitelist', 'file,pipe', '-i', str(clip.path), '-map',
                         f'0:{clip.covers[0]}', '-frames:v', '1', '-vf', f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease",
                         '-c:v', 'png', '-f', 'image2pipe', '-'], cancel=cancel, check=False, text=False, timeout=20).stdout
    except (MultitoolError, OSError):               # stopped, or no ffmpeg
        return None
    picture = QImage.fromData(data)
    return None if picture.isNull() else picture

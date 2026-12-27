"""The strip of separate frames that stands for a video on every page, and the pictures in it.

A clip's pictures are made by a few background threads all clips share, kept in memory only, and forgotten when no page
holds the clip's ``Frames`` any more.
"""
from __future__ import annotations

import atexit
import itertools
import threading
import time
import weakref
from typing import NamedTuple

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QScrollArea, QWidget

from . import frames as pictures
from . import motion, theme
from .errors import Cancelled, MultitoolError
from .proc import CancelToken

HEIGHT = 74                         # a wide frame, about: its width is fitted so that the row ends at the margin
WIDE, UPRIGHT = 16 / 9, 9 / 16      # the two shapes of a frame
FEWEST = 4
_SHARPEST = 2.5                     # beyond this many pixels per point a strip gains nothing
HEAD = 11                       # px: the round head of a playhead (``playhead``)
MOST_MEMORY = 256 * 1024 * 1024     # all pictures of all clips together
_FADES = 1 / 60                     # s between two paintings while a picture fades in: it stands still, and long lists have many strips
_COARSE = 4                         # every fourth picture first, so that something shows quickly


def layout(width: float, upright: bool, gives: float = 0.0) -> tuple[int, float, float]:
    """How many separate frames fit side by side, and a frame's width and height: the last one ends at the margin. An
    upright clip gets more and narrower ones of the same height. ``gives``: what ``bar_room`` says."""
    count, wide = _fitted(width - gives, WIDE)
    high = wide / WIDE
    if upright:
        count, wide = _fitted(width - gives, UPRIGHT)
    return count, wide + gives / count, high


def bar_room(widget: QWidget) -> float:
    """How much wider a widget in a scrolling list is now than it is beside the scroll bar. The height of its frames is counted
    without that: rows that grow when the bar goes would bring it back, and so on without an end."""
    area = widget.parentWidget()
    while area is not None and not isinstance(area, QScrollArea):
        area = area.parentWidget()
    if area is None or area.widget() is None:
        return 0.0
    bar = area.verticalScrollBar().sizeHint().width()       # (the list's own width: the viewport's is still the old one while the bar comes)
    return min(bar, max(0, area.widget().width() - (area.width() - 2 * area.frameWidth() - bar)))


def _fitted(width: float, shape: float) -> tuple[int, float]:
    count = max(FEWEST, round((width + theme.GAP) / (HEIGHT * shape + theme.GAP)))
    return count, max(1.0, (width - theme.GAP * (count - 1)) / count)


# ----- the pictures of one clip -----

class Shown(NamedTuple):
    """One frame's picture, in colour and in grey, and how far it has faded in over the one that stood there (or over none)."""
    pair: tuple[QImage, QImage]
    opacity: float = 1.0
    under: tuple[QImage, QImage] | None = None


class Frames(QObject):
    """The pictures of one clip, at equal steps from its start to its end. Use ``Frames.of(clip)``, from the window's
    thread only."""
    ready = Signal()            # more pictures have arrived

    _known: weakref.WeakValueDictionary = weakref.WeakValueDictionary()

    @classmethod
    def of(cls, clip) -> Frames:
        """The same object for everyone who shows this clip. It lives as long as somebody holds it."""
        key = str(clip.path), clip.signature
        found = cls._known.get(key)
        if found is None:
            found = cls._known[key] = cls(clip)
        return found

    def __init__(self, clip):
        super().__init__()
        self.clip = clip
        self._reel = _Reel(clip)
        self._asked = None
        self._came: dict[float, tuple] = {}         # those fading in: part of the clip -> (when it came, what stood there)
        self._painted = 0.0
        _queue.join(self._reel, self)

    def _comes(self, part: float, under):
        """One more picture is there: it fades in, over the one that stood there until now."""
        if not motion.enabled():
            self._reel.unseen.pop(part, None)
            self.ready.emit()
            return
        self._came[part] = time.perf_counter(), under
        self._reel.unseen.pop(part, None)
        motion.tween(self, 'come', 0.0, 1.0, self._fade, duration=motion.QUICK, done=self._all_there)

    def _fade(self, _part: float):
        now = time.perf_counter()
        if now - self._painted >= _FADES:
            self._painted = now
            self.ready.emit()

    def _all_there(self):
        self._came.clear()
        self.ready.emit()

    def want(self, count: int, upright: bool):
        """Load ``count`` pictures, unless they are there or on their way. Cheap: may be called with every paint."""
        if self.clip.video is None or not self.clip.seconds:
            return
        asked = count, self._height(upright)
        if asked != self._asked or self._reel.lost:
            self._asked = asked
            _queue.load(self._reel, *asked)

    def _height(self, upright: bool) -> int:
        """Enough to fill a frame on the sharpest screen, also when the clip is narrower than the frame."""
        shape = self.clip.video.width / self.clip.video.height
        app = QGuiApplication.instance()
        ratio = min(_SHARPEST, app.devicePixelRatio() if app else 1.0)
        return round((HEIGHT + 2) * ratio * max(1.0, (UPRIGHT if upright else WIDE) / shape))

    def at(self, part: float) -> tuple[QImage, QImage] | None:
        """The picture at this part of the clip (0 to 1), in colour and in grey, or None while it is not there."""
        return self._reel.nearest(part)

    def look(self, part: float) -> Shown | None:
        """``at``, on its way in."""
        pair = self.at(part)
        if pair is None or pair is not self._reel.found.get(part):
            return None if pair is None else Shown(pair)
        if part in self._reel.unseen and motion.enabled():      # it came this moment: painted in full now, it would vanish again and fade in
            return Shown(pair, 0.0, self._reel.unseen.get(part))
        came, under = self._came.get(part, (None, None))
        if came is None:
            return Shown(pair)
        return Shown(pair, min(1.0, (time.perf_counter() - came) * 1000 / motion.QUICK), under)

    def drop(self):
        """Stop loading (the clip is out of sight). What is there stays; ``want`` goes on from here."""
        self._asked = None
        _queue.stop(self._reel)


class _Reel:
    """What the background threads know of a clip: no Qt object, so none can end in the wrong thread."""

    def __init__(self, clip):
        self.clip = clip
        self.count = 0
        self.height = 0
        self.waiting: list[tuple[int, float]] = []          # (round, part of the clip)
        self.found: dict[float, tuple[QImage, QImage]] = {}
        self.unseen: dict[float, tuple[QImage, QImage] | None] = {}     # found, but not told yet: part -> what stood there
        self.cancel = CancelToken()
        self.used = 0                                       # when it was last looked at: the oldest go first
        self.bytes = 0
        self.lost = False                                   # pictures were taken out to save memory

    def nearest(self, part: float) -> tuple[QImage, QImage] | None:
        self.used = next(_clock)
        return _nearest(self.found, part, self.count)


def _nearest(found: dict, part: float, count: int) -> tuple[QImage, QImage] | None:
    """After the window changed its width, the old pictures stand in; a neighbour's picture never does."""
    if not found or not count:
        return None
    best = min(found, key=lambda other: abs(other - part))
    return found[best] if abs(best - part) <= 0.75 / count else None


_clock = itertools.count(1)


class _Queue:
    """Makes the pictures of all clips, a few at the same time. Its threads end when nothing is left to do."""

    def __init__(self):
        self._lock = threading.RLock()
        self._reels: list[_Reel] = []           # those with something to load, first come first served
        self._all: weakref.WeakSet = weakref.WeakSet()
        self._threads: set[threading.Thread] = set()
        self._bell = None

    def join(self, reel: _Reel, owner: Frames):
        if self._bell is None:
            self._bell = _Bell()
        self._bell.listen(reel, owner)
        self._all.add(reel)
        weakref.finalize(owner, self.stop, reel).atexit = False

    def load(self, reel: _Reel, count: int, height: int):
        parts = [(number + 0.5) / count for number in range(count)]
        with self._lock:
            self._halt(reel)
            here = set(reel.found) if height <= reel.height else set()     # on a sharper screen all are made again
            reel.count, reel.height, reel.lost = count, height, False
            reel.waiting = sorted((0 if number % _COARSE == _COARSE // 2 else 1, part)
                                  for number, part in enumerate(parts) if part not in here)
            if not reel.waiting:
                return
            self._reels.append(reel)
            while len(self._threads) < pictures.SIDE_BY_SIDE:
                thread = threading.Thread(target=self._work, name=f'frames-{len(self._threads) + 1}', daemon=True)
                self._threads.add(thread)
                thread.start()

    def _halt(self, reel: _Reel):
        reel.waiting = []
        reel.cancel.cancel()
        reel.cancel = CancelToken()
        if reel in self._reels:
            self._reels.remove(reel)

    def stop(self, reel: _Reel):
        with self._lock:
            self._halt(reel)

    def close(self, seconds: float = 3.0):
        """The app closes: end the programs and wait for the threads."""
        with self._lock:
            for reel in list(self._all):
                reel.lost = reel.lost or bool(reel.waiting)     # ``want`` would go on from here
                self._halt(reel)
            threads = list(self._threads)
        for thread in threads:
            thread.join(seconds)

    def _next(self):
        """The next picture to make: every clip's first few come before any clip's rest. None: nothing is left."""
        with self._lock:
            if not self._reels:
                self._threads.discard(threading.current_thread())
                return None
            reel = min(self._reels, key=lambda reel: reel.waiting[0][0])
            part = reel.waiting.pop(0)[1]
            if not reel.waiting:
                self._reels.remove(reel)
            return reel, part, reel.count, reel.height, reel.cancel

    def _work(self):
        try:
            self._make_all()
        finally:                                # also after a bug: the next clip gets a new thread
            with self._lock:
                self._threads.discard(threading.current_thread())

    def _make_all(self):
        while (motion.let_pass(), task := self._next())[1]:
            reel, part, count, height, cancel = task
            try:
                clip = reel.clip
                seconds = pictures.strip_times(clip.seconds, count)[round(part * count - 0.5)]
                picture = pictures.small(clip, seconds, height=height, cancel=cancel)
            except (Cancelled, MultitoolError, OSError):   # stopped, or no ffmpeg: the page says so
                continue
            if picture is not None:
                self._keep(reel, part, count, cancel, image(picture))

    def _keep(self, reel: _Reel, part: float, count: int, cancel: CancelToken, colour: QImage):
        grey = colour.convertToFormat(QImage.Format.Format_Grayscale8)
        with self._lock:
            if cancel.cancelled:
                return
            found = {other: pair for other, pair in reel.found.items() if other != part}
            found[part] = colour, grey
            under = _nearest(reel.found, part, count)
            if not reel.waiting:                # complete: those of another width are not needed any more
                wanted = {(number + 0.5) / reel.count for number in range(reel.count)}
                found = {other: pair for other, pair in found.items() if other in wanted}
            reel.unseen[part] = under           # until the window's thread has heard of it (``Frames._comes``)
            reel.found = found                  # replaced, never changed: the window reads it without waiting
            reel.bytes = sum(one.sizeInBytes() for pair in found.values() for one in pair)
            self._make_room(reel)
        self._bell.rang.emit(reel, part, under)

    def _make_room(self, keep: _Reel):
        """Forget the pictures of the clips that were not looked at for the longest time; ``want`` loads them again."""
        total = sum(reel.bytes for reel in self._all)
        for reel in sorted(self._all, key=lambda reel: reel.used):
            if total <= MOST_MEMORY:
                break
            if reel is not keep and reel.bytes:
                total -= reel.bytes
                reel.found, reel.bytes, reel.lost = {}, 0, True


class _Bell(QObject):
    """Carries "a picture is there" from the background threads to the window's thread. It outlives every ``Frames``, so
    no thread ever holds or signals one that may be gone."""
    rang = Signal(object, float, object)

    def __init__(self):
        super().__init__()
        self._owners = weakref.WeakKeyDictionary()
        self.rang.connect(self._pass_on, Qt.ConnectionType.QueuedConnection)
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(stop_all)

    def listen(self, reel: _Reel, owner: Frames):
        self._owners[reel] = weakref.ref(owner)

    def _pass_on(self, reel: _Reel, part: float, under):
        owner = self._owners.get(reel, lambda: None)()
        if owner is not None:
            owner._comes(part, under)


_queue = _Queue()
stop_all = _queue.close             # the app closes (or a test ends): stops all loading and waits for the threads
atexit.register(stop_all)


# ----- painting -----

def image(picture: pictures.Picture) -> QImage:
    """A picture from ``core.frames`` for painting (its own copy)."""
    raw = QImage(picture.rgb, picture.width, picture.height, picture.width * 3, QImage.Format.Format_RGB888)
    return raw.convertToFormat(QImage.Format.Format_RGB32)


def draw_frame(painter: QPainter, picture: QImage, target: QRectF):
    """The picture fills the target; what sticks out is cut off."""
    width, height, ratio = picture.width(), picture.height(), target.width() / target.height()
    if width / height > ratio:
        source = QRectF((width - height * ratio) / 2, 0, height * ratio, height)
    else:
        source = QRectF(0, (height - width / ratio) / 2, width, width / ratio)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(target, picture, source)
    painter.restore()


def paint(painter: QPainter, rect: QRectF, frames: Frames, *, done: float, state: str, gives: float = 0.0):
    """The row of frames, and nothing beside it but the 2 px border just outside the frame that is worked on (red) or
    where it failed (amber). ``state``: 'waiting', 'working', 'done', 'failed'. ``gives``: as in ``layout``.
    Loads the pictures it needs."""
    rect, upright = QRectF(rect), bool(frames.clip.video and frames.clip.video.upright)
    count, wide, high = layout(rect.width(), upright, gives)
    frames.want(count, upright)
    done = {'waiting': 0.0, 'done': 1.0}.get(state, min(1.0, max(0.0, done)))
    for number in range(count):
        place = QRectF(rect.x() + number * (wide + theme.GAP), rect.y(), wide, high)
        _one(painter, place, frames.look((number + 0.5) / count), min(1.0, max(0.0, done * count - number)))
    if state in ('working', 'failed'):
        number = min(count - 1, int(done * count))
        pen = QPen(QColor(theme.PALETTE['live' if state == 'working' else 'warning']), theme.FRAME)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.save()
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(rect.x() + number * (wide + theme.GAP), rect.y(), wide, high).adjusted(-1, -1, 1, 1))
        painter.restore()


def playhead(painter: QPainter, x: float, top: float, high: float):
    """Where the clip is now, over a row of frames: a red line. In a look without red its shape says it: a line with dark
    sides and a round head, which no frame or edge has."""
    colours = theme.PALETTE
    line = QRectF(x - 1.5, top, 3, high)
    if not theme.look().playhead:
        painter.fillRect(line, QColor(colours['live']))
        return
    head = QRectF(x - HEAD / 2, top - 1, HEAD, HEAD)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for colour, more in (('ground', 2), ('live', 0)):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colours[colour]))
        painter.drawRoundedRect(line.adjusted(-more, 0, more, 0), 1.5 + more, 1.5 + more)
        painter.drawEllipse(head.adjusted(-more, -more, more, more))
    painter.restore()


def _one(painter: QPainter, place: QRectF, shown: Shown | None, lit: float):
    """One frame: colour as far as it is done, grey under the veil from there on."""
    if lit < 1:
        draw_shown(painter, place, shown, grey=True)
        veil = QColor(theme.PALETTE['veil'])
        veil.setAlphaF(theme.VEIL)
        painter.fillRect(place, veil)
    if lit > 0:
        painter.save()
        painter.setClipRect(QRectF(place.x(), place.y(), place.width() * lit, place.height()),
                            Qt.ClipOperation.IntersectClip)
        draw_shown(painter, place, shown)
        painter.restore()


def draw_shown(painter: QPainter, place: QRectF, shown: Shown | None, grey: bool = False):
    """A frame's picture as ``Frames.look`` gives it."""
    under = shown.under if shown is not None else None
    if shown is None or shown.opacity < 1:
        if under is None:                   # not there yet, or it cannot be read
            painter.fillRect(place, QColor(theme.PALETTE['raised']))
        else:
            draw_frame(painter, under[grey], place)
    if shown is not None:
        if shown.opacity < 1:
            painter.save()
            painter.setOpacity(painter.opacity() * shown.opacity)
            draw_frame(painter, shown.pair[grey], place)
            painter.restore()
        else:
            draw_frame(painter, shown.pair[grey], place)

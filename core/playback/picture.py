"""The widget that shows a player's picture."""
from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import theme

from . import shrink, surface
from .player import Player

_NOTHING = None, 0.0, 0.0, None         # (a large frame, the size it was painted at, the picture for that)
_LETTERS = 0.055                # how high a subtitle's letters are, as a part of the picture


def _wrapped(line: str, metrics: QFontMetricsF, width: float) -> list[str]:
    """A long line of a subtitle as several that fit."""
    made = ['']
    for word in line.split():
        longer = f'{made[-1]} {word}'.strip()
        if made[-1] and metrics.horizontalAdvance(longer) > width:
            made.append(word)
        else:
            made[-1] = longer
    return made


class Picture(QWidget):
    """The picture, fitted. What is beside it has the page's own colour; ``backdrop='stage'`` for the full screen.
    ``pauses=False``: hiding it does not pause the player (a page that shows one player in several windows sees to that
    itself). ``fast``: large videos are drawn by the graphics card while they play (``surface``)."""

    def __init__(self, player: Player, parent=None, *, backdrop: str = 'ground', pauses: bool = True, fast: bool = False):
        super().__init__(parent)
        self.player = player
        self.backdrop, self.pauses, self.fast = backdrop, pauses, fast
        self._surface: surface.Surface | None = None
        self._still: QImage | None = None
        self._under = None                  # the player's picture when the still was put over it
        self._rest_until = 0.0
        self._fitted = _NOTHING
        self.covered = 0                    # px at the lower end that something lies over: subtitles stay above it
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        player.picture_changed.connect(self._changed)
        player.subtitle_changed.connect(self._changed)

    def sizeHint(self) -> QSize:
        return QSize(640, 360)

    def show_still(self, picture: QImage | None):
        """Put this picture on top until playback moves on."""
        self._still, self._under = picture, self._now()
        self.update()

    def _now(self):
        return self.player.clip, self.player.frame, self.player.still

    def _changed(self):
        if self._still is not None and any(a is not b for a, b in zip(self._under, self._now())):
            self._still = None
        if self._fitted[0] is not self.player.frame:
            self._fitted = _NOTHING             # a picture that is kept holds the memory of its whole video
        if self._by_surface():
            if self._surface is None:
                self._surface = surface.Surface(self)
            self._surface.show_frame(self.player.frame, self.place(), self.player.subtitle)
            return
        if self._surface is not None and self._surface.shown:
            self.repaint()                      # first what lies under it, so that nothing flashes
            self._surface.hide()
        # Turning a large picture into colours takes the window's own time. After each one it rests for as long (half
        # as long after a quick one), so the app stays quick and only the picture gets fewer frames.
        if not self.player.playing or time.perf_counter() >= self._rest_until:
            self.update()

    def _by_surface(self) -> bool:
        track = self.player.clip.video if self.player.clip is not None else None
        return (self.fast and self.player.playing and self.isVisible() and track is not None
                and track.width * track.height >= surface.LARGE and self.player.frame is not None
                and self._still is None and self.player.still is None)

    def shown(self) -> QImage | None:
        """The picture on the screen now, with all its pixels."""
        return self._picture(lambda frame: None)

    def _picture(self, fitted) -> QImage | None:
        """``fitted(frame)``: a quicker way to a picture that is large enough, or None."""
        picture = self._still or self.player.still
        if picture is None and self.player.frame is not None:
            begun = time.perf_counter()
            quick = fitted(self.player.frame)
            picture = quick or self.player.frame.toImage()
            now = time.perf_counter()
            self._rest_until = now + (now - begun) / (2 if quick else 1)
        return None if picture is None or picture.isNull() else picture

    def _fit(self, frame) -> QImage | None:
        """A large frame as large as it is painted."""
        ratio, place = self.devicePixelRatioF(), self.place()
        wide, high = place.width() * ratio, place.height() * ratio
        if self._fitted[0] is not frame or self._fitted[1:3] != (wide, high):
            self._fitted = frame, wide, high, shrink.small(frame, wide, high)
        return self._fitted[3]

    def place(self) -> QRectF:
        """Where the picture lies in the widget."""
        clip = self.player.clip
        if clip is None or clip.video is None:
            return QRectF()
        shape = clip.video.width / clip.video.height
        width = min(self.width(), self.height() * shape)
        height = width / shape
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.PALETTE[self.backdrop]))
        picture = self._picture(self._fit)
        if picture is not None and not self.place().isEmpty():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self.place(), picture)
        if self.player.subtitle and not self.place().isEmpty():
            self._write(painter, self.player.subtitle)

    def _write(self, painter: QPainter, words: str):
        """Subtitles: light letters with a dark outline, which can be read on any picture."""
        place = self.place()
        font = theme.font(max(theme.SMALL, round(min(place.height() * _LETTERS, place.width() * _LETTERS))), 500)
        metrics, lines = QFontMetricsF(font), []
        for line in words.splitlines():
            lines += _wrapped(line, metrics, place.width() * 0.9)
        path = QPainterPath()
        y = min(place.bottom(), self.height() - self.covered) - place.height() * 0.04 - metrics.descent()
        for line in reversed(lines):
            path.addText(QPointF(place.center().x() - metrics.horizontalAdvance(line) / 2, y), font, line)
            y -= metrics.height()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outline = QPen(QColor(theme.DARK['stage']), max(2.0, font.pixelSize() / 7))
        outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.strokePath(path, outline)
        painter.fillPath(path, QColor(theme.DARK['text']))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._say_size()

    def showEvent(self, event):
        super().showEvent(event)
        self._say_size()                        # a player can have several of these: the one seen last counts

    def _say_size(self):
        ratio = self.devicePixelRatioF()
        self.player.sharp = max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio))

    def hideEvent(self, event):
        super().hideEvent(event)
        if self.pauses and not event.spontaneous():     # another page was opened; a minimized window plays on
            self.player.pause()

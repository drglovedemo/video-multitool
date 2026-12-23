"""The widget that shows a player's picture."""
from __future__ import annotations

import time

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import theme

from .player import Player


class Picture(QWidget):
    """The picture, fitted. What is beside it has the page's own colour; ``backdrop='stage'`` for the full screen."""

    def __init__(self, player: Player, parent=None, *, backdrop: str = 'ground'):
        super().__init__(parent)
        self.player = player
        self.backdrop = backdrop
        self._still: QImage | None = None
        self._under = None                  # the player's picture when the still was put over it
        self._rest_until = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        player.picture_changed.connect(self._changed)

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
        # Turning a 4K picture into colours takes the window's own time. After each one it rests for as long, so the
        # app stays quick and only the picture gets fewer frames.
        if not self.player.playing or time.perf_counter() >= self._rest_until:
            self.update()

    def shown(self) -> QImage | None:
        """The picture on the screen now."""
        picture = self._still or self.player.still
        if picture is None and self.player.frame is not None:
            begun = time.perf_counter()
            picture = self.player.frame.toImage()
            now = time.perf_counter()
            self._rest_until = now + (now - begun)
        return None if picture is None or picture.isNull() else picture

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
        picture = self.shown()
        if picture is not None and not self.place().isEmpty():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self.place(), picture)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        ratio = self.devicePixelRatioF()
        self.player.sharp = max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio))

    def hideEvent(self, event):
        super().hideEvent(event)
        if not event.spontaneous():             # another page was opened; a minimized window plays on
            self.player.pause()

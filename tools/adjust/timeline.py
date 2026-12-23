"""The whole video as a row of frames with a line where it is; click or drag to go there. While it is saved, the row shows
how far that is."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import strip, theme

from . import texts

_LINE = 3               # px
_OVER = 5               # px the line reaches past the frames


class Timeline(QWidget):
    went = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(texts.STRIP)
        self.setAccessibleDescription(texts.STRIP_HELP)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clip = self.frames = None
        self.now = 0.0
        self.done: float | None = None          # percent saved; None: not saving
        self.setFixedHeight(90)

    def set_clip(self, clip):
        self.release()
        self.clip, self.now = clip, 0.0
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self._fit()
        self.update()

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_now(self, seconds: float):
        if seconds != self.now:
            self.now = seconds
            self.update()

    def show_progress(self, percent: float | None):
        if percent != self.done:
            self.done = percent
            self.update()

    def _inside(self) -> float:
        return max(1.0, self.width() - 2 * theme.SIDE)

    def _fit(self):
        if self.clip is not None:
            high = strip.layout(self._inside(), self.clip.video.upright)[2]
            self.setFixedHeight(round(high) + 2 * _OVER + 12)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def paintEvent(self, _event):
        painter = QPainter(self)
        if self.frames is None:
            return
        row = QRectF(theme.SIDE, _OVER, self._inside(), self.height() - 2 * _OVER - 12)
        if self.done is not None:
            strip.paint(painter, row, self.frames, done=self.done / 100, state='working')
            return                              # the working frame's border is the only red then
        strip.paint(painter, row, self.frames, done=1.0, state='done')
        x = row.x() + min(1.0, self.now / self.clip.seconds) * row.width()
        painter.fillRect(QRectF(x - _LINE / 2, 0, _LINE, row.height() + 2 * _OVER), QColor(theme.PALETTE['live']))

    def _go(self, x: float):
        if self.clip is not None:
            self.went.emit(min(1.0, max(0.0, (x - theme.SIDE) / self._inside())) * self.clip.seconds)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._go(event.position().x())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._go(event.position().x())

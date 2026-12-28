"""While files are held over the window: a line round the open page. Which page takes them stands in the bar at the bottom."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core import motion, theme

LINE = 2                # px
INSIDE = 6              # px between the line and the edge of the page


class DropFrame(QWidget):
    def __init__(self, area: QWidget):
        super().__init__(area)
        self._shown = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setVisible(False)

    def show_on(self, on: bool):
        """Fades in and out; it may turn round half-way."""
        if on:
            self.setGeometry(self.parentWidget().rect())
            self.setVisible(True)
            self.raise_()
        elif self.isHidden():
            return
        motion.tween(self, 'frame', self._shown, float(on), self._show, duration=motion.MENU, done=None if on else self.hide)

    def _show(self, shown: float):
        self._shown = shown
        self.update()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter, edge = QPainter(self), INSIDE + LINE / 2
        painter.setOpacity(self._shown)
        painter.setPen(QPen(QColor(theme.PALETTE['text']), LINE))
        theme.box(painter, QRectF(self.rect()).adjusted(edge, edge, -edge, -edge))
        painter.end()

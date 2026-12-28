"""The whole video as a thin bar: where words are up, and where one is now. Click or drag to go there."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import strip, theme

from . import texts

HIGH, THICK = 28, 10            # px: the bar with its line, the bar alone
SIDE = 6                        # px left free at both ends, for the head of the line
STEP = 1.0                      # s an arrow key goes


class LineBar(QWidget):
    """``went``: to this second (again and again while it is dragged). ``settled``: the mouse let go, or a key was pressed."""
    went = Signal(float)
    settled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(HIGH)
        self.setMinimumWidth(120)
        self.setAccessibleName(texts.BAR)
        self.setAccessibleDescription(texts.BAR_HELP)
        self.setToolTip(texts.BAR_HELP)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.seconds = self.now = 0.0
        self.cues = ()
        self._blocks: tuple = ()        # (width it was made for, [(x, width)])
        theme.bind(self, self.update)

    def show_video(self, seconds: float):
        self.seconds = seconds
        self.show_cues(())

    def show_cues(self, cues):
        self.cues, self._blocks = cues, ()
        self.update()

    def set_now(self, seconds: float):
        if seconds != self.now:
            self.now = seconds
            self.update()

    def _wide(self) -> float:
        return max(1.0, self.width() - 2 * SIDE)

    def blocks(self) -> list[tuple[float, float]]:
        """Where words are up. Lines that touch on the screen are one block: a film has thousands."""
        if not self._blocks or self._blocks[0] != self.width():
            found, scale = [], self._wide() / self.seconds if self.seconds else 0.0
            for cue in self.cues:
                begin, end = min(cue.start, self.seconds) * scale, min(cue.end, self.seconds) * scale
                if end <= begin:
                    continue
                if found and begin - found[-1][1] < 1.0:
                    found[-1][1] = max(found[-1][1], end)
                else:
                    found.append([begin, end])
            self._blocks = self.width(), [(SIDE + begin, max(1.0, end - begin)) for begin, end in found]
        return self._blocks[1]

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter, top = QPainter(self), (HIGH - THICK) / 2
        colours = theme.PALETTE
        painter.fillRect(QRectF(SIDE, top, self._wide(), THICK), QColor(colours['selection']))
        for x, width in self.blocks():
            painter.fillRect(QRectF(x, top, width, THICK), QColor(colours['muted']))
        if self.seconds:
            strip.playhead(painter, SIDE + min(1.0, self.now / self.seconds) * self._wide(), 4, HIGH - 8)
        if self.hasFocus():
            painter.setPen(QPen(QColor(colours['text']), 2))
            theme.box(painter, self.rect().adjusted(1, 1, -1, -1))

    # ----- the mouse and the keyboard -----
    def _go(self, x: float):
        if self.seconds:
            self.went.emit(min(1.0, max(0.0, (x - SIDE) / self._wide())) * self.seconds)

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._go(event.position().x())

    def mouseMoveEvent(self, event):        # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._go(event.position().x())

    def mouseReleaseEvent(self, event):     # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.settled.emit()

    def keyPressEvent(self, event):         # noqa: N802
        by = {Qt.Key.Key_Left: -STEP, Qt.Key.Key_Right: STEP}.get(event.key())
        if by is None or not self.seconds:
            super().keyPressEvent(event)
            return
        self.went.emit(min(self.seconds, max(0.0, self.now + by)))
        self.settled.emit()

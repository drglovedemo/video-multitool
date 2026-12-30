"""The chosen picture with the frame of its new shape: what lies outside is cut off. Dragging or the arrow keys move the frame."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core import theme

from . import shapes, texts

LOWEST = 130                    # px high at least
_VEIL = 150                     # of 255: how dark what is cut off becomes
_STEP, _BIG_STEP = 0.01, 0.1    # of the way, for one arrow key (with Shift)
_EDGE = 2                       # px of room around the picture for the frame's line
_KEYS = {Qt.Key.Key_Left: -1, Qt.Key.Key_Up: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Down: 1}


class Framer(QWidget):
    placed = Signal(float)          # the frame was put somewhere else: 0 (left or top) to 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(LOWEST)
        self.setAccessibleName(texts.FRAME)
        self.setAccessibleDescription(texts.FRAME_HELP)
        self.image: QImage | None = None
        self.size_ = (1, 1)             # of the real picture, in px
        self.shape = ''
        self.place = shapes.MIDDLE
        self._held = None               # (where the mouse took hold, the place at that moment)
        theme.bind(self, self.update)

    # ----- what is shown -----
    def show_picture(self, picture: Image.Image | None):
        """A small copy of the picture; None while there is none."""
        self.image = None
        if picture is not None:
            data = picture.convert('RGBA')
            self.image = QImage(data.tobytes(), data.width, data.height, 4 * data.width, QImage.Format.Format_RGBA8888).copy()
        self.update()

    def show_frame(self, size: tuple[int, int], shape_: str, place: float):
        if size != self.size_ or shape_ != self.shape:
            self._held = None
        if self._held is None:
            self.size_, self.shape, self.place = size, shape_, place
        movable = self.movable()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if movable else Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.SizeAllCursor) if movable else self.unsetCursor()
        self.update()

    def movable(self) -> bool:
        return self.part() is not None

    def part(self):
        return shapes.part(self.size_, self.shape, self.place)

    def picture_rect(self) -> QRectF:
        room = QRectF(self.rect()).adjusted(_EDGE, _EDGE, -_EDGE, -_EDGE)
        scale = min(room.width() / self.size_[0], room.height() / self.size_[1])
        wide, high = self.size_[0] * scale, self.size_[1] * scale
        return QRectF(room.x() + (room.width() - wide) / 2, room.y() + (room.height() - high) / 2, wide, high)

    def frame_rect(self) -> QRectF:
        whole, part = self.picture_rect(), self.part()
        if part is None:
            return whole
        scale = whole.width() / self.size_[0]
        return QRectF(whole.x() + part[0] * scale, whole.y() + part[1] * scale, (part[2] - part[0]) * scale, (part[3] - part[1]) * scale)

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        if self.image is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        whole, frame = self.picture_rect(), self.frame_rect()
        painter.drawImage(whole, self.image)
        if not self.movable():
            return
        veil = QColor(Qt.GlobalColor.black)                             # over a picture: the same in light and dark
        veil.setAlpha(_VEIL)
        if frame.width() < whole.width():
            painter.fillRect(QRectF(whole.left(), whole.top(), frame.left() - whole.left(), whole.height()), veil)
            painter.fillRect(QRectF(frame.right(), whole.top(), whole.right() - frame.right(), whole.height()), veil)
        else:
            painter.fillRect(QRectF(whole.left(), whole.top(), whole.width(), frame.top() - whole.top()), veil)
            painter.fillRect(QRectF(whole.left(), frame.bottom(), whole.width(), whole.bottom() - frame.bottom()), veil)
        for colour, width in ((Qt.GlobalColor.black, 3), (Qt.GlobalColor.white, 1)):        # seen on any picture
            painter.setPen(QPen(QColor(colour), width))
            painter.drawRect(frame)
        if self.hasFocus():
            painter.setPen(QPen(QColor(theme.PALETTE['text']), theme.FRAME, Qt.PenStyle.DotLine))
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))

    # ----- moving the frame -----
    def _way(self) -> tuple[float, bool]:
        """How many px the frame can go, and whether it goes sideways."""
        whole, frame = self.picture_rect(), self.frame_rect()
        sideways = frame.width() < whole.width()
        return (whole.width() - frame.width() if sideways else whole.height() - frame.height()), sideways

    def mousePressEvent(self, event):       # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.image is not None and self.movable() \
                and self.picture_rect().contains(event.position()):
            self._held = event.position(), self.place

    def mouseMoveEvent(self, event):        # noqa: N802
        if self._held is None:
            return
        way, sideways = self._way()
        moved = event.position() - self._held[0]
        self.place = min(1.0, max(0.0, self._held[1] + (moved.x() if sideways else moved.y()) / max(1.0, way)))
        self.update()

    def mouseReleaseEvent(self, _event):    # noqa: N802
        if self._held is not None:
            before, self._held = self._held[1], None
            if self.place != before:
                self.placed.emit(self.place)

    def keyPressEvent(self, event):         # noqa: N802
        way = _KEYS.get(event.key())
        if way is None or self.image is None or not self.movable():
            super().keyPressEvent(event)
            return
        step = _BIG_STEP if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else _STEP
        place = min(1.0, max(0.0, round(self.place + way * step, 4)))
        if place != self.place:
            self.place = place
            self.update()
            self.placed.emit(place)

    def focusInEvent(self, event):          # noqa: N802
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):         # noqa: N802
        super().focusOutEvent(event)
        self.update()

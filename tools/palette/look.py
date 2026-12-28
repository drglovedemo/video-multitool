"""What the page shows: the picture, the swatches under it, and the line that says what happened."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.emptypage import EmptyArea

from . import texts
from .colours import Colour

SWATCH_HIGH = 112       # px: the colour, its code and its share
BLOCK_HIGH = 68
SWATCH_WIDEST = 220
MOST = 10               # swatches


class Stage(QWidget):
    """The picture as large as the room allows; what to drop here while there is none. A click opens a file then."""

    clicked = Signal()

    def __init__(self, drop: str, does: str, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.image: QImage | None = None
        self.area = EmptyArea(drop, does)
        self.words = self.area.words
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.area)
        self.say()

    def say(self, words: str = ''):
        """No picture: the drop words, or others in their place."""
        self.image = None
        self.area.say(words)
        self.area.setVisible(True)
        self.setAccessibleName(self.words.text())
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def show_picture(self, picture: Image.Image, name: str):
        data = picture.convert('RGBA')
        self.image = QImage(data.tobytes(), data.width, data.height, data.width * 4, QImage.Format.Format_RGBA8888).copy()
        self.area.setVisible(False)
        self.setAccessibleName(name)
        self.unsetCursor()
        self.update()

    def shown_rect(self) -> QRect:
        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2, size.width(), size.height())

    def paintEvent(self, event):        # noqa: N802
        super().paintEvent(event)
        if self.image is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(self.shown_rect(), self.image)

    def mouseReleaseEvent(self, event):     # noqa: N802
        if self.image is None and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class Swatch(QPushButton):
    """One colour: a block of it, its code and its share. A click copies the code. A push button, as every button of
    the app is, but it paints itself."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.colour: Colour | None = None
        self.share = 0
        self.setFixedHeight(SWATCH_HIGH)
        self.setMaximumWidth(SWATCH_WIDEST)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        theme.bind(self, self.update)

    def set_colour(self, colour: Colour, share: int):
        self.colour, self.share = colour, share
        words = texts.COPY_ONE.format(code=colour.code)
        self.setToolTip(words)
        self.setAccessibleName(f'{words}, {texts.SHARE.format(count=share)}')
        self.update()

    def sizeHint(self) -> QSize:        # noqa: N802
        return QSize(80, SWATCH_HIGH)

    def paintEvent(self, _event):       # noqa: N802
        if self.colour is None:
            return
        painter = QPainter(self)
        block = QRectF(0.5, 0.5, self.width() - 1, BLOCK_HIGH - 1)
        theme.fill(painter, block, QColor(*self.colour.rgb).name())
        ringed = self.hasFocus() or self.underMouse()
        painter.setPen(QPen(QColor(theme.PALETTE['text' if ringed else 'edge']), 2 if self.hasFocus() else 1))
        theme.box(painter, block)
        painter.setFont(theme.font(theme.SMALL, mono=True))
        painter.setPen(QColor(theme.PALETTE['text']))
        painter.drawText(QRect(0, BLOCK_HIGH + 6, self.width(), 18), Qt.AlignmentFlag.AlignLeft, self.colour.code)
        painter.setPen(QColor(theme.PALETTE['muted']))
        painter.drawText(QRect(0, BLOCK_HIGH + 24, self.width(), 18), Qt.AlignmentFlag.AlignLeft,
                         texts.SHARE.format(count=self.share))


class Swatches(QWidget):
    picked = Signal(str)        # the code of the colour that was clicked

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.all = [Swatch() for _ in range(MOST)]
        for swatch in self.all:
            swatch.setVisible(False)
            swatch.clicked.connect(lambda _checked=False, swatch=swatch: self.picked.emit(swatch.colour.code))
            row.addWidget(swatch, 1)
        row.addStretch(0)

    def show_colours(self, colours: list[Colour], shares: list[int]):
        for number, swatch in enumerate(self.all):
            if number < len(colours):
                swatch.set_colour(colours[number], shares[number])
            swatch.setVisible(number < len(colours))
        self.setVisible(bool(colours))

    def shown_ones(self) -> list[Swatch]:
        return [swatch for swatch in self.all if not swatch.isHidden()]

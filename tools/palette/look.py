"""What the page shows: the picture, the swatches under it, and the line that says what happened."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.icons import line_icon
from core.widgets import button, label, set_role

from . import texts
from .colours import Colour

SWATCH_HIGH = 112       # px: the colour, its code and its share
BLOCK_HIGH = 68
SWATCH_WIDEST = 220
MOST = 10               # swatches
SIGN = 16


class Stage(QFrame):
    """The picture as large as the room allows; words in its place while there is none."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty('role', 'drop')
        self.setMinimumHeight(180)
        self.image: QImage | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        self.words = label('', 'big_title', wrap=True)
        self.words.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.words)

    def say(self, words: str):
        self.image = None
        self.words.setText(words)
        self.words.setVisible(True)
        self.setProperty('role', 'drop')
        self._restyle()
        self.setAccessibleName(words)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def show_picture(self, picture: Image.Image, name: str):
        data = picture.convert('RGBA')
        self.image = QImage(data.tobytes(), data.width, data.height, data.width * 4, QImage.Format.Format_RGBA8888).copy()
        self.words.setVisible(False)
        self.setProperty('role', None)
        self._restyle()
        self.setAccessibleName(name)
        self.unsetCursor()
        self.update()

    def _restyle(self):
        self.style().unpolish(self)
        self.style().polish(self)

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


class StateLine(QWidget):
    """Words under the swatches: the file's name, or what just happened (a sign before it: a check mark or a warning)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.sign = QLabel()
        self.sign.setFixedWidth(SIGN)
        self.sign.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.words = label('', wrap=True)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.words.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.show_file = button(texts.SHOW_FILE, role='outlined')
        row.addWidget(self.sign)
        row.addWidget(self.words, 1)
        row.addWidget(self.show_file)
        self._icon = ''
        theme.bind(self, self._draw)
        self.say('')

    def say(self, words: str, icon: str = '', role: str | None = None, show_file: bool = False):
        self.words.setText(words)
        set_role(self.words, role)
        self._icon = icon
        self.sign.setVisible(bool(icon))
        self._draw()
        self.show_file.setVisible(show_file)

    def _draw(self):
        if self._icon:
            colour = theme.PALETTE['warning' if self._icon == 'warning' else 'text']
            self.sign.setPixmap(line_icon(self._icon, colour, SIGN))
        else:
            self.sign.clear()

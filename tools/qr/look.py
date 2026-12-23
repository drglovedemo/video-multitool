"""What the page shows of the code itself: the preview, the two colours, the logo, and the lines under them."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QColorDialog, QFrame, QHBoxLayout, QLabel, QSizePolicy, QStackedWidget, QVBoxLayout,
                               QWidget)

from core import theme
from core.icons import line_icon
from core.widgets import button, label, set_icon, set_role

from . import texts
from .logic import BLACK, WHITE

SWATCH = 14             # px: the colour in a colour's button
SWATCH_GAP = 6          # px: between it and the words
STATE_ICON = 16
SMALLEST_PREVIEW = 180


class Picture(QWidget):
    """The code, as large and square as the room allows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image: QImage | None = None
        self.setAccessibleName(texts.PREVIEW_NAME)

    def set_picture(self, picture: Image.Image):
        data = picture.convert('RGB').tobytes()
        self.image = QImage(data, picture.width, picture.height, picture.width * 3,
                            QImage.Format.Format_RGB888).copy()
        self.update()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        if self.image is None:
            return
        side = min(self.width(), self.height())
        painter = QPainter(self)
        ratio = self.devicePixelRatioF()
        pixels = max(1, round(side * ratio))
        shown = self.image.scaled(pixels, pixels, Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
        place = QRectF(0, 0, side, side)
        painter.drawImage(place, shown)
        painter.setPen(QPen(QColor(theme.PALETTE['line']), theme.LINE))       # a white code on a light window has an edge
        painter.drawRect(place.adjusted(0.5, 0.5, -0.5, -0.5))


class Preview(QStackedWidget):
    """Either the picture of the code or, in its place, words: what is missing, or that it is being made."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.picture = Picture()
        self.place = QFrame()
        self.place.setProperty('role', 'drop')
        self.words = label('', 'dim', wrap=True)
        self.words.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.sign = QLabel()
        self.sign.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        around = QVBoxLayout(self.place)
        around.setContentsMargins(28, 16, 28, 16)
        around.addStretch(1)
        around.addWidget(self.sign)
        around.addWidget(self.words)
        around.addStretch(1)
        theme.bind(self.sign, self._draw_sign)
        self.addWidget(self.place)
        self.addWidget(self.picture)
        self.setMinimumSize(SMALLEST_PREVIEW, SMALLEST_PREVIEW)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def say(self, words: str, problem: bool = False):
        self.words.setText(words)
        self.sign.setVisible(problem)
        role = 'warning' if problem else 'dim'
        if self.words.property('role') != role:
            set_role(self.words, role)
        self.setCurrentWidget(self.place)

    def _draw_sign(self):
        self.sign.setPixmap(line_icon('warning', theme.PALETTE['warning'], STATE_ICON))

    def show_picture(self, picture: Image.Image):
        self.picture.set_picture(picture)
        self.setCurrentWidget(self.picture)

    def resizeEvent(self, event):       # noqa: N802
        side = min(event.size().width(), event.size().height())       # square, at the left like the buttons under it
        self.setContentsMargins(0, 0, event.size().width() - side, event.size().height() - side)
        super().resizeEvent(event)

    def sizeHint(self) -> QSize:        # noqa: N802
        return QSize(360, 360)

    def minimumSizeHint(self) -> QSize:     # noqa: N802
        return QSize(SMALLEST_PREVIEW, SMALLEST_PREVIEW)


def swatch(colour: str) -> QIcon:
    pixmap = QPixmap((SWATCH + SWATCH_GAP) * 2, SWATCH * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.fillRect(QRectF(0, 0, SWATCH, SWATCH), QColor(colour))
    painter.setPen(QPen(QColor(theme.PALETTE['edge']), 1))
    painter.drawRect(QRectF(0.5, 0.5, SWATCH - 1, SWATCH - 1))
    painter.end()
    return QIcon(pixmap)


class Colours(QWidget):
    """The code's colour and the background's. ``changed``: one of them is another now."""
    changed = Signal()

    def __init__(self, dark: str, light: str, parent=None):
        super().__init__(parent)
        self.dark, self.light = dark, light
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.dark_button = button(texts.CODE_COLOUR, lambda: self.choose('dark'), 'outlined')
        self.light_button = button(texts.BACKGROUND, lambda: self.choose('light'), 'outlined')
        self.plain = button(texts.BLACK_WHITE, lambda: self.set_colours(BLACK, WHITE))
        for one in (self.dark_button, self.light_button):
            one.setIconSize(QSize(SWATCH + SWATCH_GAP, SWATCH))
            row.addWidget(one)
        row.addWidget(self.plain)
        row.addStretch(1)
        theme.bind(self, self._show)

    def choose(self, which: str):
        titles = {'dark': texts.CHOOSE_CODE_COLOUR, 'light': texts.CHOOSE_BACKGROUND}
        chosen = QColorDialog.getColor(QColor(getattr(self, which)), self, titles[which])
        if chosen.isValid():
            self.set_colours(**{'dark': self.dark, 'light': self.light, which: chosen.name()})

    def set_colours(self, dark: str, light: str):
        if (dark, light) != (self.dark, self.light):
            self.dark, self.light = dark, light
            self._show()
            self.changed.emit()

    def _show(self):
        for one, what, colour in ((self.dark_button, texts.CODE_COLOUR, self.dark),
                                  (self.light_button, texts.BACKGROUND, self.light)):
            one.setIcon(swatch(colour))
            words = texts.COLOUR_NAME.format(what=what, colour=colour)
            one.setToolTip(words)
            one.setAccessibleName(words)
        self.plain.setVisible((self.dark, self.light) != (BLACK, WHITE))


class ShortLabel(QLabel):
    """One line, shortened in the middle to what fits; the whole words are in its tooltip."""

    def __init__(self, role: str = 'dim', parent=None):
        super().__init__(parent)
        self.setProperty('role', role)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (it can be any width)
        return QSize(40, super().minimumSizeHint().height())

    def is_cut(self) -> bool:
        return self.fontMetrics().horizontalAdvance(self.text()) > self.contentsRect().width()

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        painter.setPen(QColor(theme.PALETTE['muted']))
        shown = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideMiddle, self.contentsRect().width())
        painter.drawText(self.contentsRect(), Qt.AlignmentFlag.AlignVCenter, shown)


class LogoRow(QWidget):
    """"Add logo…", or the logo's name with a cross that takes it off."""

    def __init__(self, add, remove, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.add = button(texts.ADD_LOGO, add, 'outlined')
        self.name = ShortLabel()
        self.remove = button('', remove, 'icon', texts.REMOVE_LOGO)
        self.remove.setAccessibleName(texts.REMOVE_LOGO)
        set_icon(self.remove, 'close', STATE_ICON)
        row.addWidget(self.add)
        row.addWidget(self.name)
        row.addWidget(self.remove)
        row.addStretch(1)
        self.show_logo('')

    def show_logo(self, name: str, reading: bool = False):
        words = texts.LOGO_READING if reading else texts.LOGO_IS.format(name=name) if name else ''
        self.name.setText(words)
        self.name.setToolTip(words)
        self.name.setVisible(bool(words))
        self.remove.setVisible(bool(name) and not reading)


class StateLine(QWidget):
    """A line with a sign and words: a check mark for what is well, a warning sign in amber for what needs attention."""

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.sign = QLabel()
        self.sign.setFixedWidth(STATE_ICON)
        self.sign.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.words = label('', wrap=True)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.words.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.show_file = button(texts.SHOW_FILE, role='outlined')
        self.show_file.setVisible(False)
        row.addWidget(self.sign, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.words, 1)
        row.addWidget(self.show_file, 0, Qt.AlignmentFlag.AlignTop)
        self._icon, self._role = '', ''
        theme.bind(self, self._draw)

    def say(self, words: str, icon: str = '', role: str = '', show_file: bool = False):
        """``icon``: 'check', 'warning' or ''. ``role``: 'warning' or 'dim'. No words: the line is not there."""
        self.words.setText(words)
        if role != self._role:
            self._role = role
            set_role(self.words, role)
        self._icon = icon
        self._draw()
        beside = self.show_file.sizeHint().height() if show_file else 0      # the button makes the line taller:
        self.sign.setMinimumHeight(beside)                                  # the sign stays level with the words
        self.sign.setAlignment((Qt.AlignmentFlag.AlignVCenter if show_file else Qt.AlignmentFlag.AlignTop)
                               | Qt.AlignmentFlag.AlignHCenter)
        self.show_file.setVisible(show_file)
        self.setVisible(bool(words))

    def _draw(self):
        if not self._icon:
            self.sign.setPixmap(QPixmap())
            return
        colour = theme.PALETTE['warning' if self._icon == 'warning' else 'text']
        self.sign.setPixmap(line_icon(self._icon, colour, STATE_ICON))

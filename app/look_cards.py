"""A choice of looks (``LookCards``; Settings shows it, and any other window can): a card per look with a small drawing of the
app in it, its name and a few words. The drawing is a window of 700 x 440 px at a smaller scale: every colour, corner and height
comes from the look itself (``core.looks.Look``), so it follows when one of them changes. It is light or dark like the app; the
card around it is drawn in the look that is on.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QRadioButton, QSizePolicy, QWidget

from core import icons, looks, motion, theme
from core.style import draw_mark
from core.widgets import SettingRow, tab_focus

from . import bars, texts

WINDOW = QSize(700, 440)            # px: the window that is drawn small
SMALLEST, WIDEST = 230, 300         # px: how wide a card may be; below two of the smallest they stand under each other
BETWEEN = 8                         # px between two cards, beside the room of their keyboard rings
MARGIN = 4                          # px round a card, for the keyboard's ring
PAD = 12                            # px beside a card's words
# What the drawing shows. Words are bars: their lengths, px
PAGES = ((52, 'arrows-left-right'), (36, 'scissors'), (68, 'music-notes'), (46, 'images'), (56, 'monitor-play'))
CHOICE = (78, 66, 72)
PICTURE = 23                        # px: a page's picture, larger than the real one: at 16 px nothing of it would be left
FRAMES = 5
ROWS = ((60, 150, 5), (34, 118, 2.6), (44, 176, 0))        # a video: its state, its name, how many frames are done


class _Window:
    """The small window: measures in the px of the real one, painted at ``scale`` on whole pixels."""

    def __init__(self, painter: QPainter, place: QRectF, look: looks.Look, mode: str):
        self.painter, self.place, self.look, self.mode = painter, place, look, mode
        self.p, self.bar = look.palette(mode), bars.KINDS[look.bar]
        self.scale = place.width() / WINDOW.width()

    def box(self, x: float, y: float, wide: float, high: float) -> QRectF:
        left, top = round(x * self.scale), round(y * self.scale)
        return QRectF(self.place.left() + left, self.place.top() + top, max(1, round((x + wide) * self.scale) - left),
                      max(1, round((y + high) * self.scale) - top))

    def fill(self, box: QRectF, colour: str | None, corner: float = 0, rim: str | None = None):
        self.painter.setPen(QPen(QColor(rim), 1) if rim else Qt.PenStyle.NoPen)
        self.painter.setBrush(QColor(colour) if colour else Qt.BrushStyle.NoBrush)
        corner *= self.scale
        self.painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5) if rim else box, corner, corner)

    def words(self, x: float, middle: float, wide: float, colour: str, high: float = 7):
        box = self.box(x, 0, wide, high)
        box.moveTop(self.place.top() + round(middle * self.scale - box.height() / 2))
        self.fill(box, colour)

    def paint(self):
        self.fill(self.box(0, 0, WINDOW.width(), WINDOW.height()), self.p['ground'])
        self.pages()
        top = self.bar.height + 16
        self.command(top)
        self.videos(top + theme.MAIN_KEY + 14)
        self.footer()

    # ----- the bar at the top -----
    def pages(self):
        p, bar, right = self.p, self.bar, WINDOW.width()
        self.fill(self.box(0, 0, right, bar.height), p['raised'])
        x, middle, tab = bar.left, bar.top(bar.height) + bar.key / 2, None
        for number, (wide, picture) in enumerate(PAGES):
            lead = PICTURE + bars.Tabs.beside if bar.icons else 0
            pad = bars.Tabs.pad if bar.paints else 8
            whole = pad + lead + wide + pad
            colour = p['muted']
            if number == 0:
                if bar.paints:
                    tab, colour = self.box(x, bar.top(bar.height) - 4, whole, bar.height), p['text']
                    self.tab(tab)
                else:
                    self.fill(self.box(x, bar.top(bar.height), whole, bar.key), p['inverse'])
                    colour = p['on_inverse']
            if lead:
                self.picture(picture, colour, x + pad, middle)
            self.words(x + pad + lead, middle, wide, colour)
            x += whole + bar.gap
        if bar.settings_icon:
            self.picture('gear', p['muted'], right - theme.SIDE - PICTURE, middle)
        if bar.brand:
            self.words(right - theme.SIDE - 96, middle, 96, p['muted'])

    def tab(self, box: QRectF):
        """The open page's tab: one line runs along the bar and over it, and it is open towards the page."""
        low = self.box(0, 0, 1, self.bar.height).bottom() - 0.5
        left, right, top, r = box.left() + 0.5, box.right() - 0.5, box.top() + 0.5, bars.Tabs.corner * self.scale
        shape = QPainterPath(QPointF(left, low + 0.5))
        shape.lineTo(left, top + r)
        shape.quadTo(left, top, left + r, top)
        shape.lineTo(right - r, top)
        shape.quadTo(right, top, right, top + r)
        shape.lineTo(right, low + 0.5)
        self.painter.fillPath(shape, QColor(self.p['ground']))
        self.painter.setPen(QPen(QColor(self.p['edge']), 1))
        self.painter.setBrush(Qt.BrushStyle.NoBrush)
        self.painter.drawPath(shape)
        self.painter.drawLine(QPointF(self.place.left(), low), QPointF(left, low))
        self.painter.drawLine(QPointF(right, low), QPointF(self.place.right(), low))

    def picture(self, key: str, colour: str, x: float, middle: float):
        """A page's picture, about 8 px high: thin lines would break into dots there. So it is the filled one, made smaller from a large
        one with every line's share kept, and it stands on whole pixels of the screen."""
        ratio, side = self.painter.device().devicePixelRatio(), PICTURE * self.scale
        dots = max(1, round(side * ratio))
        found = icons.line_icon(key, colour, 4 * dots, filled=True)
        if found is None:
            return
        small = found.toImage().scaled(dots, dots, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        left, top = self.place.left() + x * self.scale, self.place.top() + middle * self.scale - side / 2
        self.painter.drawImage(QRectF(round(left * ratio) / ratio, round(top * ratio) / ratio, dots / ratio, dots / ratio), small)

    # ----- the page -----
    def command(self, top: float):
        """A choice with its chosen part, a key that opens a list, and the page's one action."""
        p, look, high, x = self.p, self.look, theme.MAIN_KEY, theme.SIDE
        self.fill(self.box(x, top, sum(CHOICE), high), p['hover'] if look.rims else None, look.corner_big, p['edge'])
        for number, wide in enumerate(CHOICE):
            if number == 0:
                part = self.box(x, top, wide, high)
                inset = 2 if look.rims else 1                       # a white key in its tray, or the box's own part
                self.fill(part.adjusted(inset, inset, -inset, -inset), p['inverse'], look.corner - 2 if look.corner else 0)
            self.words(x + 18, top + high / 2, wide - 36, p['text'] if number else p['on_inverse'])
            x += wide
        x += 24
        self.fill(self.box(x, top, 92, high), p['hover'], look.corner, p['edge'] if look.rims else None)
        self.words(x + 16, top + high / 2, 60, p['text'])
        x = WINDOW.width() - theme.SIDE - 108
        self.fill(self.box(x, top, 108, high), p['inverse'], look.corner_big)
        self.words(x + 26, top + high / 2, 56, p['on_inverse'], 8)

    def videos(self, top: float):
        """Three videos as rows of frames: one is done, one is being worked on, one waits."""
        p, left, right = self.p, theme.SIDE, WINDOW.width() - theme.SIDE
        wide = (right - left - (FRAMES - 1) * theme.GAP) / FRAMES
        high, end = wide * 9 / 16, WINDOW.height() - theme.FOOTER
        for (state, name, done), colours in zip(ROWS, theme.SAMPLES):
            words = p['text'] if done else p['muted']
            self.words(left, top + 6, state, words, 10 if 0 < done < FRAMES else 7)
            self.words(left + 96, top + 6, name, words)
            self.words(right - 90, top + 6, 90, p['muted'])
            top += 18
            for number in range(FRAMES):
                box = self.box(left + number * (wide + theme.GAP), top, wide, min(high, end - top))
                self.frame(box, colours, number, min(1.0, max(0.0, done - number)), high * self.scale)
            top += high + 14

    def frame(self, box: QRectF, colours: tuple, number: int, done: float, high: float):
        """A picture of the video: in colour as far as it is done, the rest grey under the veil."""
        painter = self.painter
        for start, end, finished in ((0.0, done, True), (done, 1.0, False)):
            if start == end:
                continue
            part = QRectF(box.left() + box.width() * start, box.top(), box.width() * (end - start), box.height())
            sky, far, near = colours if finished else (theme.mix(self.grey(c), self.p['veil'], theme.VEIL) for c in colours)
            painter.save()
            painter.setClipRect(part, Qt.ClipOperation.IntersectClip)
            painter.fillRect(part, QColor(sky))
            painter.setPen(Qt.PenStyle.NoPen)
            for colour, line in ((far, (0.62, 0.34, 0.58, 0.44)), (near, (0.72, 0.8, 0.66, 0.78))):
                line = line[number % 4:] + line[:number % 4]                    # the camera moves on
                points = [QPointF(box.left() + box.width() * at / 3, box.top() + high * down) for at, down in enumerate(line)]
                painter.setBrush(QColor(colour))
                painter.drawPolygon(QPolygonF([*points, box.bottomRight(), box.bottomLeft()]))
            painter.restore()
        if 0 < done < 1:
            painter.setPen(QPen(QColor(self.p['live']), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(box)

    @staticmethod
    def grey(colour: str) -> str:
        light = round(QColor(colour).lightnessF() * 255)
        return QColor.fromRgb(light, light, light).name()

    def footer(self):
        p, top, right = self.p, WINDOW.height() - theme.FOOTER, WINDOW.width() - theme.SIDE
        self.fill(self.box(0, top, WINDOW.width(), theme.FOOTER), p['raised'])
        self.words(theme.SIDE, top + theme.FOOTER / 2, 130, p['text'])
        self.words(right - 230, top + theme.FOOTER / 2, 140, p['muted'])
        self.words(right - 66, top + theme.FOOTER / 2, 66, p['text'])


def paint_window(painter: QPainter, place: QRectF, look: looks.Look, mode: str):
    """The app in ``look``, light or dark, as wide as ``place``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _Window(painter, place, look, mode).paint()
    painter.restore()


class LookCard(QRadioButton):
    """One look: the small window, its name and note. The chosen one has a thick edge and a check mark (never colour alone)."""

    def __init__(self, key: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self._drawn: tuple | None = None                # the small window as it was drawn last, and what it was drawn for
        self._hover = 0.0                               # 0 = resting colours, 1 = hover colours; between while fading
        self.retranslate()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        tab_focus(self)

    def retranslate(self):
        """The words in the language in use."""
        self.note = texts.LOOK_NOTES[self.key]
        self.setText(texts.LOOK_CHOICES[self.key])
        self.setAccessibleName(self.text())
        self.setAccessibleDescription(self.note)

    # ----- size -----
    @staticmethod
    def fonts():
        return theme.font(theme.NAME, 500), theme.font(theme.SMALL)

    def picture_height(self, width: int) -> int:
        return round((width - 2 * MARGIN) * WINDOW.height() / WINDOW.width())

    def heightForWidth(self, width: int) -> int:     # noqa: N802 (Qt's name)
        name, note = (QFontMetrics(font) for font in self.fonts())
        words = note.boundingRect(0, 0, width - 2 * (MARGIN + PAD), 1000, int(Qt.TextFlag.TextWordWrap), self.note).height()
        return 2 * MARGIN + self.picture_height(width) + 8 + name.height() + 2 + words + 10

    def sizeHint(self) -> QSize:     # noqa: N802
        return QSize(WIDEST, self.heightForWidth(WIDEST))

    def minimumSizeHint(self) -> QSize:     # noqa: N802
        return QSize(SMALLEST, self.heightForWidth(SMALLEST))

    def hitButton(self, at) -> bool:     # noqa: N802
        return self.rect().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN).contains(at)

    # ----- hover (like every button's) -----
    def enterEvent(self, event):     # noqa: N802
        super().enterEvent(event)
        self._fade_hover(1.0)

    def leaveEvent(self, event):     # noqa: N802
        super().leaveEvent(event)
        self._fade_hover(0.0)

    def _fade_hover(self, target: float):
        def step(value):
            self._hover = value
            self.update()
        motion.tween(self, 'hover', self._hover, target, step, duration=motion.HOVER)

    # ----- drawing -----
    def small_window(self, width: float, height: float, ratio: float) -> QImage:
        """The app in this look, light or dark as it is now. Drawing it takes long, and while the page moves the card is painted for
        every picture: it is drawn once for each size."""
        wanted = width, height, ratio, theme.current()
        if self._drawn is None or self._drawn[0] != wanted:
            image = QImage(math.ceil(width * ratio), math.ceil(height * ratio), QImage.Format.Format_ARGB32_Premultiplied)
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            paint_window(painter, QRectF(0, 0, width, height), theme.LOOKS[self.key], theme.current())
            painter.end()
            self._drawn = wanted, image
        return self._drawn[1]

    def paintEvent(self, _event):     # noqa: N802
        p, corner, chosen = theme.PALETTE, theme.look().corner, self.isChecked()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(self.rect()).adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)
        shape = QPainterPath()
        shape.addRoundedRect(card, corner, corner)
        ground = p['pressed'] if self.isDown() else theme.mix(p['ground'], p['hover'], self._hover)
        painter.fillPath(shape, QColor(ground))
        high = self.picture_height(self.width())
        painter.save()
        painter.setClipPath(shape)
        painter.drawImage(card.topLeft(), self.small_window(card.width(), high, painter.device().devicePixelRatio()))
        painter.fillRect(QRectF(card.left(), card.top() + high, card.width(), 1), QColor(p['line']))
        painter.restore()
        self._words(painter, card, card.top() + high + 8, chosen)
        thick = 2 if chosen else 1
        painter.setPen(QPen(QColor(p['text'] if chosen else theme.mix(p['edge'], p['text'], self._hover)), thick,
                            Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        half = thick / 2
        painter.drawRoundedRect(card.adjusted(half, half, -half, -half), max(0, corner - half), max(0, corner - half))
        if self.hasFocus():                         # outside the card, with a gap: it shows round the chosen one's edge too
            painter.setPen(QPen(QColor(p['text']), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            ring = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            painter.drawRoundedRect(ring, corner and corner + 3, corner and corner + 3)
        painter.end()

    def _words(self, painter: QPainter, card: QRectF, top: float, chosen: bool):
        p, (name, note) = theme.PALETTE, self.fonts()
        high, room = QFontMetrics(name).height(), card.width() - 2 * PAD
        painter.setFont(name)
        painter.setPen(QColor(p['text']))
        painter.drawText(QRectF(card.left() + PAD, top, room, high), int(Qt.AlignmentFlag.AlignVCenter), self.text())
        if chosen:
            draw_mark(painter, QRectF(card.right() - PAD - 16, top + (high - 16) / 2, 16, 16), p['text'])
        painter.setFont(note)
        painter.setPen(QColor(p['muted']))
        painter.drawText(QRectF(card.left() + PAD, top + high + 2, room, card.bottom() - top - high),
                         int(Qt.TextFlag.TextWordWrap), self.note)


class LookCards(QWidget):
    """The cards beside each other (from 468 px), or under each other where there is no room. Tab reaches the chosen one; the
    arrow keys choose the next. ``value`` and ``set_value`` as in ``Segmented``. It saves nothing and puts no look on: whoever
    shows it does that on ``picked``. While it is open it follows a look that is put on elsewhere, light and dark; after another
    language call ``retranslate``."""
    picked = Signal(str)            # the person chose another look (not sent by ``set_value``)

    def __init__(self, chosen: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAccessibleName(texts.LOOK)
        self.group = QButtonGroup(self)
        self.cards = {key: LookCard(key, self) for key in looks.KEYS}
        for card in self.cards.values():
            self.group.addButton(card)
            card.toggled.connect(self._show_tab_stop)
        self.set_value(chosen)
        self._look_on = theme.look().key
        self.group.buttonClicked.connect(self._clicked)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def _show_tab_stop(self):
        """Only the chosen card is a stop for Tab. (Qt itself sees to that only once one of them has had the focus.)"""
        for card in self.cards.values():
            card.setFocusPolicy(Qt.FocusPolicy.TabFocus if card.isChecked() else Qt.FocusPolicy.NoFocus)

    def value(self) -> str:
        return self._value

    def set_value(self, key: str):
        self._value = looks.usable(key)
        self.cards[self._value].setChecked(True)

    def _clicked(self, card: LookCard):
        if card.key != self._value:
            self._value = card.key
            self.picked.emit(card.key)

    def retheme(self):
        """Another look was put on, here or elsewhere: its card is the chosen one. (Light and dark leave the choice alone.)"""
        if theme.look().key != self._look_on:
            self._look_on = theme.look().key
            self.set_value(self._look_on)

    def retranslate(self):
        """The words in the language in use, and the height they need."""
        self.setAccessibleName(texts.LOOK)
        for card in self.cards.values():
            card.retranslate()
        self.updateGeometry()
        self._arrange()

    def places(self, width: int) -> list[QRect]:
        """Where each card stands in this width. Cards in one line are equally high."""
        across = max(1, min(len(self.cards), (width + BETWEEN) // (SMALLEST + BETWEEN)))
        wide = max(SMALLEST, min(WIDEST, (width - (across - 1) * BETWEEN) // across))
        high = max(card.heightForWidth(wide) for card in self.cards.values())
        return [QRect(number % across * (wide + BETWEEN), number // across * (high + BETWEEN), wide, high)
                for number in range(len(self.cards))]

    def heightForWidth(self, width: int) -> int:     # noqa: N802
        return self.places(width)[-1].bottom() + 1

    def sizeHint(self) -> QSize:     # noqa: N802
        wide = len(self.cards) * (WIDEST + BETWEEN) - BETWEEN
        return QSize(wide, self.heightForWidth(wide))

    def minimumSizeHint(self) -> QSize:     # noqa: N802
        return QSize(SMALLEST, self.heightForWidth(SMALLEST) if self.width() < 2 * SMALLEST else self.heightForWidth(self.width()))

    def resizeEvent(self, event):     # noqa: N802
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        for card, place in zip(self.cards.values(), self.places(self.width())):
            card.setGeometry(place)


class LookRow(SettingRow):
    """The row in Settings: its title and note, and the cards under them. The cards' edges stand where the other rows' words
    begin; the keyboard's ring goes round them on the outside."""

    def __init__(self, chosen: str):
        super().__init__(texts.LOOK, texts.LOOK_NOTE)
        self.cards = LookCards(chosen)
        self.picked = self.cards.picked
        margins = self.outer.contentsMargins()
        self.outer.setContentsMargins(margins.left() - MARGIN, margins.top(), margins.right() - MARGIN, margins.bottom())
        self.line.setContentsMargins(MARGIN, 0, MARGIN, 0)
        self.add_below(self.cards)

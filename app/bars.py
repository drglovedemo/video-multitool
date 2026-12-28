"""How the bar at the top is built: its measures, where its parts stand and what is painted. One ``Bar`` per kind; a look names
its kind (``core.looks.Look.bar``). ``app/navigator.py`` knows the pages and puts them side by side by these measures.

``Bar`` itself is Monitors' bar: names, drawn by the style sheet. ``Tabs`` is Monochrome's and paints its pages here.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap

from core import icons, theme


class Bar:
    height = theme.BAR
    key = theme.PAGE_KEY            # a page's name
    left = theme.SIDE - 9           # px: the first name's words then start at the page's margin
    gap = 0                         # between two pages
    before_ends = 14                # before Extras and Settings
    ends_right = False              # Extras and Settings stand at the right end, beside the window's buttons
    ends_gap = 0                    # between those two
    lone = 32                       # how wide a page is that shows only its picture
    end = 10                        # px kept free at the right end
    brand = True                    # the app's name stands at the right, if there is room (the taskbar has it anyway)
    icons = False                   # pictures beside the pages' names, if there is room for all of them
    settings_icon = False           # Settings is only its picture
    caption = 38                    # px: how wide the window's buttons are
    sink = 0                        # px everything stands lower than the middle
    paints = False                  # the pages are painted here, not by the style sheet

    def top(self, height: int) -> int:
        return (height - self.key) // 2 + self.sink

    def width(self, button, with_icons: bool) -> int:
        return button.sizeHint().width()

    def ground(self, painter: QPainter, bar, pages):
        """What lies under the names, across the whole bar."""

    def page(self, painter: QPainter, button, with_icons: bool):
        """One page's name."""


def hovered(button) -> float:
    """1 under the mouse, else 0. (On the way between the two ``core.style`` paints a button both ways and mixes them.)"""
    return float(button.underMouse() and button.isEnabled())


def _text(p: dict, button) -> str:
    """The words' colour: full for the open page and under the mouse, quiet otherwise."""
    return p['text'] if button.isDown() else theme.mix(p['muted'], p['text'], max(opened(button), hovered(button)))


def opened(button) -> float:
    """1 for the open page's name, else 0; on the way from one to the other, how much of it the mark lies over."""
    return button.opened() if hasattr(button, 'opened') else float(button.isChecked())


def _round(painter, box: QRectF, corner: float, fill: str | None, rim: str | None = None, width: float = 1):
    painter.setPen(QPen(QColor(rim), width) if rim else Qt.PenStyle.NoPen)
    painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
    half = width / 2 if rim else 0
    painter.drawRoundedRect(QRectF(box).adjusted(half, half, -half, -half), corner - half, corner - half)


def picture(painter, key: str, colour: str, place: QRectF, filled: bool = False):
    """An icon. Its lines are 1 px wide at 16 px and lie between two pixels there: half a pixel further they are sharp."""
    place = QRectF(math.floor(place.x()) + 0.5, math.floor(place.y()) + 0.5, place.width(), place.height())
    found = icons.line_icon(key, colour, round(place.width() * 2), filled=filled) or icons.line_icon('window', colour, 32)
    if found is not None:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(place, found, QRectF(found.rect()))


def menu_icon(key: str, filled: bool = False) -> QIcon:
    """The same picture for a line of a menu, in the colour of the line's words: also for the chosen line and one switched off."""
    made = QIcon()
    for mode, colour in ((QIcon.Mode.Normal, 'text'), (QIcon.Mode.Active, 'on_inverse'), (QIcon.Mode.Selected, 'on_inverse'),
                         (QIcon.Mode.Disabled, 'muted')):
        shown = QPixmap(2 * Tabs.picture, 2 * Tabs.picture)
        shown.setDevicePixelRatio(2)
        shown.fill(Qt.GlobalColor.transparent)
        painter = QPainter(shown)
        picture(painter, key, theme.PALETTE[colour], QRectF(0, 0, Tabs.picture, Tabs.picture), filled)
        painter.end()
        made.addPixmap(shown, mode)
    return made


class Tabs(Bar):
    """The pages as tabs. One line runs along the bar's lower edge, up and over the open page's tab: the tab has the page's
    own ground and is open towards it. Everything is painted here: a name, its picture and its small arrow in one line."""
    height, key, left, gap, before_ends = 48, 32, theme.SIDE, 2, 2
    ends_right, ends_gap, end = True, 10, 8         # an open Extras tab must not touch Settings
    settings_icon, lone = True, 44
    brand, icons, paints = False, True, True
    caption, sink = 46, 2
    pad, corner = 12, 10            # px beside the words
    picture, beside = 16, 6         # px: the picture, and between it and the words
    arrow, arrow_gap = 10, 5

    def font(self) -> QFont:
        return theme.font(theme.BODY, 500)

    def alone(self, button) -> bool:
        return self.settings_icon and button.icon_key == 'gear'

    def width(self, button, with_icons: bool) -> int:
        if self.alone(button):
            return self.lone
        wide = QFontMetrics(self.font()).horizontalAdvance(button.words()) + 2 * self.pad
        if with_icons and button.icon_key:
            wide += self.picture + self.beside
        return wide + (self.arrow + self.arrow_gap if button.opens_menu else 0)

    def line(self, painter, button, box: QRectF, with_icons: bool, colour: str):
        """The picture, the words and the arrow, in the middle of ``box``."""
        alone = self.alone(button)
        shows = alone or with_icons and bool(button.icon_key)
        metrics = QFontMetrics(self.font())
        words = '' if alone else button.words()
        size = self.picture + 2 if alone else self.picture
        wide = metrics.horizontalAdvance(words) + (size if shows else 0) + (self.beside if shows and words else 0)
        wide += self.arrow + self.arrow_gap if button.opens_menu else 0
        x, middle = box.center().x() - wide / 2, box.center().y()
        if shows:
            picture(painter, button.icon_key, colour, QRectF(x, middle - size / 2, size, size), button.isChecked() and opened(button) > 0.5)
            x += size + self.beside
        if words:
            painter.setFont(self.font())
            painter.setPen(QColor(colour))
            painter.drawText(QPointF(x, middle + metrics.capHeight() / 2), words)
            x += metrics.horizontalAdvance(words)
        if button.opens_menu:
            picture(painter, 'chevron_down', colour,
                    QRectF(x + self.arrow_gap, middle - self.arrow / 2 + 1, self.arrow, self.arrow))

    def shade(self, button, rest: str) -> str | None:
        """What lies under a button that the mouse is on or presses; ``rest``: the colour it stands on."""
        p, over = theme.PALETTE, hovered(button)
        if button.isDown():
            return p['pressed']
        return theme.mix(rest, p['pressed'], 0.7 * over) if over else None

    def window_button(self, painter, button):
        """Minimize, maximize, close: keys like the pages, in the same line with them. (The whole height takes the click.)"""
        p, high = theme.PALETTE, 32
        box = QRectF(3, (button.height() - high) / 2 + self.sink, button.width() - 6, high)
        shade = self.shade(button, p['raised'])
        if shade:
            _round(painter, box, self.corner, shade)
        middle = box.center()
        picture(painter, button.sign, _text(p, button), QRectF(middle.x() - 8, middle.y() - 8, 16, 16))

    def ring(self, painter, box: QRectF, corner: float):
        """The keyboard is here."""
        _round(painter, box, corner, None, theme.PALETTE['text'], 2)

    def ground(self, painter, bar, pages):
        p = theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        low, wide = bar.height() - 0.5, bar.width()
        line = QPainterPath(QPointF(0, low))
        chosen = pages.mark()
        if chosen is not None:
            box = chosen.translated(QPointF(pages.mapTo(bar, QPoint(0, 0))))
            left, right, top, r = box.left() + 0.5, box.right() - 0.5, box.top() - 3.5, self.corner
            flare = min(r, max(0.0, left))
            line.lineTo(left - flare, low)
            line.quadTo(left, low, left, low - flare)
            line.lineTo(left, top + r)
            line.quadTo(left, top, left + r, top)
            line.lineTo(right - r, top)
            line.quadTo(right, top, right, top + r)
            line.lineTo(right, low - r)
            line.quadTo(right, low, right + r, low)
        shape = QPainterPath(line)
        line.lineTo(wide, low)
        if chosen is not None:
            shape.lineTo(right + r, low + 0.5)
            shape.lineTo(left - flare, low + 0.5)
            painter.fillPath(shape, QColor(p['ground']))
        painter.setPen(QPen(QColor(p['edge']), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line)

    def page(self, painter, button, with_icons):
        p, box = theme.PALETTE, QRectF(button.rect())
        shade = None if button.isChecked() else self.shade(button, p['raised'])
        if shade:
            _round(painter, box, self.corner - 1, shade)
        self.line(painter, button, box, with_icons, _text(p, button))
        if button.has_keyboard():
            self.ring(painter, box.adjusted(3, 2, -3, -2) if button.isChecked() else box, self.corner - 1)


KINDS = {'monitors': Bar(), 'tabs': Tabs()}


def now() -> Bar:
    """The kind of the look in use."""
    return KINDS[theme.look().bar]

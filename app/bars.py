"""The bar at the top: its measures, where its parts stand and what is painted. The pages are tabs: one line runs along the bar's
lower edge, up and over the open page's tab, which has the page's own ground and is open towards it. ``app/navigator.py`` knows
the pages and puts them side by side by these measures; everything is painted here, a name, its picture and its small arrow in one line.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap

from core import icons, theme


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
        shown = QPixmap(2 * Bar.picture, 2 * Bar.picture)
        shown.setDevicePixelRatio(2)
        shown.fill(Qt.GlobalColor.transparent)
        painter = QPainter(shown)
        picture(painter, key, theme.PALETTE[colour], QRectF(0, 0, Bar.picture, Bar.picture), filled)
        painter.end()
        made.addPixmap(shown, mode)
    return made


class Bar:
    height = theme.BAR
    key = 32                        # px: how high a page's tab is
    left = theme.SIDE               # the first tab begins at the page's margin
    gap = 2                         # between two pages
    before_ends = 2                 # before Extras and Settings, which stand at the right end, beside the window's buttons
    ends_gap = 10                   # between those two: an open Extras tab must not touch Settings
    end = 8                         # kept free at the right end
    lone = 44                       # how wide Settings is, which shows only its picture
    caption = 46                    # how wide the window's buttons are
    sink = 2                        # everything stands this much lower than the middle
    pad, corner = 12, 10            # beside the words
    picture, beside = 16, 6         # the picture, and between it and the words
    arrow, arrow_gap = 10, 5

    def top(self, height: int) -> int:
        return (height - self.key) // 2 + self.sink

    def font(self) -> QFont:
        return theme.font(theme.BODY, 500)

    def alone(self, button) -> bool:
        return button.icon_key == 'gear'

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
        """The line along the bar's lower edge, up and over the open page's tab. While the mark fades from one tab to another, the one bar
        goes over into the other."""
        marks = pages.marks()
        self._line(painter, bar, pages, marks[-1][0] if marks else None)
        if len(marks) > 1:
            before = QPixmap(bar.size() * bar.devicePixelRatioF())
            before.setDevicePixelRatio(bar.devicePixelRatioF())
            before.fill(QColor(theme.PALETTE['raised']))
            inside = QPainter(before)
            self._line(inside, bar, pages, marks[0][0])
            inside.end()
            painter.setOpacity(marks[0][1])
            painter.drawPixmap(0, 0, before)
            painter.setOpacity(1)

    def _line(self, painter, bar, pages, chosen):
        p = theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        low, wide = bar.height() - 0.5, bar.width()
        line = QPainterPath(QPointF(0, low))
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


BAR = Bar()

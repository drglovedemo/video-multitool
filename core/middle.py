"""Words in the middle of a box whose height changes ("Drop pictures here" when Activity opens): they go along with the middle, instead of
being seen twice, fading at the old place and coming at the new one.

    found = middle.of(old, new)             # two pictures of the box, or None: what it holds hangs at its upper edge
    found = middle.square(old, new)         # the same for a box that gets narrower too
    found.paint(painter, place, part)       # on the way, ``place`` as large as it is by then

It is found in the pictures alone: both have the same rows at the top and at the bottom, and between them the same words on an even ground.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QImage, QPainter

_STRIP = 64             # pixels


def _most(fits, most: int) -> int:
    """The largest number up to ``most`` that fits, when all smaller ones do too."""
    least = 0
    while least < most:
        half = (least + most + 1) // 2
        least, most = (half, most) if fits(half) else (least, half - 1)
    return least


def _rows(image: QImage, first: int, count: int) -> QImage:
    return image.copy(0, first, image.width(), count)


class Middle:
    def __init__(self, tall: QImage, top: int, bottom: int, words: tuple[int, int], ratio: float, grows: bool):
        """All in the picture's own pixels. ``words``: how far below ``top`` they are in the higher box, and how high they are."""
        (self.below, high), self.ratio, self.grows = words, ratio, grows
        self.top, self.bottom = _rows(tall, 0, top), _rows(tall, tall.height() - bottom, bottom)
        self.words, self.ground = _rows(tall, top + self.below, high), _rows(tall, top, 1)

    def paint(self, painter: QPainter, place: QRectF, part: float):
        """``part``: how far the box is on its way, 0 to 1."""
        ratio, wide = self.ratio, place.width()
        top, bottom, high = (image.height() / ratio for image in (self.top, self.bottom, self.words))
        below = round(self.below * (part if self.grows else 1 - part)) / ratio
        for image, y, height in ((self.ground, 0, place.height()), (self.top, 0, top), (self.words, top + below, high),
                                 (self.bottom, place.height() - bottom, bottom)):
            if height > 0:
                painter.drawImage(QRectF(place.x(), place.y() + y, wide, height), image)


def of(old: QImage, new: QImage) -> Middle | None:
    ratio, grows = old.devicePixelRatio(), new.height() > old.height()
    old, new = QImage(old), QImage(new)
    old.setDevicePixelRatio(1)
    new.setDevicePixelRatio(1)
    low, tall = (old, new) if grows else (new, old)
    if low.width() != tall.width() or low.width() < _STRIP or low.height() == tall.height() or low.isNull():
        return None
    # Searched in a narrow strip in the middle first: that is quick, and enough for a list, which has nothing there or its rows. The whole
    # width then only has to be searched beside the words.
    middles = (image.copy((image.width() - _STRIP) // 2, 0, _STRIP, image.height()) for image in (low, tall))
    top, bottom = _ends(*middles)
    if not top or top + bottom == low.height():
        return None
    top, bottom = _ends(low, tall, max(0, top - _STRIP), top, max(0, bottom - _STRIP), bottom)
    high, room = low.height() - top - bottom, tall.height() - top - bottom
    for below in ((room - high) // 2 + near for near in (0, 1, -1)):
        if top and below > 0 and _rows(tall, top + below, high) == _rows(low, top, high):
            under = room - below - high
            proven = (_rows(low, 0, top) == _rows(tall, 0, top) and _even(tall, top, below) and _even(tall, top + below + high, under)
                      and _rows(low, low.height() - bottom, bottom) == _rows(tall, tall.height() - bottom, bottom)
                      and (not under or _rows(tall, top, 1) == _rows(tall, top + below + high, 1)))
            return Middle(tall, top, bottom, (below, high), ratio, grows) if proven else None
    return None


def _ends(low: QImage, tall: QImage, top: int = 0, top_most: int | None = None, bottom: int = 0,
          bottom_most: int | None = None) -> tuple[int, int]:
    """How many rows both have alike at the top and at the bottom. The first ``top`` and the last ``bottom`` are taken as alike."""
    a, b = low.height(), tall.height()
    top += _most(lambda count: _rows(low, top, count) == _rows(tall, top, count), (a if top_most is None else top_most) - top)
    bottom += _most(lambda count: _rows(low, a - bottom - count, count) == _rows(tall, b - bottom - count, count),
                    min(a - top, a if bottom_most is None else bottom_most) - bottom)
    return top, bottom


def _even(image: QImage, first: int, count: int) -> bool:
    """The same row again and again."""
    return count < 2 or _rows(image, first, count - 1) == _rows(image, first + 1, count - 1)


# ----- a box that gets narrower too -----

_CORNER = 16            # pixels at each side that belong to its frame


class Square:
    """A box with an even ground: its frame and its ground take the size, its words stay in the middle as they are."""

    def __init__(self, box: QImage, words: QRect, ratio: float):
        self.box, self.words, self.ratio = box, box.copy(words), ratio

    def paint(self, painter: QPainter, place: QRectF, _part: float = 0.0):
        edge, box = _CORNER / self.ratio, self.box
        for x, wide, from_x, from_wide in ((0, edge, 0, _CORNER), (edge, place.width() - 2 * edge, _CORNER, 1),
                                           (place.width() - edge, edge, box.width() - _CORNER, _CORNER)):
            for y, high, from_y, from_high in ((0, edge, 0, _CORNER), (edge, place.height() - 2 * edge, _CORNER, 1),
                                               (place.height() - edge, edge, box.height() - _CORNER, _CORNER)):
                painter.drawImage(QRectF(place.x() + x, place.y() + y, wide, high), box, QRectF(from_x, from_y, from_wide, from_high))
        wide, high = self.words.width(), self.words.height()
        if wide:
            there = QRectF(place.x() + (place.width() * self.ratio - wide) // 2 / self.ratio,
                           place.y() + (place.height() * self.ratio - high) // 2 / self.ratio, wide / self.ratio, high / self.ratio)
            painter.drawImage(there, self.words)


def square(old: QImage, new: QImage) -> Square | None:
    """None: it holds a picture, or its words are not in the middle or not the same."""
    ratio, (small, large) = old.devicePixelRatio(), sorted((QImage(old), QImage(new)), key=lambda image: image.width())
    small.setDevicePixelRatio(1)
    large.setDevicePixelRatio(1)
    if min(small.width(), small.height(), large.height()) <= 2 * _CORNER:
        return None
    words = _off_ground(small)
    if words is None:
        return None
    found = Square(small, words, 1)
    for box in (small, large):                  # it must look exactly as it does at both ends of the way
        made = QImage(box.size(), box.format())
        painter = QPainter(made)
        found.paint(painter, QRectF(0, 0, box.width(), box.height()))
        painter.end()
        if made != box:
            return None
    return Square(small, words, ratio)


def _off_ground(box: QImage) -> QRect | None:
    """The rows and columns in the middle that are not all ground: the least that holds the words."""
    inside = box.copy(_CORNER, _CORNER, box.width() - 2 * _CORNER, box.height() - 2 * _CORNER)
    wide, high = inside.width(), inside.height()
    ground = QImage(inside.size(), inside.format())
    ground.fill(inside.pixelColor(0, 0))
    across = _most(lambda count: _columns(inside, 0, count) == _columns(ground, 0, count)
                   and _columns(inside, wide - count, count) == _columns(ground, 0, count), wide // 2)
    down = _most(lambda count: _rows(inside, 0, count) == _rows(ground, 0, count)
                 and _rows(inside, high - count, count) == _rows(ground, 0, count), high // 2)
    if not across or not down:
        return None
    return QRect(_CORNER + across, _CORNER + down, wide - 2 * across, high - 2 * down)


def _columns(image: QImage, first: int, count: int) -> QImage:
    return image.copy(first, 0, count, image.height())

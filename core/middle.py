"""Words in the middle of a box whose height changes ("Drop pictures here" when Activity opens): they go along with the middle, instead of
being seen twice, fading at the old place and coming at the new one.

    found = middle.of(old, new)             # two pictures of the box, or None: what it holds hangs at its upper edge
    found.paint(painter, place, part)       # on the way, ``place`` as high as it is by then

It is found in the pictures alone: both have the same rows at the top and at the bottom, and between them the same words on an even ground.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF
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
    # A narrow strip in the middle is looked at first: that is quick, and enough for a list, which has nothing there or its rows.
    for wide in (_STRIP, low.width()):
        found = _between(*(image.copy((image.width() - wide) // 2, 0, wide, image.height()) for image in (low, tall)))
        if found is None:
            return None
    made = Middle(tall, *found, ratio, grows)
    return made if all(_as_painted(made, image, part) == image for image, part in ((low, 0 if grows else 1), (tall, 1 if grows else 0))) else None


def _between(low: QImage, tall: QImage) -> tuple[int, int, tuple[int, int]] | None:
    """How many rows both have at the top and at the bottom, and where the words between them are in the higher one."""
    top = _most(lambda count: _rows(low, 0, count) == _rows(tall, 0, count), low.height())
    bottom = _most(lambda count: _rows(low, low.height() - count, count) == _rows(tall, tall.height() - count, count), low.height() - top)
    high, room = low.height() - top - bottom, tall.height() - top - bottom
    if high and top:
        for below in ((room - high) // 2 + near for near in (0, 1, -1)):
            if below > 0 and _rows(tall, top + below, high) == _rows(low, top, high):
                return top, bottom, (below, high)
    return None


def _as_painted(found: Middle, like: QImage, part: float) -> QImage:
    made = QImage(like.size(), like.format())
    made.fill(0)
    ratio, found.ratio = found.ratio, 1.0
    painter = QPainter(made)
    found.paint(painter, QRectF(made.rect()), part)
    painter.end()
    found.ratio = ratio
    return made

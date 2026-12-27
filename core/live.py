"""Videos that play on a page while the page moves: they go on in the picture of it.

    playing = live.Playing(area)                # what plays in it now
    playing.into(image)                         # its newest pictures, painted into a picture of ``area``
    playing.end()
"""
from __future__ import annotations

import sys

import shiboken6
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QWidget


def _size(video) -> QSize:
    """As large as it is painted: then it costs nothing to put it there."""
    return (video.place().size() * video.devicePixelRatioF()).toSize()


def between(start: QRectF, end: QRectF, part: float) -> QRectF:
    return QRectF(*(a + (b - a) * part for a, b in zip(start.getRect(), end.getRect())))


def pictures(area: QWidget) -> list:
    """The videos in sight, playing or not."""
    playback = sys.modules.get(f'{__package__}.playback')           # not loaded: there is none
    return [] if playback is None else [picture for picture in area.findChildren(playback.Picture) if picture.isVisible()]


class Playing:
    def __init__(self, area: QWidget):
        self.area, self.videos = area, [picture for picture in pictures(area) if picture.player.playing]
        self._ahead = [sys.modules[f'{__package__}.playback'].Ahead(video.player, _size(video)) for video in self.videos]
        self.take()

    def take(self) -> bool:
        """Is there a new picture?"""
        fresh = False
        for video, ahead in zip(self.videos, self._ahead):
            if not shiboken6.isValid(video):
                continue
            ahead.size = _size(video)           # the page may give it another one
            newest = ahead.picture()
            if newest is not video.lent:
                fresh = True
                video.lend(newest)
        return fresh

    def into(self, image: QImage) -> bool:
        """(A large video is in no picture of the page by itself: the graphics card draws that.) False: there is nothing new."""
        fresh = self.take()
        if fresh or image is not self._last:
            self._last = image
            painter = QPainter(image)
            for video in self.videos:
                video.paint_into(painter, QPointF(video.mapTo(self.area, QPoint(0, 0))))
            painter.end()
        return fresh

    _last = None

    def end(self):
        for video, ahead in zip(self.videos, self._ahead):
            ahead.end()
            if shiboken6.isValid(video):
                video.lend(None)
        self.videos, self._ahead, self._last = [], [], None

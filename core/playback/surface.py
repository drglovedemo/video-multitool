"""The faster way to show a large video: Qt's own video widget, which turns the picture into colours on the graphics card.

``Picture`` lays it over itself only while a large video plays, and only when asked to (``fast=True``). As soon as the video
pauses, steps or shows an exact frame, ``Picture`` paints again, so what is seen at rest is the same with and without it. It
is a window of its own inside the page: what should lie over it needs ``WA_NativeWindow``.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt

LARGE = 2000 * 1100             # pixels: below that, painting keeps up


class Surface:
    def __init__(self, parent):
        from PySide6.QtMultimediaWidgets import QVideoWidget     # with the first large video only
        self._widget = QVideoWidget(parent)
        self._widget.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)       # the place has the right shape already
        self._widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._widget.hide()
        self.frames = 0                 # shown so far (for measuring)

    @property
    def shown(self) -> bool:
        return not self._widget.isHidden()

    def show_frame(self, frame, place: QRectF, words: str):
        self._widget.setGeometry(place.toAlignedRect())
        self._widget.videoSink().setSubtitleText(words)
        self._widget.videoSink().setVideoFrame(frame)
        self._widget.show()
        self.frames += 1

    def last(self):
        """The frame that is seen now, and where."""
        return self._widget.videoSink().videoFrame(), QRectF(self._widget.geometry())

    def hide(self):
        self._widget.hide()

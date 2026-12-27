"""The wheel of a mouse takes a list or a page along instead of letting it jump three lines at a time. It goes exactly as far as it would
without that. A touchpad and a wheel without notches send their own small steps, which are left alone."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractItemView, QAbstractScrollArea, QApplication, QScrollArea

from . import motion, moves

_NOTCH = 120        # what a wheel reports for one notch


class _Wheel(QObject):
    """On the viewport of every list and page (``core.style`` puts it there)."""

    def eventFilter(self, viewport, event):         # noqa: N802 (Qt's name)
        if event.type() != QEvent.Type.Wheel or not motion.enabled():
            return False
        view = viewport.parentWidget()
        way = event.angleDelta().y()
        if (not isinstance(view, QAbstractScrollArea) or view.viewport() is not viewport or not _by_pixels(view) or not way or way % _NOTCH
                or event.angleDelta().x() or not event.pixelDelta().isNull() or event.phase() != Qt.ScrollPhase.NoScrollPhase
                or event.modifiers() or event.buttons()):
            return False
        bar = view.verticalScrollBar()
        going = motion.running(bar, 'scroll')
        now = round(going.endValue()) if going is not None else bar.value()
        lines = way / _NOTCH * QApplication.wheelScrollLines() * bar.singleStep()
        there = max(bar.minimum(), min(bar.maximum(), now - max(-bar.pageStep(), min(bar.pageStep(), int(lines)))))
        if there == now and going is None:
            return False                            # at its end: what lies around it may scroll
        if there != now:
            moves.scroll_to(view, there, duration=motion.WHEEL, easing=motion.EASING)
        event.accept()
        return True


def _by_pixels(view: QAbstractScrollArea) -> bool:
    return isinstance(view, QScrollArea) or (isinstance(view, QAbstractItemView)
                                             and view.verticalScrollMode() == QAbstractItemView.ScrollMode.ScrollPerPixel)


_shared: _Wheel | None = None


def follow(view: QAbstractScrollArea):
    """Its wheel is smooth from now on."""
    global _shared
    if _shared is None:
        _shared = _Wheel(QApplication.instance())
    if not view.viewport().property('smooth_wheel'):
        view.viewport().setProperty('smooth_wheel', True)
        view.viewport().installEventFilter(_shared)

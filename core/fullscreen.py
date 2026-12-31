"""A window that goes to the full screen, or back, seen as a movement: it grows from where it is, and returns to where it belongs.

The change itself is done at once: the window is in its new place, and takes the keys and the mouse, from the first moment on. Until the
movement is over it is there without being seen (``_UNSEEN``), and what is seen is a picture of it on a sheet over the whole screen that
lets every click through. So the window is laid out once, nothing flashes while the system changes its frame, and turning round half-way
only sends the picture back from where it is. Whoever uses the window (a click, a key, the wheel) has it at once.

    flight = fullscreen.Flight()
    flight.window(window, switch)                       # a window: its old look goes over into its new one
    flight.picture(player, big, small_place, big.open, quiet=(big.screen_, page.picture))
                                                        # a video grows out of its place on a page, playing on
    flight.back(player, big, small_place, quiet=(page.picture,))  # ``big`` is closing: the video returns there

``quiet``: the widgets that show the video where nobody can see it meanwhile. They need not paint each frame.

Without animation, and on a Mac, whose system has its own movement for this, it is the bare change.
"""
from __future__ import annotations

import sys

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QRegion
from PySide6.QtWidgets import QWidget

from . import live, motion, theme
from .live import between

IS_MAC = sys.platform == 'darwin'
_UNSEEN = 0.004         # a window's opacity: nobody sees it, but the mouse still finds it (at 0 a click would go through it)
_OLD_GONE = 0.9         # of the way: from there on only the new look is painted (that is half the time)
_STAYS = 40             # ms the sheet stays after the window is seen again, until the system has drawn that
_AT_FIRST = 400         # ms the strips' small pictures wait: the change itself and the movement
_AT_MOST = 1200         # ms: then the window is seen whatever happened


def moves_here(widget: QWidget) -> bool:
    """Is this movement ours to make? (A Mac makes its own.)"""
    return motion.enabled() and not IS_MAC and not widget.window().isMinimized()


def on_screen(widget: QWidget, place: QRectF | None = None) -> QRectF:
    """Where a widget, or a part of it, is on the screens."""
    place = QRectF(widget.rect()) if place is None else place
    return place.translated(QPointF(widget.mapToGlobal(QPoint(0, 0))))


class _Sheet(QWidget):
    """Lies over one screen; ``draw(painter)`` paints what flies, and says where that is."""

    def __init__(self, draw):
        kind = Qt.WindowType
        super().__init__(None, kind.Tool | kind.FramelessWindowHint | kind.WindowStaysOnTopHint | kind.NoDropShadowWindowHint
                         | kind.WindowTransparentForInput | kind.WindowDoesNotAcceptFocus)
        self.draw, self._was, self._now = draw, QRect(), QRect()
        for attribute in (Qt.WidgetAttribute.WA_TranslucentBackground, Qt.WidgetAttribute.WA_ShowWithoutActivating,
                          Qt.WidgetAttribute.WA_TransparentForMouseEvents):
            self.setAttribute(attribute)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)

    def bring(self, place: QRectF):
        """The next picture: only where something was or is."""
        now = place.translated(-QPointF(self.pos())).toAlignedRect().adjusted(-1, -1, 1, 1)
        self._now = now
        self.repaint(QRegion(now) + QRegion(self._was))
        self._was = now

    def paintEvent(self, event):            # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        for rect in event.region() - QRegion(self._now.adjusted(2, 2, -2, -2)):     # what flies covers the rest
            painter.fillRect(rect, Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        painter.translate(-QPointF(self.pos()))
        self.draw(painter)


class _InUse(QObject):
    """While a window flies: is it used, or given its last few pixels?"""

    def __init__(self, window: QWidget, used, settled):
        super().__init__(window)
        self.window, self.used = window, used
        self.settled = QTimer(self, singleShot=True, interval=0, timeout=settled)
        self._watched = [window, *filter(None, [window.windowHandle()])]       # the system's window hears clicks and keys before any widget does
        for one in self._watched:
            one.installEventFilter(self)

    def eventFilter(self, obj, event):          # noqa: N802 (Qt's name)
        if motion.is_use(event):
            self.used()
        elif obj is self.window and event.type() in (QEvent.Type.Resize, QEvent.Type.Move):
            self.settled.start()
        return False

    def end(self):
        for one in self._watched:
            if shiboken6.isValid(one):
                one.removeEventFilter(self)
        self.settled.stop()
        self.deleteLater()


class Flight:
    """The movements of one window, one at a time: a new one starts from where the last one is seen."""

    def __init__(self):
        self._sheet: _Sheet | None = None
        self._window: QWidget | None = None     # the one that is there without being seen
        self._from = self._to = QRectF()
        self._part = 1.0
        self._guard: QTimer | None = None
        self._stays: QTimer | None = None
        self._then = None                       # what happens once the window is seen
        self._quiet: tuple = ()                 # they paint nothing until then
        self._watch: _InUse | None = None
        self._video = self._ahead = None        # where the video lies on the whole screen, and who makes its pictures on the way

    @property
    def under_way(self) -> bool:
        return self._sheet is not None

    def place(self) -> QRectF:
        """Where it is seen now, on the screens."""
        return between(self._from, self._to, self._part)

    # ----- a window -----
    def window(self, window: QWidget, switch, seen_at=on_screen):
        """``switch()`` changes it, to the full screen or back. ``seen_at(window)``: where its contents are on the screens (Windows knows
        that better than Qt)."""
        if not moves_here(window) or not window.isVisible():
            self.end()
            switch()
            return
        start = self.place() if self.under_way else seen_at(window)
        playing = self._playing = self._playing or live.Playing(window)
        before = self._last if self.under_way else self._look_of(window)
        self._start(window.screen(), start, start, lambda painter: self._draw_window(painter, before, None))
        window.setWindowOpacity(_UNSEEN)        # before the change, so that nothing of it is seen
        self._hold(window)
        switch()
        self._last = self._look_of(window)
        self._be_quiet((window,))               # nobody sees it: what it paints would only slow down what is seen
        self._sheet.draw = lambda painter: (playing.into(self._last), self._draw_window(painter, before, self._last))
        self._leave_watch()
        self._watch = _InUse(window, self.hurry, lambda: self._look_again(window, seen_at))
        self._fly(start, seen_at(window), window.screen())

    def _look_again(self, window: QWidget, seen_at):
        """Windows gave the window its last few pixels a moment after the change: that is where it goes, and how it looks."""
        if self._sheet is not None and motion.running(self._sheet, 'flies') is not None and window in self._quiet:
            window.setUpdatesEnabled(True)      # (a window that paints nothing gives an empty picture)
            self._last = self._look_of(window)
            window.setUpdatesEnabled(False)
            self._to = seen_at(window)

    def hurry(self):
        """Somebody uses the window: it is there now."""
        if self._sheet is not None and motion.stop(self._sheet, 'flies'):
            self._part = 1.0
            self._sheet.bring(self.place())
            self._landed()

    def _leave_watch(self):
        watch, self._watch = self._watch, None
        if watch is not None and shiboken6.isValid(watch):
            watch.end()

    _last = _playing = None     # its newest look; what plays on its pages goes on in that

    def _look_of(self, window: QWidget):
        look = window.grab().toImage()
        self._playing.into(look)
        return look

    def _draw_window(self, painter: QPainter, before, after):
        """Both looks keep their size and hang at the upper left corner, where the app's pages begin; the frame around them moves."""
        place, new = self.place(), 0.0 if after is None else min(1.0, self._part / _OLD_GONE)
        painter.setClipRect(place)
        painter.fillRect(place, QColor(theme.PALETTE['ground']))
        if new < 1:
            painter.drawImage(place.topLeft(), before)
        if new > 0:
            painter.setOpacity(new)
            painter.drawImage(place.topLeft(), after)

    # ----- a video -----
    def picture(self, player, big: QWidget, small_place: QRectF | None, open_big, then=None, quiet: tuple = ()):
        """``open_big()`` shows ``big`` on the whole screen; the video grows from ``small_place`` until it is there (None: it is there at
        once). ``then()``: it is seen now. A Mac's window starts at that place, and the system takes it from there."""
        if small_place is None or small_place.isEmpty() or not moves_here(big):
            self.end()
            open_big()
            if then is not None:
                then()
            return
        start, screen = self.place() if self.under_way else small_place, big.screen()
        self._show_video(player, screen, small_place, start)
        big.setWindowOpacity(_UNSEEN)
        self._hold(big)
        self._then = then
        self._be_quiet(quiet)
        open_big()
        self._fly(start, QRectF(big.screen().geometry()), big.screen())

    def back(self, player, big: QWidget, small_place: QRectF | None, quiet: tuple = ()):
        """``big`` closes this moment; the video returns into ``small_place`` (None: that cannot be seen, so nothing moves)."""
        self._window = self._then = None        # it goes: it is not to be seen again
        if small_place is None or small_place.isEmpty() or not moves_here(big):
            self.end()
            return
        start, screen = self.place() if self.under_way else QRectF(big.geometry()), big.screen()
        self._show_video(player, screen, small_place, start)
        self._hold(None)
        self._be_quiet(quiet)
        self._fly(start, small_place, screen)

    def _show_video(self, player, screen, small_place: QRectF, start: QRectF):
        from .playback import Ahead, Picture
        whole = QRectF(screen.geometry())
        if self._video is None or self._video.player is not player:
            self._leave_video()
            self._video = Picture(player, pauses=False)         # never shown: it only knows the places
            self._ahead = Ahead(player, whole.size().toSize() * screen.devicePixelRatio())
        self._video.resize(whole.size().toSize())
        self._start(screen, start, start, lambda painter: self._draw_video(painter, small_place, whole))

    def _draw_video(self, painter: QPainter, small: QRectF, whole: QRectF):
        """The small place is all picture, the whole screen has the stage's colour beside it: on the way that comes with the size."""
        place = self.place()
        painter.fillRect(place, QColor(theme.PALETTE['stage']))
        picture, fitted = self._ahead.picture(), self._video.place()
        if picture is None or fitted.isEmpty():
            return
        way = whole.width() - small.width()
        part = min(1.0, max(0.0, (place.width() - small.width()) / way)) if way > 0 else 1.0
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        inside = between(small, fitted.translated(whole.topLeft()), part)
        painter.drawImage(inside.translated(place.center() - between(small, whole, part).center()), picture)

    # ----- the way -----
    def _start(self, screen, start: QRectF, end: QRectF, draw):
        """The sheet is there with the look of this moment before anything else happens."""
        self._from, self._to, self._part = start, end, 0.0
        motion.comes_first(_AT_FIRST)
        if self._sheet is None:
            self._sheet = _Sheet(draw)
        motion.stop(self._sheet, 'flies')
        self._stop(self._stays)
        self._sheet.draw = draw
        if screen is not None and self._sheet.geometry() != screen.geometry():
            self._sheet.setScreen(screen)
            self._sheet.setGeometry(screen.geometry())
        self._sheet.show()
        self._sheet.raise_()
        self._sheet.bring(start)

    def _fly(self, start: QRectF, end: QRectF, screen):
        sheet = self._sheet
        if sheet is None:
            return
        if screen is not None and sheet.geometry() != screen.geometry():        # it went to another screen after all
            sheet.setGeometry(screen.geometry())
        self._from, self._to = start, end

        def step(part: float):
            self._part = part
            sheet.bring(self.place())
        sheet.raise_()
        motion.tween(sheet, 'flies', 0.0, 1.0, step, duration=motion.GROW, easing=motion.FAR, done=self._landed)

    def _hold(self, window: QWidget | None):
        """This window is not seen until the movement is over, or a little more than its time has gone by."""
        if self._window is not None and self._window is not window:
            self._let_see()
        self._window = window
        self._stop(self._guard)
        if window is not None:
            self._guard = QTimer(window, singleShot=True, interval=_AT_MOST, timeout=self.end)
            self._guard.start()

    def _be_quiet(self, widgets: tuple):
        before, self._quiet = self._quiet, widgets
        for widget in before:
            if widget not in widgets and shiboken6.isValid(widget):
                widget.setUpdatesEnabled(True)
        for widget in widgets:
            widget.setUpdatesEnabled(False)

    def _let_see(self):
        quiet = [widget for widget in self._quiet if shiboken6.isValid(widget) and widget.isVisible()]
        self._be_quiet(())
        for widget in quiet:
            widget.repaint()                    # first the newest picture, then the window
        if self._playing is not None:
            self._playing.end()
            self._playing = None
        window, self._window = self._window, None
        if window is not None and shiboken6.isValid(window):
            window.setWindowOpacity(1.0)
            then, self._then = self._then, None
            if then is not None:
                then()

    @staticmethod
    def _stop(timer: QTimer | None):
        if timer is not None and shiboken6.isValid(timer):
            timer.stop()

    def _landed(self):
        self._leave_watch()
        if self._window is None:
            self.end()
            return
        self._let_see()
        self._stays = QTimer(self._sheet, singleShot=True, interval=_STAYS, timeout=self.end)
        self._stays.start()

    def end(self):
        """It is over: only the window itself is there."""
        self._leave_watch()
        self._let_see()
        self._stop(self._guard)
        self._stop(self._stays)
        self._guard = self._stays = self._last = None
        sheet, self._sheet = self._sheet, None
        if sheet is not None:
            motion.stop(sheet, 'flies')
            sheet.hide()
            sheet.deleteLater()
        self._leave_video()

    def _leave_video(self):
        if self._video is not None:
            self._ahead.end()
            self._video.deleteLater()
            self._video = self._ahead = None

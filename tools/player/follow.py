"""The list follows the file that plays: when another one begins, it goes there. Somebody who has scrolled away from it is left alone until
they come back, by scrolling or with the button and Ctrl+L."""
from __future__ import annotations

from contextlib import contextmanager

from PySide6.QtCore import QEvent, QObject, Signal

from core import motion, moves


class Follower(QObject):
    away = Signal(bool)             # is the playing file out of sight?

    def __init__(self, view, session):
        super().__init__(view)
        self.view, self.session = view, session
        self.following = True
        self.is_away = False
        self._own = False           # the list is being moved by the app, not by somebody
        self._move = None           # the app's own movement, while it is under way
        self._current = None
        self.bar = view.verticalScrollBar()
        self.bar.valueChanged.connect(self._scrolled)
        self.bar.rangeChanged.connect(self.look)
        view.viewport().installEventFilter(self)
        session.changed.connect(self.changed)

    def eventFilter(self, _port, event):        # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize):
            if self.following and not self._in_sight():         # the page is opened: the list begins at the playing file
                with self.own():
                    self._there(soft=False)
            self.look()
        return False

    @contextmanager
    def own(self):
        """What moves the list in here is no reader who scrolls."""
        before, self._own = self._own, True
        try:
            yield
        finally:
            self._own = before

    def _row(self) -> int | None:
        return self.view.entries.place.get(self.session.current)

    def _in_sight(self) -> bool:
        row = self._row()
        if row is None:
            return False
        middle = (row + 0.5) * self.view.high - self.bar.value()
        return 0 <= middle < self.view.viewport().height()

    def _scrolled(self, _value):
        if not self._own and (self._move is None or motion.running(self.bar, 'scroll') is not self._move):
            self._move = None
            self.following = self._row() is None or self._in_sight()
        self.look()

    def look(self, *_):
        """Is the playing file in sight now?"""
        away = self.session.current is not None and not self._in_sight()
        if away != self.is_away:
            self.is_away = away
            self.away.emit(away)

    def changed(self):
        """Another file may play."""
        if self.session.current is not self._current:
            self._current = self.session.current
            if self.following and self._row() is not None and not self._in_sight():
                self._there()
            self.look()

    def _there(self, soft: bool = True):
        """The playing file in the middle of the list."""
        row, high = self._row(), self.view.high
        if row is None:
            return
        wanted = round((row + 0.5) * high - self.view.viewport().height() / 2)
        with self.own():
            if soft:
                moves.scroll_to(self.view, wanted)
                self._move = motion.running(self.bar, 'scroll')
            else:
                self.bar.setValue(wanted)

    def go(self):
        """Back to it, for whoever asks for it."""
        self.following = True
        self._there()
        self.look()

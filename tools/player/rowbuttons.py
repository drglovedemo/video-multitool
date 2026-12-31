"""Two small buttons on the row under the mouse: play it next, take it out. The right-click menu and the keys do the same.

After a click they stay where they are for as long as a double click lasts and do nothing: the next row has moved up under the mouse, and a
second click must not take that one too, or play it."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QAbstractItemView, QApplication, QHBoxLayout, QWidget

from core import theme
from core.widgets import button, set_icon

from . import texts

SIDE, FREE = 26, 6              # px: a button, and what stays free at the row's end
AWAY = {QEvent.Type.Leave, QEvent.Type.Wheel, QEvent.Type.Hide, QEvent.Type.Resize, QEvent.Type.MouseButtonPress}


class RowButtons(QWidget):
    def __init__(self, view):
        super().__init__(view.viewport())
        self.view, self.entry = view, None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(2)
        self.next = self._button('play-next', texts.PLAY_NEXT, lambda: self._do(view.session.play_next))
        self.take = self._button('close', texts.REMOVE, lambda: self._do(view.session.remove))
        for key in (self.next, self.take):
            line.addWidget(key)
        self._rest = QTimer(self, singleShot=True, timeout=self._look)
        self.hide()
        view.viewport().installEventFilter(self)
        view.verticalScrollBar().valueChanged.connect(self.away)
        view.entries.modelReset.connect(self.away)

    @staticmethod
    def _button(icon: str, words: str, slot):
        made = button('', slot, 'icon', words)
        made.setAccessibleName(words)
        set_icon(made, icon, 16)
        made.setFixedSize(SIDE, SIDE)
        made.setFocusPolicy(Qt.FocusPolicy.NoFocus)         # for the mouse only: the list has keys for both
        return made

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        theme.fill(QPainter(self), self.rect(), theme.PALETTE['hover'], min(9, theme.look().corner))

    def eventFilter(self, _port, event):        # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Enter or kind == QEvent.Type.MouseMove and not event.buttons():
            self.over(event.position().toPoint())
        elif kind in AWAY and not (kind == QEvent.Type.Leave and self.underMouse()):
            self.away()
        return False

    def leaveEvent(self, event):        # noqa: N802
        super().leaveEvent(event)
        if not self._rest.isActive():
            self._look()

    def room(self, entry) -> int:
        """px at the end of this file's row that the words leave free for them."""
        return self.width() if entry is self.entry and not self.isHidden() else 0

    def away(self, *_):
        if not self._rest.isActive():
            self.entry = None
            self.hide()
            self.view.viewport().update()

    def _look(self):
        """Where is the mouse now?"""
        port = self.view.viewport()
        at = port.mapFromGlobal(self.cursor().pos())
        self.over(at) if port.rect().contains(at) else self.away()

    def over(self, at: QPoint):
        """The mouse is here."""
        if self._rest.isActive():
            return
        index = self.view.indexAt(at)
        if not index.isValid() or self.view.state() == QAbstractItemView.State.DraggingState:
            self.away()
            return
        entry = self.view.entries.shown[index.row()]
        if entry is self.entry and self.isVisible():
            return
        self.entry = entry
        self.next.setVisible(entry is not self.view.session.current)
        self.adjustSize()
        row = self.view.visualRect(index)
        self.move(row.right() + 1 - self.width() - FREE, row.top() + (row.height() - self.height()) // 2)
        self.show()
        self.raise_()
        self.view.viewport().update()

    def _do(self, what):
        entry = self.entry
        if entry is None or self._rest.isActive():
            return
        self._rest.start(QApplication.doubleClickInterval())
        self.entry = None
        what([entry])

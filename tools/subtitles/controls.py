"""Two small controls of this page: words that give way, and a button with a list of choices."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy, QToolTip

from core.widgets import MenuButton


class ShortLabel(QLabel):
    """Words that are shortened when the room ends, whole in the tooltip. Only what is painted is shortened."""

    def __init__(self, role: str | None = None, where=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self.where = where
        if role:
            self.setProperty('role', role)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def set_words(self, text: str):
        self.setText(' '.join(text.split()))
        self.setAccessibleName(self.text())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), self.where, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def sizeHint(self):         # noqa: N802 (Qt's name)
        hint = super().sizeHint()
        hint.setWidth(self.fontMetrics().horizontalAdvance(self.text()) + 4)
        return hint

    def minimumSizeHint(self):  # noqa: N802
        hint = super().minimumSizeHint()
        hint.setWidth(40)
        return hint

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            if self.is_cut():
                QToolTip.showText(event.globalPos(), self.text(), self)
            return True
        return super().event(event)

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(self.alignment()), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()


class Pick(MenuButton):
    """Shows the chosen one of its ``names`` ({key: words})."""
    picked = Signal(object)

    def __init__(self, names: dict, name: str, value, tips: dict | None = None):
        super().__init__('', role='menu')
        self.setProperty('words', 'true')
        self.names, self.name = names, name
        self.actions_ = {}
        for key, words in names.items():
            action = self.add_action(words, lambda _checked=False, key=key: self._pick(key), (tips or {}).get(key, ''))
            action.setCheckable(True)
            self.actions_[key] = action
        self.setToolTip(name)
        self.set_value(value)

    def _pick(self, key):
        self.set_value(key)
        self.picked.emit(key)

    def set_value(self, key):
        self.value = key
        self.setText(self.names[key])
        self.setAccessibleName(f'{self.name}: {self.names[key]}')
        for other, action in self.actions_.items():
            action.setChecked(other == key)

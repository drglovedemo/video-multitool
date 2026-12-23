"""One line of words that gives way when the room ends, for names of files and other words of any length."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy, QToolTip


class ShortLabel(QLabel):
    """Words that give way when the room ends: shortened in the middle (names) or at the end, whole in the tooltip. Only what is
    painted is shortened: a label that changed its text while it is being laid out would start the layout again."""

    def __init__(self, role: str | None = None, where=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self.where = where
        if role:
            self.setProperty('role', role)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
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

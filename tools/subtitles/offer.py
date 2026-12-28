"""After a crash: the lines that were in no file yet. They are only offered; nothing comes back by itself."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core import moves, theme
from core.shortlabel import ShortLabel
from core.widgets import button

from . import recovery, texts


class Offer(QWidget):
    """``wanted``: a ``recovery.Before`` is to come back. The page says ``answered`` once it has."""
    wanted = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.some = recovery.found()
        self.words = ShortLabel()
        self.back = button(texts.BRING_BACK, lambda: self.wanted.emit(self.some[0]), 'outlined', texts.BRING_BACK_TIP)
        self.forget = button(texts.FORGET, self._forget)
        row = QHBoxLayout(self)
        row.setContentsMargins(theme.SIDE, 4, theme.SIDE - 9, 8)
        row.setSpacing(8)
        row.addWidget(self.words)
        row.addSpacing(8)
        row.addWidget(self.back)
        row.addWidget(self.forget)
        row.addStretch(1)
        self._show()

    def _forget(self):
        before = self.some[0]
        with moves.change(self.parentWidget()):
            self.answered(before)
        before.forget()

    def answered(self, before):
        self.some = [one for one in self.some if one is not before]
        self._show()

    def _show(self):
        if self.some:
            self.words.set_words(texts.NOT_SAVED_YET.format(name=self.some[0].video.name))
        self.setVisible(bool(self.some) and self.parentWidget() is not None)

    def lock(self, busy: bool):
        self.back.setEnabled(not busy)

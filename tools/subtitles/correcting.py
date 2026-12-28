"""The line of controls under the lines: move them, divide them, delete them, take a change back."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core.widgets import Pick, button, label

from . import texts


class Correcting(QWidget):
    """``moved``: (seconds, 'all' | 'on' | 'chosen')."""
    moved = Signal(float, str)
    added = Signal()
    split = Signal()
    deleted = Signal()
    undone = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.whose = Pick(texts.WHOSE, texts.WHOSE_NAME, 'all')
        self.step = Pick(texts.STEPS, texts.STEP_NAME, '0.5')
        self.earlier = button(texts.EARLIER, lambda: self._move(-1))
        self.later = button(texts.LATER, lambda: self._move(1))
        self.add = button(texts.ADD_LINE, self.added.emit, tip=texts.ADD_LINE_TIP)
        self.divide = button(texts.SPLIT, self.split.emit, tip=texts.SPLIT_TIP)
        self.delete = button(texts.DELETE, self.deleted.emit, tip=texts.DELETE_TIP)
        self.undo = button(texts.UNDO, self.undone.emit, tip=texts.UNDO_TIP)
        for item in (self.earlier, self.later):
            item.setAutoRepeat(True)
        for item in (self.whose, self.step):
            item.setProperty('low', True)
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        line.addWidget(label(texts.MOVE, 'dim'))
        for item in (self.whose, self.step, self.earlier, self.later):
            line.addWidget(item)
        line.addStretch(1)
        for item in (self.add, self.divide, self.delete, self.undo):
            line.addWidget(item)

    def _move(self, direction: int):
        self.moved.emit(direction * float(self.step.value), self.whose.value)

    def show_state(self, lines: int, chosen: int, can_split: bool, can_undo: bool, busy: bool):
        some = lines > 0 and not busy
        for item in (self.whose, self.step, self.earlier, self.later):
            item.setEnabled(some)
        self.add.setEnabled(not busy)
        self.divide.setEnabled(some and can_split)
        self.delete.setEnabled(some and chosen > 0)
        self.undo.setEnabled(can_undo and not busy)

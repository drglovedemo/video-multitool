"""The small window "Split…": the whole video in pieces of the same length, or in so many of them."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from core import motion, moves, timefield, words
from core.stepper import Stepper
from core.widgets import Segmented, button, label, set_role

from . import logic, texts

EVERY, INTO = 'every', 'into'
_USUAL = (1, 2, 5, 10, 30, 60, 120, 300, 600, 900, 1800)         # s: the one that gives a handful of pieces is there at first
_BOX = 120                                              # px


class SplitWindow(QDialog):
    """``go(pieces)``: a list of logic.Part. ``marked``: there are marks already, which the pieces replace."""
    go = Signal(list)

    def __init__(self, clip, length: float, marked: bool, parent=None):
        super().__init__(parent)
        self.clip, self.length, self.marked = clip, length, marked
        self.setWindowTitle(texts.SPLIT_TITLE)
        self.setFixedWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(0)
        self.way = Segmented(list(texts.SPLIT_WAYS.items()), EVERY)
        self.way.setAccessibleName(texts.SPLIT_HOW)
        self.way.on_change(lambda _way: self._turn())
        layout.addWidget(self.way, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(14)
        self.every = QLineEdit(words.clock(next((usual for usual in _USUAL if length / usual <= 10), _USUAL[-1])))
        self.every.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.every.setFixedWidth(_BOX)
        self.every.textChanged.connect(lambda _text: self._refresh())
        self.into = Stepper()
        self.into.setRange(2, logic.MOST_PIECES)
        self.into.setValue(2)
        self.into.valueChanged.connect(lambda _value: self._refresh())
        self.rows = {}
        for key, name, box in ((EVERY, texts.SPLIT_EVERY, self.every), (INTO, texts.SPLIT_INTO, self.into)):
            box.setAccessibleName(name)
            said = label(name)
            said.setBuddy(box)
            line = QHBoxLayout()
            line.addWidget(said, 1)
            line.addWidget(box)
            layout.addLayout(line)
            self.rows[key] = said, box
        layout.addSpacing(12)
        self.note = label('', 'dim', wrap=True)
        layout.addWidget(self.note)
        self.replaces = label(texts.SPLIT_REPLACES if marked else '', 'dim', wrap=True)
        self.replaces.setVisible(marked)
        layout.addWidget(self.replaces)
        layout.addSpacing(18)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addStretch(1)
        foot.addWidget(button(texts.CANCEL, self.reject, 'outlined'))
        self.main = button(texts.SPLIT_MARK, self._go, 'primary')
        self.main.setDefault(True)
        foot.addWidget(self.main)
        layout.addLayout(foot)
        self._refresh()
        self.every.setFocus()
        self.every.selectAll()

    def pieces(self) -> tuple[list, str]:
        """(the pieces, why they cannot be marked or '')."""
        if self.way.value() == INTO:
            each = self.length / self.into.value()
        else:
            each = timefield.read(self.every.text())
            if not each:
                return [], timefield.texts.WRONG
            if (count := math.ceil(self.length / each - 1e-6)) > logic.MOST_PIECES:
                return [], texts.SPLIT_TOO_MANY.format(count=count, most=logic.MOST_PIECES)
        if each < logic.SHORTEST_PIECE:
            return [], texts.SPLIT_SHORT
        into = self.into.value() if self.way.value() == INTO else None
        return logic.pieces(self.clip, self.length, every=None if into else each, into=into), ''

    def _turn(self):
        with moves.change(self, duration=motion.QUICK, pressed=True):
            self._refresh()

    def _refresh(self):
        for key, items in self.rows.items():
            for item in items:
                item.setVisible(key == self.way.value())
        pieces, wrong = self.pieces()
        if pieces:
            first, last = pieces[0].seconds, pieces[-1].seconds
            said = texts.SPLIT_GIVES.format(count=len(pieces), length=self._length(first))
            if self._length(first) != self._length(last):
                said = texts.SPLIT_LAST.format(pieces=said, last=self._length(last))
        self.note.setText(wrong or said + '.')
        set_role(self.note, 'warning' if wrong else 'dim')
        self.main.setEnabled(not wrong)
        self.layout().activate()
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))

    def _length(self, seconds: float) -> str:
        return texts.SECONDS.format(seconds=f'{seconds:.1f}') if seconds < 60 else words.clock(round(seconds))

    def _go(self):
        pieces, wrong = self.pieces()
        if not wrong:
            self.accept()
            self.go.emit(pieces)

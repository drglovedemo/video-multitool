"""The list of the lines: choosing them, correcting them where they stand, writing a new one between them."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace

from PySide6.QtCore import QCoreApplication, QEvent, QItemSelection, QItemSelectionModel, QItemSelectionRange, QTimer, Qt, Signal
from PySide6.QtWidgets import QAbstractItemDelegate, QAbstractItemView, QHeaderView, QTableView

from core.widgets import style_table

from . import texts
from .lines import END, START, WORDS, Lines

TIME = 96               # px


class LineTable(QTableView):
    """``picked``: other lines are chosen. ``said``, ``timed``: as in ``Lines``, once the box in the line has closed. ``wrote``: the new
    line has its words (a ``Cue``). ``dropped``: it was left without any, and is gone again."""
    picked = Signal()
    said = Signal(int, str)
    timed = Signal(int, int, str)
    wrote = Signal(object)
    dropped = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lines = Lines(self)
        self.fresh = None               # the new line, while its words are being typed: it is nowhere but in this list
        self._answered = False
        self.setModel(self.lines)
        style_table(self, 28)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.setAccessibleName(texts.SAID)
        header = self.horizontalHeader()
        header.setSectionsClickable(False)
        # Its own, always empty: to paint itself it asks for each column whether all of its rows are chosen, 40 ms with 5,000 lines.
        header.setSelectionModel(QItemSelectionModel(self.lines, header))
        for column in (START, END):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(column, TIME)
        header.setSectionResizeMode(WORDS, QHeaderView.ResizeMode.Stretch)
        self.lines.said.connect(self._note_answer)
        self.lines.said.connect(self._said, Qt.ConnectionType.QueuedConnection)
        self.lines.timed.connect(self.timed, Qt.ConnectionType.QueuedConnection)
        self.itemDelegate().closeEditor.connect(self._closed)
        self.selectionModel().selectionChanged.connect(lambda *_: self.picked.emit())

    # ----- choosing -----
    def chosen(self) -> list[int]:
        """(Qt's own ``selectedRows`` takes longer than all the rest when a whole film is chosen.)"""
        return sorted({row for part in self.selectionModel().selection() for row in range(part.top(), part.bottom() + 1)})

    def choose(self, rows):
        """These, and no others; the first of them is the current one. Neighbours are chosen as one block: one by one, each costs more than
        the one before (1,900 lines took 25 s)."""
        rows, picks, blocks, first = sorted(set(rows)), self.selectionModel(), QItemSelection(), 0
        for number, row in enumerate(rows, 1):
            if number == len(rows) or rows[number] != row + 1:
                blocks.append(QItemSelectionRange(self.lines.index(rows[first], 0), self.lines.index(row, WORDS)))
                first = number
        if rows:
            picks.setCurrentIndex(self.lines.index(rows[0], WORDS), QItemSelectionModel.SelectionFlag.NoUpdate)
        picks.select(blocks, QItemSelectionModel.SelectionFlag.ClearAndSelect)

    def show_cues(self, cues):
        self.fresh = None
        self.lines.show_cues(cues)

    # ----- a new line -----
    def editing(self) -> bool:
        return self.state() == QAbstractItemView.State.EditingState

    def finish(self):
        """What is being typed counts, as if Enter had been pressed: something else is about to happen to the lines."""
        box = self.indexWidget(self.currentIndex()) if self.editing() else None
        if box is not None:
            self.commitData(box)
            self.closeEditor(box, QAbstractItemDelegate.EndEditHint.NoHint)
            QCoreApplication.sendPostedEvents(self, QEvent.Type.MetaCall)       # (its answer waits there)

    def write(self, cue):
        """Room for one more line at its place, ready for its words."""
        cues = self.lines.cues
        at = bisect_right([other.start for other in cues], cue.start)
        self.lines.show_cues((*cues[:at], cue, *cues[at:]))
        self.fresh, self._answered = cue, False
        self.choose([at])
        self.scrollTo(self.lines.index(at, WORDS))
        self.setFocus()
        self.edit(self.lines.index(at, WORDS))

    def _note_answer(self, _row, _text):
        self._answered = True

    def _said(self, row: int, text: str):
        cue, self.fresh = self.fresh, None
        if cue is None:
            self.said.emit(row, text)
        elif text.strip():
            self.wrote.emit(replace(cue, text=text))
        else:
            self.dropped.emit()

    def _closed(self, *_):
        if self.fresh is not None and not self._answered:       # left with Esc
            QTimer.singleShot(0, self, self._leave)

    def _leave(self):
        if self.fresh is not None and not self._answered:
            self.fresh = None
            self.dropped.emit()

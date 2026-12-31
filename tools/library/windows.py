"""The windows Tidy names, Number episodes and Rename files: what is there now, what it would be, and a tick for every line. They change nothing
themselves: the page takes what was ticked (``go``)."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from core import tags, theme
from core.flow import FlowRow
from core.stepper import Stepper
from core.widgets import EmptyHint, Pick, RowDelegate, button, label, style_table

from . import rename, texts, tidy
from .edits import BOXES, words_of

TYPING_MS = 200                 # the list follows this long after the last letter
SIZE = 860, 520                 # px
FILE, NOW, NEW = range(3)


@dataclass
class Line:
    """One video in the list. ``value``: what the page gets when it is ticked; None: it stays as it is, and ``new`` says why."""
    key: str
    file: str
    now: str
    new: str
    value: object = None
    sure: bool = True
    tip: str = ''


def said(changes: dict[str, str], now: dict[str, str]) -> tuple[str, str]:
    """The details that change, before and after, each in one line."""
    return _line({name: now.get(name) or '' for name in changes}, ''), _line(changes, texts.EMPTY)


def _line(details: dict[str, str], empty: str) -> str:
    """"Title: Tides · S01E02". ``empty``: what stands for a detail that is taken out; '' leaves it out."""
    words = {name: value.strip() or empty for name, value in details.items() if value.strip() or empty}
    both = all(words.get(name, '').isdigit() for name in tags.NUMBERS)
    found = []
    for name in tidy.ALL:
        if both and name in tags.NUMBERS:
            if name == 'season':
                found.append(texts.SEASON_AND_EPISODE.format(**{number: words[number] for number in tags.NUMBERS}))
        elif name in words:
            found.append(texts.FIELD_IS.format(field=texts.FIELDS[name], value=words[name]))
    return '  ·  '.join(found) or texts.EMPTY.capitalize()


class ChangesWindow(QDialog):
    """``lines()`` says what would change; ``look`` asks it again and shows it."""
    go = Signal(object)                 # {key: value} of what is ticked, in the order of the list

    def __init__(self, title: str, note: str, apply, apply_none: str, parent=None, *, ticks: bool = True):
        super().__init__(parent)
        self._apply, self._apply_none, self._with_ticks = apply, apply_none, ticks
        self._ticks: dict[str, bool] = {}               # set by hand: they stay when the choices above change
        self.shown: list[Line] = []
        self.setWindowTitle(title)
        self.resize(*SIZE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        self.choices = QVBoxLayout()
        self.choices.setSpacing(8)
        layout.addLayout(self.choices)
        self.list = QTreeWidget()
        self.list.setAccessibleName(texts.CHANGES_LIST)
        self.list.setHeaderLabels([texts.FILE, texts.BEFORE, texts.AFTER])
        style_table(self.list)
        self.list.setRootIsDecorated(False)
        self.list.setAllColumnsShowFocus(True)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setItemDelegate(RowDelegate(self.list))
        header = self.list.header()
        header.setStretchLastSection(False)
        for column in (FILE, NOW, NEW):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.list.itemChanged.connect(self._ticked)
        self.hint = EmptyHint(self.list, texts.NOTHING_TO_CHANGE)
        layout.addWidget(self.list, 1)
        under = QHBoxLayout()
        under.setSpacing(8)
        self.note = label(note, 'dim', wrap=True)
        under.addWidget(self.note, 1)
        self.all_key, self.none_key = button(texts.TICK_ALL, lambda: self._tick_all(True)), button(texts.TICK_NONE, lambda: self._tick_all(False))
        for key in (self.all_key, self.none_key):
            key.setVisible(ticks)
            under.addWidget(key, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(under)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addStretch(1)
        foot.addWidget(button(texts.CANCEL, self.reject, 'outlined'))
        self.main = button(apply_none, self._go, 'primary')
        self.main.setDefault(True)
        foot.addWidget(self.main)
        layout.addLayout(foot)
        self._typing = QTimer(self, singleShot=True, interval=TYPING_MS)
        self._typing.timeout.connect(self.look)

    def lines(self) -> list[Line]:
        raise NotImplementedError

    def look(self):
        self._typing.stop()
        self.shown = self.lines()
        rows = []
        for line in self.shown:
            row = QTreeWidgetItem([line.file, line.now, line.new])
            for column, text in enumerate((line.tip or line.file, line.now, line.new if line.sure else f'{line.new}\n{texts.GUESS}')):
                row.setToolTip(column, text)
            if line.value is None:
                row.setForeground(NEW, QColor(theme.PALETTE['muted']))
            elif self._with_ticks:
                row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                row.setCheckState(FILE, Qt.CheckState.Checked if self._ticks.get(line.key, line.sure) else Qt.CheckState.Unchecked)
            row.setForeground(NOW, QColor(theme.PALETTE['muted']))
            rows.append(row)
        blocked = self.list.blockSignals(True)
        self.list.clear()
        self.list.addTopLevelItems(rows)
        self.list.blockSignals(blocked)
        self.hint.refresh()
        self._count()

    def _ticked(self, row: QTreeWidgetItem, column: int):
        if column == FILE:
            self._ticks[self.shown[self.list.indexOfTopLevelItem(row)].key] = row.checkState(FILE) == Qt.CheckState.Checked
            self._count()

    def _tick_all(self, on: bool):
        blocked = self.list.blockSignals(True)
        for number, line in enumerate(self.shown):
            if line.value is not None:
                self._ticks[line.key] = on
                self.list.topLevelItem(number).setCheckState(FILE, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.list.blockSignals(blocked)
        self.list.viewport().update()
        self._count()

    def chosen(self) -> dict:
        return {line.key: line.value for line in self.shown if line.value is not None and (not self._with_ticks or self._ticks.get(line.key, line.sure))}

    def _count(self):
        count = len(self.chosen())
        self.main.setText(self._apply.format(count=count) if count else self._apply_none)
        self.main.setEnabled(bool(count))
        for key in (self.all_key, self.none_key):
            key.setEnabled(any(line.value is not None for line in self.shown))

    def _go(self):
        if self._typing.isActive():             # Enter right after typing: it was not seen yet
            self.look()
        elif found := self.chosen():
            self.accept()
            self.go.emit(found)


class TidyWindow(ChangesWindow):
    """``videos``: (the key, the file as the list shows it, with its edits)."""

    def __init__(self, videos, parent=None):
        super().__init__(texts.TIDY_TITLE, texts.NOT_SAVED_NOTE, texts.APPLY, texts.APPLY_NONE, parent)
        self._videos = [(key, video, {name: words_of(video, name) for name in BOXES}, tags.stores_by_name(video.path)) for key, video in videos]
        ways = FlowRow(spacing=16)
        self.clean, self.fill = QCheckBox(texts.TIDY_CLEAN), QCheckBox(texts.TIDY_FILL)
        for box, tip in ((self.clean, texts.TIDY_CLEAN_TIP), (self.fill, texts.TIDY_FILL_TIP)):
            box.setToolTip(tip)
            box.setChecked(True)
            box.toggled.connect(lambda _on: self.look())
            ways.addWidget(box)
        self.choices.addLayout(ways)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.find, self.replace = QLineEdit(), QLineEdit()
        for words, box in ((texts.FIND, self.find), (texts.REPLACE, self.replace)):
            name = label(words, 'dim')
            name.setBuddy(box)
            box.setAccessibleName(words)
            box.textChanged.connect(lambda _text: self._typing.start())
            line.addWidget(name)
            line.addWidget(box, 1)
        self.where = Pick(texts.WHERE_NAMES, texts.WHERE, 'both')
        self.where.picked.connect(lambda *_: self.look())
        line.addWidget(self.where)
        self.choices.addLayout(line)
        self.look()

    def lines(self) -> list[Line]:
        options = tidy.Options(self.clean.isChecked(), self.fill.isChecked(), self.find.text(), self.replace.text(), self.where.value)
        found = []
        for key, video, now, holds in self._videos:
            proposal = tidy.propose(now, video.path.stem, options, holds)
            if proposal.changes:
                found.append(Line(key, video.path.name, *said(proposal.changes, now), proposal.changes, proposal.sure, str(video.path)))
        return found


class NumberWindow(ChangesWindow):
    """1, 2, 3 ... over the chosen videos, in the order of the list."""

    def __init__(self, videos, parent=None):
        self._videos = [(key, video) for key, video in videos if 'episode' in tags.stores_by_name(video.path)]
        left_out = len(videos) - len(self._videos)
        note = ' '.join([texts.NUMBER_NOTE, *([texts.NUMBER_LEFT_OUT.format(count=left_out)] if left_out else []), texts.NOT_SAVED_NOTE])
        super().__init__(texts.NUMBER_TITLE, note, texts.APPLY, texts.APPLY_NONE, parent, ticks=False)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.first = Stepper()
        self.first.setRange(0, max(0, 9999 - max(0, len(self._videos) - 1)))
        self.first.setValue(1)
        self.first.setAccessibleName(texts.NUMBER_FROM)
        self.first.valueChanged.connect(lambda _value: self.look())
        name = label(texts.NUMBER_FROM)
        name.setBuddy(self.first)
        line.addWidget(name)
        line.addWidget(self.first)
        line.addStretch(1)
        self.choices.addLayout(line)
        self.look()
        self.first.setFocus()

    def lines(self) -> list[Line]:
        found = []
        for number, (key, video) in enumerate(self._videos, self.first.value()):
            new = {'episode': str(number)}
            now = {'episode': words_of(video, 'episode')}
            found.append(Line(key, video.path.name, *said(new, now), new, tip=str(video.path)))
        return found


class RenameWindow(ChangesWindow):
    """``looked(found)`` brings what the disk says (``rename.look``), read beside the window. ``pattern``: the one chosen last."""

    def __init__(self, videos, edited, pattern: str = '', parent=None):
        super().__init__(texts.RENAME_TITLE, texts.RENAME_NOTE, texts.RENAME_APPLY, texts.RENAME_NONE, parent)
        self._videos, self._edited, self._seen = list(videos), set(edited), None
        self.list.setColumnHidden(NOW, True)
        self.list.setHeaderLabels([texts.BEFORE, '', texts.AFTER])
        line = QHBoxLayout()
        line.setSpacing(12)
        self.pattern = Pick(texts.RENAME_PATTERNS, texts.RENAME_HOW, pattern if pattern in rename.PATTERNS else 'episode')
        self.pattern.picked.connect(lambda *_: self.look())
        line.addWidget(label(texts.RENAME_HOW))
        line.addWidget(self.pattern)
        line.addStretch(1)
        self.choices.addLayout(line)
        self.hint.setText(texts.LOOKING_AT)
        self.look()

    def looked(self, found):
        if isinstance(found, Exception):
            self.hint.setText(str(found))
            return
        self._seen = found
        self.hint.setText(texts.NOTHING_TO_CHANGE)
        self.look()

    def lines(self) -> list[Line]:
        if self._seen is None:
            return []
        planned = rename.plan(self._videos, self.pattern.value, self._seen, self._edited)
        return [Line(one.video.key, one.video.now.path.name, '', one.name or one.why, one.name or None, tip=str(one.video.now.path)) for one in planned]

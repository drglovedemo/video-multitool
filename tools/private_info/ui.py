"""The "Remove private info" page: choose files, see what they tell, save copies that no longer do.

One file fills the page; several stand in the list as one line each, which opens to what that file tells. Reading and saving are
jobs; the originals are only read.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QStackedWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core import media, moves, safety, theme
from core.bus import busy_note
from core.emptypage import EmptyArea
from core.errors import Cancelled, MultitoolError
from core.jobs import FAILED
from core.result import ResultRow
from core.widgets import add_shortcut, button, label, page, set_action

from . import logic, plain, texts

CELL = 32                   # px around the words in the first column
ROW_HIGH = 26
NAMED = 3                   # so many names of files in a sentence
OPEN = 3                    # so many files that were not cleaned show the reason without a click


@dataclass(eq=False)
class Entry:
    path: Path
    report: logic.Report | None = None
    problem: str = ''       # why it could not be read, or why no copy was saved
    saved: Path | None = None
    working: bool = False
    item: QTreeWidgetItem | None = None
    why: list = field(default_factory=list)     # the lines under it that say the problem

    def tells(self) -> bool:
        return self.report is not None and bool(self.report.findings or self.report.partial)

    def waits(self) -> bool:
        """It tells something, and there is no clean copy of it yet."""
        return self.tells() and (self.saved is None or not self.saved.exists())


class Told(QObject):
    """What the jobs' threads tell the page."""

    reading = Signal(object, int, int)      # the job, its file's number, how many
    saving = Signal(object, int, int)       # the entry, its number, how many
    saved = Signal(object, object)          # the entry, its copy
    failed = Signal(object, str)            # the entry, why


class PrivateInfoPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.entries: list[Entry] = []
        self.note = ''                          # what was left out of what was given
        self.problem = ''                       # why there is no file, or why the job could not go on
        self.stopped = False
        self.job = None
        self.told = Told(self)
        self.told.reading.connect(self._reading_one)
        self.told.saving.connect(self._saving_one)
        self.told.saved.connect(self._saved_one)
        self.told.failed.connect(self._failed_one)
        self.reading: object | None = None      # the job that reads, while it is the newest
        self.unanswered = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        command = QHBoxLayout()
        command.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        self.choose = button(texts.CHOOSE, self.choose_file, 'line')
        self.main = button(texts.SAVE, self.press, 'main')
        command.addWidget(self.choose)
        command.addStretch(1)
        command.addWidget(self.main)
        layout.addLayout(command)
        add_shortcut(self, 'Ctrl+O', self.choose_file, shown_on=self.choose)
        add_shortcut(self, 'Ctrl+S', self.save, shown_on=self.main)
        self.save_tip = self.main.toolTip()

        self.stack = QStackedWidget()
        self.empty = EmptyArea(texts.DROP, texts.DESCRIPTION)
        self.empty_words = self.empty.words
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self._found())
        body = QVBoxLayout()
        body.setContentsMargins(theme.SIDE, 8, theme.SIDE, 14)
        body.setSpacing(10)
        body.addWidget(self.stack, 1)
        self.state = ResultRow(ctx.bus, 'private_info')
        body.addWidget(self.state)
        layout.addLayout(body, 1)
        theme.bind(self, self._refresh)

    # ----- the parts -----
    def _found(self) -> QWidget:
        found = QWidget()
        box = QVBoxLayout(found)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        self.headline = label('', 'heading', wrap=True)
        self.file_name = label('', 'dim', wrap=True)
        self.file_name.setTextFormat(Qt.TextFormat.PlainText)
        tree = self.tree = QTreeWidget()
        tree.setColumnCount(2)
        tree.setWordWrap(True)
        tree.setAccessibleName(texts.LIST_NAME)
        tree.header().setSectionsMovable(False)
        self.note_line = label(texts.NAME_STAYS, 'dim', wrap=True)
        box.addWidget(self.headline)
        box.addWidget(self.file_name)
        box.addWidget(tree, 1)
        box.addWidget(self.note_line)
        box.addStretch(0)                       # without the list, the words stay together at the top
        return found

    # ----- reading -----
    @property
    def alone(self) -> Entry | None:
        """The file, if there is just one."""
        return self.entries[0] if len(self.entries) == 1 else None

    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video', 'image', 'audio'))))
        where = str(self.entries[0].path.parent) if self.entries else ''
        chosen, _ = QFileDialog.getOpenFileNames(self, texts.CHOOSE_TITLE, where,
                                                 f'{texts.FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(chosen)

    def accept_files(self, paths) -> str | None:
        """Read every picture, video and sound file of these files and folders, in place of those on the page."""
        if self.saving():
            return busy_note(texts.TITLE)
        if self.reading is not None and self.reading.active:
            self.reading.cancel()
        paths = list(paths)
        self.entries, self.note, self.problem, self.stopped = [], '', '', False

        def read(job):
            try:
                files, note = logic.choose(paths)
            except MultitoolError as error:     # said on the page, not as a failed job
                return [], '', str(error)
            entries = []
            for number, path in enumerate(files, 1):
                job.token.check()
                self.told.reading.emit(job, number, len(files))
                entries.append(self._look(job, path))
            return entries, note, ''
        self.ctx.bus.status.emit('private_info', texts.STATUS_READING)
        job = self.ctx.jobs.submit(texts.JOB_READ, texts.TITLE, read, on_done=lambda answer: self._read(job, answer),
                                   ask_before_close=False)          # heard only after this returns: ``job`` is set
        self.reading = job
        self._refresh()
        return None

    @staticmethod
    def _look(job, path: Path) -> Entry:
        try:
            return Entry(path, logic.read(path, cancel=job.token))
        except Cancelled:
            raise
        except MultitoolError as error:
            return Entry(path, problem=str(error))
        except OSError:
            raise
        except Exception as error:              # its words could quote the file's details: only its kind is logged
            job.log(type(error).__name__)
            return Entry(path, problem=texts.NOT_READABLE.format(name=path.name))

    def _reading_one(self, job, number: int, count: int):
        if job is self.reading and count > 1:
            self.empty.say(texts.READING_MANY.format(number=number, count=count))

    @moves.gliding(lambda self: [self])
    def _read(self, job, answer):
        if job is not self.reading:                 # other files were chosen meanwhile
            return
        self.reading = None
        self.ctx.bus.status.emit('private_info', '')
        if answer is not None:
            entries, self.note, self.problem = answer
            if len(entries) == 1 and entries[0].report is None:         # nothing to show of it but why
                self.problem, entries = entries[0].problem, []
            self.entries = sorted(entries, key=lambda entry: entry.report is not None)      # what cannot be cleaned first
        elif job.state == FAILED:
            self.problem = job.error
        self._fill()
        self._refresh()

    def _fill(self):
        tree, many = self.tree, len(self.entries) > 1
        tree.clear()
        tree.setHeaderLabels([texts.COLUMNS['file' if many else 'what'], texts.COLUMNS['says']])
        tree.setRootIsDecorated(many)
        modes = QAbstractItemView.SelectionMode
        tree.setSelectionMode(modes.SingleSelection if many else modes.NoSelection)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch if many else QHeaderView.ResizeMode.Fixed)
        if not many:
            widest = max(tree.fontMetrics().horizontalAdvance(word) for word in texts.KINDS.values())
            tree.header().resizeSection(0, widest + CELL)
        for entry in self.entries:
            if many:
                entry.item = QTreeWidgetItem([entry.path.name, ''])
                entry.item.setToolTip(0, str(entry.path))
                tree.addTopLevelItem(entry.item)
                self._show_entry(entry)
            items = self._lines(entry)
            entry.item.addChildren(items) if many else tree.addTopLevelItems(items)

    @staticmethod
    def _lines(entry: Entry) -> list[QTreeWidgetItem]:
        """What the file tells; the name of a kind stands at the first of its lines."""
        items, before = [], ''
        for line in plain.lines(entry.report.findings if entry.report else ()):
            name = texts.KINDS[line.kind]
            item = QTreeWidgetItem(['' if line.kind == before else name, line.says])
            item.setData(0, Qt.ItemDataRole.AccessibleTextRole, name)
            item.setToolTip(1, texts.EXACT.format(words=line.exact) if line.exact else line.says)
            item.setSizeHint(0, QSize(0, ROW_HIGH))
            items.append(item)
            before = line.kind
        return items

    def _show_entry(self, entry: Entry):
        """The line of one of several files."""
        lines = plain.lines(entry.report.findings) if entry.report else []
        if entry.working:
            said = texts.ROW_WORKING
        elif entry.saved is not None:
            said = texts.ROW_SAVED.format(name=entry.saved.name)
        elif entry.problem:
            said = texts.ROW_CANNOT
        elif lines:
            kinds = ', '.join(dict.fromkeys(texts.KINDS[line.kind] for line in lines))
            said = texts.ROW_ONE.format(kinds=kinds) if len(lines) == 1 else texts.ROW_MANY.format(count=len(lines), kinds=kinds)
        else:
            said = texts.ROW_PARTIAL if entry.report.partial else texts.ROW_NOTHING
        entry.item.setText(1, said)
        entry.item.setToolTip(1, entry.problem or said)
        entry.item.setSizeHint(0, QSize(0, ROW_HIGH))
        self._show_why(entry)

    def _show_why(self, entry: Entry):
        """Why it was not cleaned, sentence by sentence under its line, before what it tells."""
        while entry.why:
            entry.item.removeChild(entry.why.pop())
        for number, sentence in enumerate(re.split(r'(?<=[.!?…]) +', entry.problem) if entry.problem else ()):
            item = QTreeWidgetItem([sentence])
            item.setToolTip(0, sentence)
            item.setSizeHint(0, QSize(0, ROW_HIGH))
            entry.item.insertChild(number, item)
            item.setFirstColumnSpanned(True)
            entry.why.append(item)
        if entry.problem and sum(bool(one.problem) for one in self.entries) <= OPEN:
            entry.item.setExpanded(True)

    # ----- saving -----
    def saving(self) -> bool:
        return self.unanswered

    def ready(self) -> list[Entry]:
        """What a press of the button saves: with several files only those that have no clean copy yet."""
        return [entry for entry in self.entries if (entry.tells() if self.alone else entry.waits())]

    def can_save(self) -> bool:
        return bool(self.ready()) and not self.saving()

    def press(self):
        if self.saving():
            if not self.alone:
                self.job.cancel()
        else:
            self.save()

    def save(self):
        if not self.can_save():
            return
        entries, root, alone = self.ready(), safety.output_folder(), self.alone is not None
        self.problem, self.note, self.stopped = '', '', False
        for entry in entries:
            entry.saved, entry.problem = None, ''
            if not alone:
                self._show_entry(entry)

        def work(job):
            guard = self.ctx.guard(root)
            for number, entry in enumerate(entries, 1):
                job.token.check()
                self.told.saving.emit(entry, number, len(entries))
                job.report((number - 1) * 100 / len(entries))
                try:
                    self.told.saved.emit(entry, logic.save(guard, entry.path, job.token.check, cancel=job.token))
                    continue
                except Cancelled:
                    raise
                except (MultitoolError, OSError) as error:
                    if alone:
                        raise
                    problem = str(error)
                except Exception as error:          # an odd file: nothing is saved, and it is said
                    job.log(type(error).__name__)
                    problem = texts.NOT_WRITTEN.format(name=entry.path.name)
                    if alone:
                        raise logic.PrivateError(problem) from None
                self.told.failed.emit(entry, problem)
            return len(entries)
        self.unanswered = True
        self.job = self.ctx.jobs.submit(texts.JOB_SAVE, texts.TITLE, work, on_done=self._save_over)
        self.ctx.bus.status.emit('private_info', texts.STATUS_SAVING)
        self._refresh()

    def _saving_one(self, entry: Entry, number: int, count: int):
        if count > 1:
            self.ctx.bus.status.emit('private_info', texts.STATUS_MANY.format(number=number, count=count))
        entry.working = True
        self._changed(entry)

    def _saved_one(self, entry: Entry, path: Path):
        entry.working, entry.saved = False, path
        self._changed(entry)

    def _failed_one(self, entry: Entry, problem: str):
        entry.working, entry.problem = False, problem
        self._changed(entry)

    def _changed(self, entry: Entry):
        if not self.alone:
            self._show_entry(entry)

    def _save_over(self, result):
        self.unanswered = False
        self.ctx.bus.status.emit('private_info', '')
        for entry in self.entries:
            if entry.working:
                entry.working = False
                self._changed(entry)
        if self.job.state == FAILED:
            self.problem = self.job.error
        self.stopped = result is None and self.job.state != FAILED
        self._refresh()

    # ----- what is shown -----
    def _head(self):
        """The words above and below the list."""
        entries, alone = self.entries, self.alone
        if alone:
            report, count = alone.report, len(plain.lines(alone.report.findings))
            none = texts.FOUND_NONE_PARTIAL if report.partial else texts.FOUND_NONE
            self.headline.setText(none if not count else
                                  texts.FOUND_ONE if count == 1 else texts.FOUND_MANY.format(count=count))
            self.file_name.setText(report.path.name)
            words = [texts.PARTIAL_NOTE] if report.partial else []
            words += [texts.PROFILE_STAYS.format(name=report.profile)] if report.profile else []
            self.note_line.setText(' '.join([*words, *([texts.NAME_STAYS] if count or report.partial else [])]))
            shown = bool(count), bool(self.note_line.text())
        else:
            telling = sum(bool(entry.report and entry.report.findings) for entry in entries)
            cannot = sum(entry.report is None for entry in entries)
            partial = any(entry.report and entry.report.partial for entry in entries)
            self.headline.setText(texts.TELL_MANY.format(telling=telling, count=len(entries)) if telling or cannot or partial else
                                  texts.TELL_NONE.format(count=len(entries)))
            self.file_name.setText('' if not cannot else texts.CANNOT_ONE if cannot == 1 else
                                   texts.CANNOT_MANY.format(count=cannot))
            named = list(dict.fromkeys(entry.report.profile for entry in entries if entry.report and entry.report.profile))
            telling = any(entry.tells() for entry in entries)
            words = [texts.PARTIAL_MANY] if partial else []
            words += [texts.PROFILES_STAY.format(name=named[0])] if named else []
            self.note_line.setText(' '.join([*words, *([texts.NAMES_STAY] if telling else [])]))
            shown = True, bool(self.note_line.text())
        if any(entry.tells() and entry.path.suffix.lower() in ('.heic', '.heif') for entry in entries):
            self.note_line.setText(f'{texts.HEIC_STAYS} {self.note_line.text()}'.strip())
            shown = shown[0], True
        if any(entry.report is not None and media.kind_of(entry.path) == 'video' for entry in entries):
            self.note_line.setText(f'{self.note_line.text()} {texts.FILM_STAYS}'.strip())
            shown = shown[0], True
        self.file_name.setVisible(bool(self.file_name.text()))
        self.tree.setVisible(shown[0])
        self.note_line.setVisible(shown[1])

    @moves.gliding(lambda self: [self])
    def _refresh(self):
        self.stack.setCurrentIndex(1 if self.entries else 0)
        self.empty.say(texts.READING if self.reading is not None else '')
        if self.entries:
            self._head()
        saving, alone, ready = self.saving(), self.alone, self.ready()
        if saving:
            words = texts.SAVING if alone else texts.STOP
        else:
            words = texts.SAVE if len(ready) < 2 else texts.SAVE_MANY.format(count=len(ready))
        set_action(self.main, saving and not alone)
        self.main.setText(words)
        self.main.setAccessibleName(words)
        self.main.setEnabled(bool(ready) and not saving or saving and not alone)
        self.main.setToolTip('' if saving else self.save_tip if ready else texts.NOTHING_YET if not self.entries else
                             texts.ALL_SAVED if any(entry.saved for entry in self.entries) else texts.NOTHING_TO_REMOVE)
        self._say()

    def _say(self):
        saved = [entry.saved for entry in self.entries if entry.saved is not None]
        alone = self.alone
        if self.problem:
            self.state.say(self.problem, sign='warning')
        elif self.saving() or not saved and not self.stopped and not any(entry.problem and entry.report for entry in self.entries):
            self.state.say(self.note, sign='warning' if self.note else None)
        elif alone:
            if not saved:
                self.state.say()
                return
            same = texts.SAME_PICTURE if alone.report.picture else texts.SAME_STREAMS
            words = texts.SAVED_PARTIAL if alone.report.partial else texts.SAVED
            self.state.say(words.format(name=saved[0].name, same=same), saved)
        else:
            missing = [entry.path.name for entry in self.entries if entry.problem]
            self.state.say(self._summary(saved, missing), saved, sign='warning' if missing else 'check' if saved else '')

    def _summary(self, saved: list, missing: list) -> str:
        """What came of several files: how many copies, what was proven, and by name what is not clean."""
        said = [texts.STOPPED] if self.stopped else []
        if saved:
            partial = any(entry.saved and entry.report.partial for entry in self.entries)
            said += [texts.SAVED_ONE_OF if len(saved) == 1 else texts.SAVED_MANY.format(count=len(saved)),
                     texts.PROVEN_PARTIAL if partial else texts.PROVEN]
        if missing:
            names = ', '.join(missing[:NAMED])
            more = len(missing) - NAMED
            said.append(texts.NOT_CLEANED.format(names=texts.AND_MORE.format(names=names, count=more) if more > 0 else names))
        if any(entry.report and not entry.tells() for entry in self.entries):
            said.append(texts.WITH_NOTHING)
        return ' '.join(said)

"""The "Remove private info" page: choose a file, see what it tells, save a copy that no longer does.

Reading and saving are jobs; the original is only read.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QStackedWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core import media, moves, safety, theme
from core.bus import busy_note
from core.emptypage import EmptyArea
from core.errors import Cancelled, MultitoolError
from core.jobs import FAILED
from core.result import ResultRow
from core.widgets import add_shortcut, button, label, page

from . import logic, texts

CELL = 32                   # px around the words in the first column
ROW_HIGH = 26


class PrivateInfoPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.path: Path | None = None
        self.report: logic.Report | None = None
        self.saved: Path | None = None
        self.problem = ''
        self.job = None
        self.reading: object | None = None      # the job that reads, while it is the newest
        self.unanswered = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        command = QHBoxLayout()
        command.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        self.choose = button(texts.CHOOSE, self.choose_file, 'line')
        self.main = button(texts.SAVE, self.save, 'main')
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
        tree.setHeaderLabels([texts.COLUMNS['what'], texts.COLUMNS['says']])
        tree.setRootIsDecorated(False)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        tree.setWordWrap(True)
        tree.setAccessibleName(texts.LIST_NAME)
        tree.header().setSectionsMovable(False)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        widest = max(tree.fontMetrics().horizontalAdvance(word) for word in texts.KINDS.values())
        tree.header().resizeSection(0, widest + CELL)
        self.note = label(texts.NAME_STAYS, 'dim', wrap=True)
        box.addWidget(self.headline)
        box.addWidget(self.file_name)
        box.addWidget(tree, 1)
        box.addWidget(self.note)
        box.addStretch(0)                       # without the list, the words stay together at the top
        return found

    # ----- reading -----
    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video', 'image', 'audio'))))
        where = str(self.path.parent) if self.path else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> str | None:
        """Read the first picture, video or sound file of these files and folders."""
        if self.saving():
            return busy_note(texts.TITLE)
        if self.reading is not None and self.reading.active:
            self.reading.cancel()
        paths = list(paths)
        self.path, self.report, self.saved, self.problem = None, None, None, ''

        def read(job):
            try:
                return logic.read(logic.choose(paths), cancel=job.token)
            except Cancelled:
                raise
            except MultitoolError as error:     # a file that cannot be read is said on the page, not as a failed job
                return str(error)
            except OSError:
                raise
            except Exception as error:          # its words could quote the file's details: only its kind is logged
                job.log(type(error).__name__)
                return texts.NOT_READABLE.format(name=Path(paths[0]).name)
        self.ctx.bus.status.emit('private_info', texts.STATUS_READING)
        job = self.ctx.jobs.submit(texts.JOB_READ, texts.TITLE, read, on_done=lambda report: self._read(job, report),
                                   ask_before_close=False)          # heard only after this returns: ``job`` is set
        self.reading = job
        self._refresh()
        return None

    @moves.gliding(lambda self: [self])
    def _read(self, job, report):
        if job is not self.reading:                 # another file was chosen meanwhile
            return
        self.reading = None
        self.ctx.bus.status.emit('private_info', '')
        if isinstance(report, str):
            self.problem = report
        elif report is not None:
            self.report, self.path = report, report.path
        elif job.state == FAILED:
            self.problem = job.error
        self._fill()
        self._refresh()

    def _fill(self):
        self.tree.clear()
        for finding in self.report.findings if self.report else ():
            item = QTreeWidgetItem([texts.KINDS[finding.kind], finding.says])
            item.setToolTip(1, finding.says)
            item.setSizeHint(0, QSize(0, ROW_HIGH))
            self.tree.addTopLevelItem(item)

    # ----- saving -----
    def saving(self) -> bool:
        return self.unanswered

    def can_save(self) -> bool:
        report = self.report
        return report is not None and (bool(report.findings) or report.partial) and not self.saving()

    def save(self):
        if not self.can_save():
            return
        path, root = self.report.path, safety.output_folder()
        self.saved, self.problem = None, ''

        def work(job):
            try:
                return logic.save(self.ctx.guard(root), path, job.token.check, cancel=job.token)
            except (MultitoolError, OSError):
                raise
            except Exception as error:          # an odd file: nothing is saved, and it is said
                job.log(type(error).__name__)
                raise logic.PrivateError(texts.NOT_WRITTEN.format(name=path.name)) from None
        self.unanswered = True
        self.job = self.ctx.jobs.submit(texts.JOB_SAVE, texts.TITLE, work, on_done=self._save_over)
        self.ctx.bus.status.emit('private_info', texts.STATUS_SAVING)
        self._refresh()

    def _save_over(self, path):
        self.unanswered = False
        self.ctx.bus.status.emit('private_info', '')
        if path is not None:
            self.saved = path
        elif self.job.state == FAILED:
            self.problem = self.job.error
        self._refresh()

    # ----- what is shown -----
    @moves.gliding(lambda self: [self])
    def _refresh(self):
        report = self.report
        self.stack.setCurrentIndex(1 if report else 0)
        self.empty.say(texts.READING if self.reading is not None else '')
        if report:
            count = len(report.findings)
            none = texts.FOUND_NONE_PARTIAL if report.partial else texts.FOUND_NONE
            self.headline.setText(none if not count else
                                  texts.FOUND_ONE if count == 1 else texts.FOUND_MANY.format(count=count))
            self.file_name.setText(report.path.name)
            self.tree.setVisible(bool(count))
            self.note.setText(f'{texts.PARTIAL_NOTE} {texts.NAME_STAYS}' if report.partial else texts.NAME_STAYS)
            self.note.setVisible(bool(count) or report.partial)
        saving = self.saving()
        self.main.setText(texts.SAVING if saving else texts.SAVE)
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(self.can_save())
        why = (texts.NOTHING_YET if report is None else
               texts.NOTHING_TO_REMOVE if not report.findings and not report.partial else self.save_tip)
        self.main.setToolTip(why)
        if self.problem:
            self.state.say(self.problem, sign='warning')
        elif self.saved is not None:
            same = texts.SAME_PICTURE if report.picture else texts.SAME_STREAMS
            saved = texts.SAVED_PARTIAL if report.partial else texts.SAVED
            self.state.say(saved.format(name=self.saved.name, same=same), [self.saved])
        else:
            self.state.say()

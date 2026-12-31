"""Settings, Files. Nothing here waits for a disk: folders are checked and lists read in the background."""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from core import safety
from core.settings import KEEP_DATE
from core.widgets import EmptyHint, SettingRow, button, file_manager_name, label, open_folder, set_role, show_file, style_table

from ...folds import Fold
from ...parts import StatusLabel
from .. import texts as shared
from ..section import Section, joined
from . import texts

TABLE_HEIGHT = 220         # px: the list of created files when folded out


class Files(Section):
    key, icon = 'files', 'folder'
    texts = (texts,)
    created_read = Signal(int, object, object)  # number of the reading, output folder, its entries
    output_checked = Signal(int, object, str)   # number of the check, the folder or None, why not

    def name(self) -> str:
        return shared.FILES

    def build(self):
        group = self.group()
        self.output = QLineEdit(self.settings.get('output_root'))
        self.output.setAccessibleName(texts.OUTPUT_FOLDER)
        self.output.editingFinished.connect(self.save_output)
        self.typed[self.output] = lambda: self.settings.get('output_root')
        self._output_number, self._output_asked = 0, None       # the newest check, and the text it is about while it runs
        self.output_checked.connect(self._use_output)
        open_button = button(texts.BUTTON_OPEN, lambda: open_folder(self.ctx.guard().folder(), self.page), 'outlined', icon='folder_open')
        open_button.setAccessibleName(texts.OPEN_NAME)
        choose = button(texts.BUTTON_CHOOSE, self.pick_output, 'outlined', icon='folder')
        choose.setAccessibleName(texts.CHOOSE_NAME)
        row = self.add(group, SettingRow(texts.OUTPUT_FOLDER, texts.OUTPUT_FOLDER_NOTE, open_button, choose, buddy=self.output),
                       texts.OUTPUT_FOLDER_WORDS)
        row.add_below(self.output)
        # What a change means, or why a typed folder cannot be used
        self.output_note = row.add_below(StatusLabel())
        self.output_note.setVisible(False)
        self.keep_date = self.saved_switch(group, texts.KEEP_DATE, KEEP_DATE, texts.KEEP_DATE_NOTE, texts.KEEP_DATE_WORDS, usual=False)
        self._build_created(group)

    def _build_created(self, group):
        """Files created by the app: folded; the list fills when it is opened, and again only when it changed."""
        self.created_count = label('', 'dim', True)
        self.created_row = self.add(group, Fold(texts.CREATED, self.created_count), texts.CREATED_WORDS)
        self.created_row.opening.connect(self._fill_created)
        self._entries = self._listed = None     # what is known, and what the table shows: (output folder, its entries)
        self._list_number = 0
        self.created_read.connect(self.show_created)
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName(texts.CREATED)
        self.table.setHorizontalHeaderLabels(list(texts.CREATED_COLUMNS))
        style_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setToolTip(texts.CREATED_TIP.format(manager=file_manager_name()))
        self.table.setMinimumHeight(TABLE_HEIGHT)
        EmptyHint(self.table, texts.CREATED_EMPTY)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(self.reveal)
        holder = QWidget()
        inner = QVBoxLayout(holder)
        inner.setContentsMargins(32, 10, 16, 10)
        inner.addWidget(self.table)
        bar = QHBoxLayout()
        bar.addStretch()
        refresh = button(texts.BUTTON_REFRESH, self.refresh, 'outlined', icon='refresh')
        refresh.setAccessibleName(texts.REFRESH_NAME)
        bar.addWidget(refresh)
        inner.addLayout(bar)
        self.created_row.body_layout.addWidget(holder)

    def now(self) -> tuple[str, str]:
        return joined((self.settings.get('output_root'), texts.NOW_KEEP_DATE if self.keep_date.isChecked() else '')), 'dim'

    def shown(self):
        self.page.when_come_in(self.refresh)

    # ----- output folder -----
    def pick_output(self):
        folder = QFileDialog.getExistingDirectory(self.page, texts.CHOOSE_NAME, self.output.text())
        if folder:
            self.output.setText(folder)
            self.save_output()

    def save_output(self):
        """Use a typed or chosen folder for new jobs, once it is checked (a whole path, not a file, writable). Jobs
        already running keep the folder they started with, and files already made are not moved: the note says so.
        The check is in the background: a network drive that is off takes about 20 s to answer."""
        text = self.output.text().strip()
        if text == self._output_asked:
            return
        self._output_number += 1                # an answer still on its way is about a text that is gone
        number = self._output_number
        if text == self.settings.get('output_root'):
            if self._output_asked is not None:
                self._output_asked = None
                self.output_note.setVisible(False)
            return
        self._output_asked = text
        self._say_output(texts.CHECKING, 'dim')

        def work():
            folder, problem = safety.check_output_folder(text)
            try:
                self.output_checked.emit(number, folder, problem)
            except RuntimeError:        # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='multitool-output-folder', daemon=True).start()

    def _say_output(self, words: str, role: str):
        self.output_note.setText(words)
        set_role(self.output_note, role)
        self.output_note.setVisible(True)

    def _use_output(self, number: int, folder, problem: str):
        if number != self._output_number:
            return
        self._output_asked = None
        if folder is None:
            self._say_output(texts.OUTPUT_PROBLEM.format(problem=problem, folder=self.settings.get('output_root')), 'error')
            return
        self.output.setText(str(folder))
        if str(folder) == self.settings.get('output_root'):
            self.output_note.setVisible(False)
            return
        self.settings.set('output_root', str(folder))
        self.ctx.log(texts.LOG_OUTPUT_SET)
        self._say_output(texts.OUTPUT_CHANGED, 'dim')
        self.refresh()

    # ----- files created -----
    def refresh(self):
        """Read the list in the background (a network drive that is off keeps one waiting); ``show_created`` shows it."""
        self._list_number += 1
        number, root = self._list_number, safety.output_folder()

        def work():
            try:
                guard = self.ctx.guard(root)
                self.created_read.emit(number, guard.root, guard.entries())
            except RuntimeError:        # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='multitool-created-files', daemon=True).start()

    def show_created(self, number: int, root, entries: list):
        if number != self._list_number:
            return
        self._entries = (root, entries)
        count = len(entries)
        self.created_count.setText(texts.CREATED_COUNT.format(count=count) if count else texts.CREATED_NONE)
        self._fill_created()

    def _fill_created(self):
        """The table, once the row is open: ~120 ms at 5,000 files, so only when something changed."""
        if not self.created_row.is_open() or self._entries is None or self._listed == self._entries:
            return
        root, entries = self._listed = self._entries
        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = [entry.get('time', '').replace('T', ' '), entry.get('kind', ''), entry.get('path', ''), entry.get('source') or '']
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if column == 2:
                    item.setData(Qt.ItemDataRole.UserRole, str(root / entry.get('path', '')))
                self.table.setItem(row, column, item)

    def reveal(self, index):
        item = self.table.item(index.row(), 2)
        if item:
            show_file(item.data(Qt.ItemDataRole.UserRole), self.page)

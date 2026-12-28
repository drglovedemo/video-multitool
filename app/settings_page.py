"""The Settings page: the output folder and the files made in it, the two programs, the app itself, and its tests."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit,
                               QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import language, looks, motion, parallel, proc, programs, safety, system, theme
from core.details import job_text, show_details
from core.errors import MultitoolError, ToolNotFound
from core.jobs import CANCELLED
from core.settings import KEEP_DATE, PLAY_OPENED, TELL_WHEN_DONE
from core.toolkit import Context
from core.stepper import Stepper
from core.widgets import (EmptyHint, SettingGroup, SettingRow, Switch, button, file_manager_name, label,
                          open_folder, page, set_icon, set_role, shortcut_text, show_file, style_table)

from . import autostart, checkup, fileassoc, focus, keys_window, launch, selftest, texts, tray, window_texts
from .folds import Fold
from .look_cards import LookRow
from .parts import StatusLabel, set_problem
from .setup import runner as setup_runner
from .setup import sources as setup_sources
from .setup import texts as setup_texts
from .update.panel import UpdatesBox
from .update.runner import Updates

COLUMN_WIDTH = 860         # px: the page's one column
PATH_WIDTH = 220           # px: a program's path box
TABLE_HEIGHT = 220         # px: the list of created files when folded out
# Every text of the page is in app/texts.py (English and Spanish).


def program_report() -> dict[str, tuple[bool, str]]:
    """Version (or error) of every external program. They are started at the same time, and never on the window's
    thread: a first start can take seconds while a virus scanner looks at the file."""
    def one(name):
        try:
            return name, (True, proc.version(name)[:70])
        except ToolNotFound:    # the row's own Install and Browse… buttons are right beside this text
            installable = setup_runner.can_install(setup_sources.unit_of(name))
            text = texts.NOT_FOUND_INSTALL if installable else texts.NOT_FOUND_BROWSE
            return name, (False, text.format(install=setup_texts.BUTTON_INSTALL, browse=texts.BUTTON_BROWSE))
        except MultitoolError as error:
            return name, (False, str(error))

    with ThreadPoolExecutor(max_workers=len(programs.NEEDED)) as pool:
        return dict(pool.map(one, programs.NEEDED))


class SettingsPage(QWidget):
    programs_checked = Signal(int, object)      # check number, program_report()
    created_read = Signal(int, object, object)  # number of the reading, output folder, its entries
    output_checked = Signal(int, object, str)   # number of the check, the folder or None, why not
    restart_wanted = Signal()                   # Restart now (a new language): the window restarts the app

    shortcuts_wanted = Signal()                 # the list of keyboard shortcuts: the window shows it

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack
        page(self)
        self.ctx = ctx
        self.built_language = language.current()    # the language this page (and the window) was built in
        self._check_number = 0
        self._checked_once = False
        self.programs_checked.connect(self.show_programs)
        # Install buttons and the setup window share one set of install jobs.
        self.installs = setup_runner.Installs(ctx, self)
        self.installs.changed.connect(self._installs_changed)
        self._installing: set[str] = set()
        self.setup_window = None
        # One column (at most COLUMN_WIDTH), groups with short headings, each setting a row with its
        # title, a short note and its control on the right; rarely needed parts fold out. The page is taller than a
        # small screen: it scrolls instead of squeezing the groups together.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        self.scroll = scroll
        across = QHBoxLayout(content)
        across.setContentsMargins(theme.SIDE, 20, theme.SIDE, theme.SIDE)
        column = QWidget()
        column.setMaximumWidth(COLUMN_WIDTH)
        across.addWidget(column, 1)
        across.addStretch(0)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(24)
        self.groups: dict[str, SettingGroup] = {}       # by an English key (the shown title follows the language)

        def group(key: str, title: str) -> SettingGroup:
            made = SettingGroup(title)
            self.groups[key] = made
            layout.addWidget(made)
            return made

        # ===== Files =====
        files = group('Files', texts.GROUP_FILES)
        self.output = QLineEdit(ctx.settings.get('output_root'))
        self.output.setAccessibleName(texts.OUTPUT_FOLDER)
        self.output.editingFinished.connect(self.save_output)
        self._output_number, self._output_asked = 0, None       # the newest check, and the text it is about while it runs
        self.output_checked.connect(self._use_output)
        open_button = button(texts.BUTTON_OPEN, lambda: open_folder(self.ctx.guard().folder(), self), 'outlined',
                             icon='folder_open')
        open_button.setAccessibleName(texts.OPEN_NAME)
        choose = button(texts.BUTTON_CHOOSE, self.pick_output, 'outlined', icon='folder')
        choose.setAccessibleName(texts.CHOOSE_NAME)
        row = files.add(SettingRow(texts.OUTPUT_FOLDER, texts.OUTPUT_FOLDER_NOTE, open_button, choose,
                                   buddy=self.output))
        row.add_below(self.output)
        # What a change means, or why a typed folder cannot be used
        self.output_note = row.add_below(StatusLabel())
        self.output_note.setVisible(False)
        # New files get the date of the video they were made from (off unless switched on)
        self.keep_date = Switch(checked=ctx.settings.get(KEEP_DATE) is True)
        self.keep_date.setAccessibleName(texts.KEEP_DATE)
        self.keep_date.toggled.connect(lambda on: self.ctx.settings.set(KEEP_DATE, on))
        files.add(SettingRow(texts.KEEP_DATE, texts.KEEP_DATE_NOTE, self.keep_date))
        # Files created by the app (folded: the list fills when it is opened, and again only when it changed)
        self.created_count = label('', 'dim', True)
        self.created_row = files.add(Fold(texts.CREATED, self.created_count))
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

        # ===== Programs: one summary row folding out to each program =====
        programs_group = group('Programs', texts.GROUP_PROGRAMS)
        self.programs_summary = StatusLabel(idle=('dim', 'refresh'))
        check = button(texts.BUTTON_CHECK_AGAIN, self.check_programs, 'outlined', icon='refresh')
        check.setAccessibleName(texts.CHECK_AGAIN_NAME)
        self.programs_row = programs_group.add(Fold(texts.PROGRAMS, self.programs_summary, check))
        self.paths: dict[str, QLineEdit] = {}
        self.status: dict[str, object] = {}
        self.program_rows: dict[str, SettingRow] = {}
        configured = ctx.settings.get('tool_paths') or {}
        # Install: shown for a program that is missing and that this computer can download.
        self.install_buttons = {}
        for name in programs.NEEDED:
            install = button(setup_texts.BUTTON_INSTALL, lambda _=False, n=name: self.press_install(n), 'outlined',
                             icon='install')
            self.install_buttons[name] = install
            edit = QLineEdit(configured.get(name, ''))
            edit.setAccessibleName(texts.PATH_NAME.format(name=name))
            edit.setPlaceholderText(texts.PATH_PLACEHOLDER)
            edit.setToolTip(texts.PATH_TIP)
            edit.setFixedWidth(PATH_WIDTH)
            edit.editingFinished.connect(self.save_paths)
            self.paths[name] = edit
            browse = button(texts.BUTTON_BROWSE, lambda _=False, n=name: self.pick_exe(n), 'outlined', icon='folder')
            browse.setAccessibleName(texts.BROWSE_NAME.format(name=name))
            status = StatusLabel(idle=('dim', 'refresh'))
            self.status[name] = status
            self.program_rows[name] = SettingRow(name, status, edit, browse, self.install_buttons[name], buddy=edit,
                                                 sub=True)
            self.programs_row.body_layout.addWidget(self.program_rows[name])
        setup = button(setup_texts.RUN_SETUP_AGAIN, lambda: self.open_setup(), 'outlined', setup_texts.RUN_SETUP_AGAIN_TIP)
        self.programs_row.body_layout.addWidget(SettingRow(texts.SETUP, setup_texts.RUN_SETUP_AGAIN_TIP, setup,
                                                           sub=True))
        for install in self.install_buttons.values():
            install.setVisible(False)                     # only once they are in the page

        # ===== App =====
        app_group = group('App', texts.GROUP_APP)
        # Language: the choice is saved at once and used from the next start; Restart now offers that
        self.language = QComboBox()
        for code, name in language.LANGUAGES.items():       # each name in its own language
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language.current())))
        self.language.setAccessibleName(texts.LANGUAGE)
        self.language.currentIndexChanged.connect(lambda: self.set_language(self.language.currentData()))
        self.language_row = app_group.add(SettingRow(texts.LANGUAGE, StatusLabel(texts.LANGUAGE_NOTE), self.language,
                                                     buddy=self.language))
        self.language_restart = button(texts.BUTTON_RESTART, self.restart_wanted.emit, 'primary', texts.RESTART_TIP)
        self.language_restart_line = QWidget()
        restart_line = QHBoxLayout(self.language_restart_line)
        restart_line.setContentsMargins(0, 0, 0, 0)
        restart_line.addWidget(self.language_restart)
        restart_line.addStretch()
        self.language_row.add_below(self.language_restart_line)
        for widget in (self.language_restart, self.language_restart_line):
            widget.setVisible(False)                         # only once they are in the page
        self.parallel_files = Stepper()
        self.parallel_files.setRange(0, parallel.MOST_FILES)
        self.parallel_files.setSpecialValueText(texts.AUTOMATIC.format(count=parallel.auto_files()))
        self.parallel_files.setAccessibleName(texts.VIDEOS_AT_ONCE)
        self.parallel_files.setValue(min(parallel.MOST_FILES, int(ctx.settings.get('parallel_files') or 0)))
        self.parallel_files.setToolTip(texts.VIDEOS_AT_ONCE_TIP)
        self.parallel_files.valueChanged.connect(lambda value: self.ctx.settings.set('parallel_files', value))
        app_group.add(SettingRow(texts.VIDEOS_AT_ONCE, texts.VIDEOS_AT_ONCE_NOTE, self.parallel_files,
                                 buddy=self.parallel_files))
        # Appearance: System / Light / Dark, applied at once (core.theme)
        self.appearance = QComboBox()
        for key, name in texts.APPEARANCE_CHOICES.items():
            self.appearance.addItem(name, key)
        saved_mode = ctx.settings.get('appearance')
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(saved_mode)))
        self.appearance.setAccessibleName(texts.APPEARANCE)
        self.appearance.currentIndexChanged.connect(lambda: self.set_appearance(self.appearance.currentData()))
        app_group.add(SettingRow(texts.APPEARANCE, texts.APPEARANCE_NOTE, self.appearance, buddy=self.appearance))
        # The look: applied at once too (core.looks)
        look_row = app_group.add(LookRow(looks.usable(ctx.settings.get(looks.SETTING))))
        self.look = look_row.cards
        self.look.picked.connect(self.set_look)
        # Animations
        self.animations = Switch(checked=ctx.settings.get(motion.SETTING) is not False)
        self.animations.setAccessibleName(texts.ANIMATIONS_NAME)
        self.animations.toggled.connect(lambda on: self.ctx.settings.set(motion.SETTING, on))
        row = app_group.add(SettingRow(texts.ANIMATIONS, texts.ANIMATIONS_NOTE, self.animations))
        self.reduced_motion = row.add_note(label(texts.REDUCED_MOTION, 'dim', True))
        self.reduced_motion.setVisible(motion.system_reduces_motion())
        # Start and close
        self.close_to_tray = Switch(checked=bool(ctx.settings.get(tray.SETTING)))
        self.close_to_tray.setAccessibleName(texts.TRAY)
        self.close_to_tray.toggled.connect(lambda on: self.ctx.settings.set(tray.SETTING, on))
        self.close_to_tray.setEnabled(tray.available())
        tray_row = app_group.add(SettingRow(texts.TRAY, texts.TRAY_NOTE, self.close_to_tray))
        self.start_with_windows = Switch()
        self.start_with_windows.setAccessibleName(texts.START_WITH_WINDOWS)
        start_row = app_group.add(SettingRow(texts.START_WITH_WINDOWS, texts.START_WITH_WINDOWS_NOTE,
                                             self.start_with_windows))
        self.start_note = (start_row if system.IS_WINDOWS else tray_row).add_note(StatusLabel())
        self._show_start_state()
        self.start_with_windows.toggled.connect(self.set_start_with_windows)
        # Only once they are in the page: showing a widget that has no parent yet makes it a window of its own for a
        # moment, which cost ~30 ms of every start on a Mac.
        start_row.setVisible(system.IS_WINDOWS)
        self.start_note.setVisible(bool(self.start_note.text()))
        # Bring the window forward when files are opened from Explorer / Finder (on unless switched off)
        self.bring_forward = Switch(checked=focus.enabled(ctx.settings))
        self.bring_forward.setAccessibleName(texts.BRING_FORWARD)
        self.bring_forward.toggled.connect(lambda on: self.ctx.settings.set(focus.SETTING, on))
        app_group.add(SettingRow(texts.BRING_FORWARD, texts.BRING_FORWARD_NOTE, self.bring_forward))
        # A silent sign in the taskbar when long work is done (on unless switched off)
        self.tell_when_done = Switch(checked=ctx.settings.get(TELL_WHEN_DONE) is not False)
        self.tell_when_done.setAccessibleName(texts.TELL_WHEN_DONE)
        self.tell_when_done.toggled.connect(lambda on: self.ctx.settings.set(TELL_WHEN_DONE, on))
        app_group.add(SettingRow(texts.TELL_WHEN_DONE, texts.TELL_WHEN_DONE_NOTE, self.tell_when_done))
        # Files opened from there play at once in Player (on unless switched off)
        self.play_opened = Switch(checked=ctx.settings.get(PLAY_OPENED) is not False)
        self.play_opened.setAccessibleName(texts.PLAY_OPENED)
        self.play_opened.toggled.connect(lambda on: self.ctx.settings.set(PLAY_OPENED, on))
        app_group.add(SettingRow(texts.PLAY_OPENED, texts.PLAY_OPENED_NOTE, self.play_opened))
        # Opening video files from Explorer / Finder
        self.open_with_note = StatusLabel()
        self.open_with_remove = button(texts.BUTTON_REMOVE, self.remove_open_with, 'outlined', texts.REMOVE_TIP)
        self.open_with_remove.setAccessibleName(texts.REMOVE_NAME)
        self.open_with_setup = button(texts.BUTTON_SET_UP, self.set_up_open_with, 'outlined', texts.SET_UP_TIP)
        self.open_with_setup.setAccessibleName(texts.SET_UP_NAME)
        self.open_with_box = app_group.add(SettingRow(texts.OPEN_WITH, self.open_with_note, self.open_with_remove,
                                                      self.open_with_setup))
        self.open_with_remove.setVisible(system.IS_WINDOWS)
        self._show_open_with_state()
        self.open_with_box.setVisible(system.IS_WINDOWS or system.IS_MAC)

        # ===== Advanced: the list of keys, and the app's own tests (folded) =====
        advanced = group('Advanced', texts.GROUP_ADVANCED)
        self.shortcuts_button = button(texts.SHORTCUTS_SHOW, self.shortcuts_wanted.emit, 'outlined')
        note = texts.SHORTCUTS_SETTING_NOTE.format(key=shortcut_text(keys_window.KEY))
        advanced.add(SettingRow(window_texts.SHORTCUTS, note, self.shortcuts_button))
        checks = launch.packaged()              # there are no test files in the downloaded app: app.checkup instead
        self.tests_row = advanced.add(Fold(texts.CHECK_APP, texts.CHECK_APP_NOTE) if checks else Fold(texts.RUN_TESTS, texts.RUN_TESTS_NOTE))
        self.test_suite = QComboBox()
        self.test_suite.setAccessibleName(texts.TEST_NAME)
        for suite in selftest.suites():
            self.test_suite.addItem(suite.title, suite.key)
        choose_row = SettingRow(texts.TEST, texts.TEST_NOTE, self.test_suite, buddy=self.test_suite, sub=True)
        self.tests_row.body_layout.addWidget(choose_row)
        self.test_result = StatusLabel()
        self.test_details = button(texts.BUTTON_DETAILS, self.show_test_details, 'outlined',
                                   texts.CHECK_DETAILS_TIP if checks else texts.DETAILS_TIP, icon='info')
        self.test_details.setAccessibleName(texts.DETAILS_NAME)
        self.test_button = button(texts.CHECK_APP, self.check_app, 'outlined') if checks \
            else button(texts.RUN_TESTS, self.run_tests, 'outlined')
        self.tests_row.body_layout.addWidget(SettingRow('', self.test_result, self.test_details, self.test_button,
                                                        sub=True))
        self.test_details.setVisible(False)
        self.test_job = None
        self.checked = None                     # what "Check the app" found
        choose_row.setVisible(not checks)

        # ===== Version and updates, last: whoever is asked for the version finds it at the end =====
        # The packaged app updates itself; the source version is updated with git
        self.updates = Updates(ctx, self)
        self.updates_box = group('Version and updates', texts.GROUP_UPDATES).add(UpdatesBox(self.updates))
        layout.addStretch(1)
        # Programs are checked and the file list is filled the first time the page is shown
        # (showEvent), so neither slows down starting the app.

    # ----- output folder -----
    def pick_output(self):
        folder = QFileDialog.getExistingDirectory(self, texts.CHOOSE_NAME, self.output.text())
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
        if text == self.ctx.settings.get('output_root'):
            if self._output_asked is not None:
                self._output_asked = None
                self.output_note.setVisible(False)
            return
        self._output_asked = text
        self.output_note.setText(texts.CHECKING)
        set_role(self.output_note, 'dim')
        self.output_note.setVisible(True)

        def work():
            folder, problem = safety.check_output_folder(text)
            try:
                self.output_checked.emit(number, folder, problem)
            except RuntimeError:        # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='multitool-output-folder', daemon=True).start()

    def _use_output(self, number: int, folder, problem: str):
        if number != self._output_number:
            return
        self._output_asked = None
        if folder is None:
            self.output_note.setText(texts.OUTPUT_PROBLEM.format(problem=problem,
                                                                 folder=self.ctx.settings.get('output_root')))
            set_role(self.output_note, 'error')
            self.output_note.setVisible(True)
            return
        self.output.setText(str(folder))
        if str(folder) == self.ctx.settings.get('output_root'):
            self.output_note.setVisible(False)
            return
        self.ctx.settings.set('output_root', str(folder))
        self.ctx.log(texts.LOG_OUTPUT_SET)
        self.output_note.setText(texts.OUTPUT_CHANGED)
        set_role(self.output_note, 'dim')
        self.output_note.setVisible(True)
        self.refresh()

    # ----- programs -----
    def pick_exe(self, name):
        kinds = f'{texts.FILTER_PROGRAMS};;{texts.FILTER_ALL}' if system.IS_WINDOWS else texts.FILTER_ALL
        path, _ = QFileDialog.getOpenFileName(self, texts.LOCATE.format(name=name), '', kinds)
        if path:
            self.paths[name].setText(path)
            self.save_paths()

    def save_paths(self):
        values = {name: edit.text().strip() for name, edit in self.paths.items()}
        if values != (self.ctx.settings.get('tool_paths') or {}):
            self.ctx.settings.set('tool_paths', values)
            self.check_programs()

    def check_programs(self, *, after: float = 0):
        """Ask every program for its version in the background, ``after`` ms from now; show_programs() fills in the answers."""
        self._checked_once = True
        self._check_number += 1
        number = self._check_number
        for name, widget in self.status.items():
            widget.setText(texts.CHECKING)
            set_role(widget, 'dim')
            widget.setAccessibleName(texts.CHECKING_NAME.format(name=name))
        self.programs_summary.setText(texts.CHECKING)
        set_role(self.programs_summary, 'dim')

        def work():
            report = program_report()
            try:
                self.programs_checked.emit(number, report)
            except RuntimeError:        # the window was closed while the programs were answering
                pass

        def begin():
            if number == self._check_number:        # else a newer check began meanwhile
                threading.Thread(target=work, name='multitool-program-check', daemon=True).start()

        if after:
            QTimer.singleShot(round(after), self, begin)
        else:
            begin()

    def show_programs(self, number: int, report: dict):
        if number != self._check_number:        # an older check finished after a newer one started
            return
        self.installs.set_broken(name for name in programs.NEEDED
                                 if not report[name][0] and programs.find(name) is not None)
        for name in programs.NEEDED:
            ok, text = report[name]
            if ok:
                programs.note_version(name, text)
            self.status[name].setText(text)
            self.status[name].setAccessibleName((texts.FOUND_NAME if ok else texts.PROBLEM_NAME).format(name=name,
                                                                                                         text=text))
            set_role(self.status[name], 'ok' if ok else 'error')
            set_problem(self.program_rows[name], not ok)
        self.show_install_buttons()
        # The summary row: both found, or what's missing; then it folds out by itself.
        missing = [name for name in programs.NEEDED if not report[name][0]]
        self.programs_summary.setText(texts.PROGRAMS_MISSING if missing else
                                      texts.PROGRAMS_ALL_FOUND)
        set_role(self.programs_summary, 'error' if missing else 'ok')
        if missing:
            self.programs_row.set_open(True)

    # ----- installing programs -----
    def show_install_buttons(self):
        """Install next to each missing program this computer can download, Reinstall next to a copy of the app's own
        that does not start, Update next to one that works (ffmpeg and ffprobe come together, so one Update
        for both); Cancel while its group installs."""
        with language.speaking(self.built_language, setup_texts.__name__):     # setup may speak another one just now
            self._show_install_buttons()

    def _show_install_buttons(self):
        updating = set()
        for name, install in self.install_buttons.items():
            unit = setup_sources.unit_of(name)
            offer = 'cancel' if self.installs.running(unit) else self.installs.offer(name)
            if offer == setup_runner.UPDATE and (unit in updating or self.installs.needed(unit)):
                offer = ''
            install.setVisible(bool(offer))
            if not offer:
                continue
            text, icon, name_text, tip = {
                'cancel': (setup_texts.BUTTON_CANCEL, 'close', setup_texts.CANCEL_NAME, ''),
                setup_runner.INSTALL: (setup_texts.BUTTON_INSTALL, 'install', setup_texts.INSTALL_NAME,
                                       setup_texts.INSTALL_TIP),
                setup_runner.REINSTALL: (setup_texts.BUTTON_REINSTALL, 'refresh', setup_texts.REINSTALL_NAME,
                                         setup_texts.REINSTALL_TIP),
                setup_runner.UPDATE: (setup_texts.BUTTON_UPDATE, 'install', setup_texts.UPDATE_NAME,
                                      setup_texts.UPDATE_TIP)}[offer]
            shown = setup_texts.UNIT_NAMES[unit]
            if offer == setup_runner.UPDATE:
                updating.add(unit)
            recipe = setup_sources.recipe(unit)
            install.setText(text)
            set_icon(install, icon)
            install.setAccessibleName(name_text.format(unit=shown if offer == setup_runner.UPDATE else name))
            install.setToolTip(tip.format(unit=shown, publisher=setup_sources.shown(recipe.publisher))
                               if tip and recipe else '')

    def press_install(self, name: str):
        unit = setup_sources.unit_of(name)
        if self.installs.running(unit):
            self.installs.cancel(unit)
        else:
            self.installs.start(unit, update=self.installs.offer(name) == setup_runner.UPDATE)

    def _installs_changed(self):
        """An install started or ended: update the buttons; after an end, check the programs again (a path that no
        longer existed may have been cleared, so the boxes are read from the settings again)."""
        running = {unit for unit in setup_sources.UNITS if self.installs.running(unit)}
        ended = self._installing - running
        self._installing = running
        self.show_install_buttons()
        if ended:
            configured = self.ctx.settings.get('tool_paths') or {}
            for name, edit in self.paths.items():
                edit.setText(configured.get(name, ''))
            self.check_programs()

    def open_setup(self, language_step: bool = True):
        """The setup window (Run setup again; at start-up when a program is missing or no language was chosen yet):
        made once, then shown again. ``language_step``: start with the language, else with the programs."""
        if self.setup_window is None:
            from .setup.window import SetupWindow
            self.setup_window = SetupWindow(self.installs, self.window(), self.built_language)
            self.setup_window.language_chosen.connect(self.language_chosen)
            self.setup_window.look_chosen.connect(self.set_look)
            self.setup_window.appearance_chosen.connect(lambda mode: self.appearance.setCurrentIndex(self.appearance.findData(mode)))
            self.setup_window.restart_wanted.connect(self.restart_wanted)
            self.setup_window.finished.connect(self._setup_closed)
        self.setup_window.begin(language_step)
        self.setup_window.show()
        self.setup_window.raise_()
        self.setup_window.activateWindow()
        return self.setup_window

    def _setup_closed(self):
        """Setup spoke the language chosen there. The window keeps to its own until the restart, or half of it would change; what an
        install said in the meantime is said again."""
        if self.setup_window.language == self.built_language:
            return
        self.setup_window.speak(self.built_language)
        self.show_language_state(self.language.currentData())
        self.ctx.bus.message.emit(window_texts.READY)     # (a missing program comes after it, with ``changed``)
        self.installs.changed.emit()
        if self._checked_once:
            self.check_programs()

    def set_appearance(self, mode: str):
        """Save light, dark or the computer's own and switch the whole app to it now (no restart)."""
        self.ctx.settings.set('appearance', mode)
        theme.apply(mode)

    def set_look(self, key: str):
        """Save the look chosen here and switch the whole app to it now (no restart); light or dark stays as it is."""
        self.ctx.settings.set(looks.SETTING, key)
        theme.apply(self.ctx.settings.get('appearance') or 'system', look=key)

    # ----- language -----
    def set_language(self, code: str):
        """Save the language chosen here; it is used from the next start. Restart now shows while it differs from the
        language the window was built in."""
        self.ctx.settings.set(language.SETTING, code)
        self.show_language_state(code)

    def language_chosen(self, code: str):
        """The setup window's language step saved a language: show it here too (without saving it again)."""
        self.language.blockSignals(True)
        self.language.setCurrentIndex(max(0, self.language.findData(code)))
        self.language.blockSignals(False)
        self.show_language_state(code)

    def show_language_state(self, code: str):
        changed = code != self.built_language
        note = self.language_row.note_labels[0]
        note.setText(texts.LANGUAGE_RESTART.format(language=language.LANGUAGES[code]) if changed
                     else texts.LANGUAGE_NOTE)
        set_role(note, 'warning' if changed else 'dim')
        for widget in (self.language_restart, self.language_restart_line):
            widget.setVisible(changed)

    def show_updates(self):
        """Scroll to Settings → Updates (the bottom bar's update note)."""
        self.scroll.ensureWidgetVisible(self.updates_box)

    # ----- opening video files -----
    def _say_open_with(self, text: str, role: str = 'dim'):
        self.open_with_note.setText(text)
        set_role(self.open_with_note, role)

    def _show_open_with_state(self):
        """Windows: say whether it is set up for this folder. (A Mac has nothing to read back.)"""
        if system.IS_MAC:
            self._say_open_with(texts.OPEN_WITH_MAC_ABOUT)
        elif system.IS_WINDOWS:
            try:
                state = fileassoc.windows_state()
            except OSError:
                state = 'off'
            self._say_open_with({'off': texts.OPEN_WITH_WINDOWS_ABOUT, 'on': texts.OPEN_WITH_WINDOWS_DONE,
                                 'moved': texts.OPEN_WITH_MOVED}[state], 'warning' if state == 'moved' else 'dim')

    # ----- start and close -----
    def _show_start_state(self):
        if not tray.available():
            self.start_note.setText(texts.NO_TRAY)
        if not system.IS_WINDOWS:
            return
        try:
            state = autostart.state()
        except OSError as error:
            state = 'off'
            self.start_note.setText(texts.START_READ_FAILED.format(error=error))
        self.start_with_windows.setChecked(state != 'off')
        if state == 'moved':
            self.start_note.setText(texts.START_MOVED)
        self._show_switched_off()

    def _show_switched_off(self):
        """Says so when Windows itself has the start switched off (Task Manager). Never changes that."""
        try:
            off = self.start_with_windows.isChecked() and autostart.switched_off_in_windows()
        except OSError:
            return                              # nothing to say: the list itself is read, and reported, separately
        set_role(self.start_note, 'warning' if off or self.start_note.text() == texts.START_MOVED else 'dim')
        if off:
            self.start_note.setText(texts.START_SWITCHED_OFF)
        elif self.start_note.text() == texts.START_SWITCHED_OFF:
            self.start_note.setText('')

    def set_start_with_windows(self, on: bool):
        try:
            autostart.turn_on() if on else autostart.turn_off()
        except OSError as error:
            self.start_note.setText(texts.START_CHANGE_FAILED.format(error=error))
            self.start_note.setVisible(True)
            return
        self.start_note.setText('')
        self._show_switched_off()
        self.start_note.setVisible(bool(self.start_note.text()))

    def set_up_open_with(self):
        self.open_with_setup.setEnabled(False)
        self._say_open_with(texts.OPEN_WITH_SETTING_UP)
        work = fileassoc.set_up_mac if system.IS_MAC else fileassoc.set_up_windows
        self.ctx.jobs.submit(texts.OPEN_WITH_JOB, 'settings', lambda job: work() or True,
                             on_done=self._open_with_set_up, on_failed=self._open_with_failed,
                             ask_before_close=False)

    def _open_with_set_up(self, result):
        self.open_with_setup.setEnabled(True)
        if result is None:                       # it failed (``_open_with_failed`` says why) or was cancelled
            return
        if system.IS_MAC:
            self._say_open_with(texts.OPEN_WITH_MAC_DONE, 'ok')
            return
        self._say_open_with(texts.OPEN_WITH_WINDOWS_DONE, 'ok')
        QDesktopServices.openUrl(QUrl(fileassoc.default_apps_link()))

    def _open_with_failed(self, error):
        self.open_with_setup.setEnabled(True)
        self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')

    def remove_open_with(self):
        try:
            fileassoc.remove_windows()
        except OSError as error:
            self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')
            return
        self._say_open_with(texts.OPEN_WITH_REMOVED)

    # ----- advanced: tests -----
    def run_tests(self):
        suite, shown = self.test_suite.currentData(), self.test_suite.currentText()
        self.test_button.setEnabled(False)
        self.test_details.setVisible(False)
        self.test_result.setText(texts.TESTING.format(suite=shown))
        set_role(self.test_result, 'dim')
        job = self.ctx.jobs.submit(texts.TEST_JOB.format(suite=shown), 'settings',
                                   lambda job: selftest.run(job, suite), start=False)
        job.finished.connect(lambda result, job=job: self.tests_finished(job, result))
        job.start()

    def tests_finished(self, job, result):
        self.test_button.setEnabled(True)
        self.test_job = job
        self.test_details.setVisible(result is None and job.state != CANCELLED)
        if result is not None:
            self.test_result.setText(texts.TESTS_PASSED.format(summary=result.summary))
            set_role(self.test_result, 'ok')
        elif job.state == CANCELLED:
            self.test_result.setText(texts.TESTS_CANCELLED)
            set_role(self.test_result, 'dim')
        else:
            self.test_result.setText(job.error)
            set_role(self.test_result, 'error')

    def check_app(self):
        self.test_button.setEnabled(False)
        self.test_details.setVisible(False)
        self.test_result.setText(texts.CHECKING)
        set_role(self.test_result, 'dim')
        job = self.ctx.jobs.submit(texts.CHECK_RESULTS, 'settings', checkup.run, start=False, ask_before_close=False)
        job.finished.connect(lambda result, job=job: self.app_checked(job, result))
        job.start()

    def app_checked(self, job, result):
        self.test_button.setEnabled(True)
        self.checked, self.test_job = result, job
        self.test_details.setVisible(result is not None or job.state != CANCELLED)
        if result is not None:
            self.test_result.setText(result.summary())
            set_role(self.test_result, 'error' if result.problems else 'ok')
        else:
            self.test_result.setText(texts.CHECK_CANCELLED if job.state == CANCELLED else job.error)
            set_role(self.test_result, 'dim' if job.state == CANCELLED else 'error')

    def show_test_details(self):
        """The failed tests and pytest's short explanation of each, in a window (not only in Activity → Log)."""
        if self.checked is not None:
            return show_details(self, texts.CHECK_RESULTS, self.checked.summary(), self.checked.text())
        if self.test_job is not None:
            summary, details = job_text(self.test_job)
            return show_details(self, texts.TEST_RESULTS, summary, details)
        return None

    # ----- manifest -----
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
            values = [entry.get('time', '').replace('T', ' '), entry.get('kind', ''), entry.get('path', ''),
                      entry.get('source') or '']
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if column == 2:
                    item.setData(Qt.ItemDataRole.UserRole, str(root / entry.get('path', '')))
                self.table.setItem(row, column, item)

    def reveal(self, index):
        item = self.table.item(index.row(), 2)
        if item:
            show_file(item.data(Qt.ItemDataRole.UserRole), self)

    def showEvent(self, event):
        super().showEvent(event)
        wait = 0
        if not self._checked_once:
            # The first time the page is still coming in: programs that start now, and new words in it, would hold it up.
            wait = 2 * motion.NORMAL if motion.enabled() else 0
            self.check_programs(after=wait)
        self._show_switched_off()                  # it may have been changed in Task Manager meanwhile
        self.start_note.setVisible(bool(self.start_note.text()))
        if wait:
            QTimer.singleShot(wait, self, self.refresh)
        else:
            self.refresh()

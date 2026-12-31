"""Settings, Advanced. The programs are asked for their versions in the background."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QComboBox, QFileDialog, QLineEdit

from core import language, parallel, proc, programs, system
from core.details import job_text, show_details
from core.errors import MultitoolError, ToolNotFound
from core.jobs import CANCELLED
from core.stepper import Stepper
from core.widgets import SettingRow, button, set_icon, set_role

from ... import checkup, launch, selftest
from ...folds import Fold
from ...parts import StatusLabel, set_problem
from ...setup import runner as setup_runner
from ...setup import sources as setup_sources
from ...setup import texts as setup_texts
from .. import texts as shared
from ..section import Section, joined
from . import texts

PATH_WIDTH = 220           # px: a program's path box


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


class Advanced(Section):
    key, icon = 'advanced', 'terminal'
    texts = (texts,)
    programs_checked = Signal(int, object)      # check number, program_report()
    programs_looked = Signal(list)              # the programs that are not there, from a quick look (on any thread)

    def name(self) -> str:
        return shared.ADVANCED

    def build(self):
        group = self.group()
        self._check_number = 0
        self.checked_once = False
        self.missing: list[str] | None = None       # the programs that are missing or do not start; None: not known yet
        self.programs_checked.connect(self.show_programs)
        self.programs_looked.connect(self._looked)
        self.installs = self.page.installs
        self.installs.changed.connect(self._installs_changed)
        self._installing: set[str] = set()
        self._build_programs(group)
        self.parallel_files = Stepper()
        self.parallel_files.setRange(0, parallel.MOST_FILES)
        self.parallel_files.setSpecialValueText(texts.AUTOMATIC.format(count=parallel.auto_files()))
        self.parallel_files.setAccessibleName(texts.VIDEOS_AT_ONCE)
        self.parallel_files.setValue(min(parallel.MOST_FILES, int(self.settings.get('parallel_files') or 0)))
        self.parallel_files.valueChanged.connect(lambda value: self.settings.set('parallel_files', value))
        self.add(group, SettingRow(texts.VIDEOS_AT_ONCE, texts.VIDEOS_AT_ONCE_NOTE, self.parallel_files, buddy=self.parallel_files),
                 texts.VIDEOS_AT_ONCE_WORDS)
        self._build_tests(group)

    def now(self) -> tuple[str, str]:
        if self.missing:
            return texts.NOW_MISSING.format(count=len(self.missing), names=', '.join(self.missing)), 'error'
        return joined((texts.CHECKING if self.missing is None else texts.NOW_FOUND, texts.NOW_AT_ONCE.format(count=parallel.file_workers()))), 'dim'

    def shown(self):
        if not self.checked_once:
            self.check_programs(after=self.page.coming_in())        # programs that start now would hold the page up
        else:
            threading.Thread(target=self._look, name='check-programs', daemon=True).start()

    def _look(self):
        """Are they still where they were, or there again? Nothing is started for that."""
        gone = programs.missing()
        try:
            self.programs_looked.emit(gone)
        except RuntimeError:            # the window was closed meanwhile
            pass

    def _looked(self, gone: list):
        """Asked again in full only if that is not what the page says."""
        if self.missing is not None and set(gone) != set(self.missing) - self.installs.broken:
            self.check_programs()

    # ----- programs -----
    def _build_programs(self, group):
        """One summary row folding out to each program."""
        self.programs_summary = StatusLabel(idle=('dim', 'refresh'))
        check = button(texts.BUTTON_CHECK_AGAIN, self.check_programs, 'outlined', icon='refresh')
        check.setAccessibleName(texts.CHECK_AGAIN_NAME)
        self.programs_row = self.add(group, Fold(texts.PROGRAMS, self.programs_summary, check), texts.PROGRAMS_WORDS)
        self.paths: dict[str, QLineEdit] = {}
        self.status: dict[str, StatusLabel] = {}
        self.program_rows: dict[str, SettingRow] = {}
        configured = self.settings.get('tool_paths') or {}
        self.install_buttons = {}               # shown for a program that is missing and that this computer can download
        for name in programs.NEEDED:
            install = button(setup_texts.BUTTON_INSTALL, lambda _=False, n=name: self.press_install(n), 'outlined', icon='install')
            self.install_buttons[name] = install
            edit = QLineEdit(configured.get(name, ''))
            edit.setAccessibleName(texts.PATH_NAME.format(name=name))
            edit.setPlaceholderText(texts.PATH_PLACEHOLDER)
            edit.setToolTip(texts.PATH_TIP)
            edit.setFixedWidth(PATH_WIDTH)
            edit.editingFinished.connect(self.save_paths)
            self.typed[edit] = lambda n=name: (self.settings.get('tool_paths') or {}).get(n, '')
            self.paths[name] = edit
            browse = button(texts.BUTTON_BROWSE, lambda _=False, n=name: self.pick_exe(n), 'outlined', icon='folder')
            browse.setAccessibleName(texts.BROWSE_NAME.format(name=name))
            status = StatusLabel(idle=('dim', 'refresh'))
            self.status[name] = status
            self.program_rows[name] = SettingRow(name, status, edit, browse, install, buddy=edit, sub=True)
            self.programs_row.body_layout.addWidget(self.program_rows[name])
            install.setVisible(False)                     # only once it is in the page

    def pick_exe(self, name):
        kinds = f'{texts.FILTER_PROGRAMS};;{texts.FILTER_ALL}' if system.IS_WINDOWS else texts.FILTER_ALL
        path, _ = QFileDialog.getOpenFileName(self.page, texts.LOCATE.format(name=name), '', kinds)
        if path:
            self.paths[name].setText(path)
            self.save_paths()

    def save_paths(self):
        values = {name: edit.text().strip() for name, edit in self.paths.items()}
        if values != (self.settings.get('tool_paths') or {}):
            self.settings.set('tool_paths', values)
            self.check_programs()

    def check_programs(self, *, after: float = 0):
        """Ask every program for its version in the background, ``after`` ms from now; show_programs() fills in the answers."""
        self.checked_once = True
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
        self.missing = [name for name in programs.NEEDED if not report[name][0]]
        self.installs.set_broken(name for name in self.missing if programs.find(name) is not None)
        for name in programs.NEEDED:
            ok, text = report[name]
            if ok:
                programs.note_version(name, text)
            self.status[name].setText(text)
            self.status[name].setAccessibleName((texts.FOUND_NAME if ok else texts.PROBLEM_NAME).format(name=name, text=text))
            set_role(self.status[name], 'ok' if ok else 'error')
            set_problem(self.program_rows[name], not ok)
        self.show_install_buttons()
        # The summary row: both found, or what's missing; then it folds out by itself.
        self.programs_summary.setText(texts.PROGRAMS_MISSING if self.missing else texts.PROGRAMS_ALL_FOUND)
        set_role(self.programs_summary, 'error' if self.missing else 'ok')
        if self.missing:
            self.programs_row.set_open(True)
        self.changed.emit()

    # ----- installing programs -----
    def show_install_buttons(self):
        """Install next to each missing program this computer can download, Reinstall next to a copy of the app's own
        that does not start, Update next to one that works (ffmpeg and ffprobe come together, so one Update
        for both); Cancel while its group installs."""
        with language.speaking(self.page.built_language, setup_texts.__name__):     # setup may speak another one just now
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
                setup_runner.INSTALL: (setup_texts.BUTTON_INSTALL, 'install', setup_texts.INSTALL_NAME, setup_texts.INSTALL_TIP),
                setup_runner.REINSTALL: (setup_texts.BUTTON_REINSTALL, 'refresh', setup_texts.REINSTALL_NAME, setup_texts.REPLACE_TIP),
                setup_runner.UPDATE: (setup_texts.BUTTON_UPDATE, 'install', setup_texts.UPDATE_NAME, setup_texts.REPLACE_TIP)}[offer]
            shown = setup_texts.UNIT_NAMES[unit]
            if offer == setup_runner.UPDATE:
                updating.add(unit)
            recipe = setup_sources.recipe(unit)
            install.setText(text)
            set_icon(install, icon)
            install.setAccessibleName(name_text.format(unit=shown if offer == setup_runner.UPDATE else name))
            install.setToolTip(tip.format(unit=shown, publisher=setup_sources.shown(recipe.publisher)) if tip and recipe else '')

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
            configured = self.settings.get('tool_paths') or {}
            for name, edit in self.paths.items():
                edit.setText(configured.get(name, ''))
            self.check_programs()

    # ----- the app's own tests; in the downloaded app, which has no test files, a check of what it needs (app/checkup.py) -----
    def _build_tests(self, group):
        checks = launch.packaged()
        self.tests_row = self.add(group, Fold(texts.CHECK_APP, texts.CHECK_APP_NOTE) if checks else Fold(texts.RUN_TESTS, texts.RUN_TESTS_NOTE),
                                  texts.TESTS_WORDS)
        self.test_suite = QComboBox()
        self.test_suite.setAccessibleName(texts.TEST_NAME)
        for suite in selftest.suites():
            self.test_suite.addItem(suite.title, suite.key)
        choose_row = SettingRow(texts.TEST, '', self.test_suite, buddy=self.test_suite, sub=True)
        self.tests_row.body_layout.addWidget(choose_row)
        self.test_result = StatusLabel()
        self.test_details = button(texts.BUTTON_DETAILS, self.show_test_details, 'outlined',
                                   texts.CHECK_DETAILS_TIP if checks else texts.DETAILS_TIP, icon='info')
        self.test_details.setAccessibleName(texts.DETAILS_NAME)
        self.test_button = button(texts.CHECK_APP, self.check_app, 'outlined') if checks else button(texts.RUN_TESTS, self.run_tests, 'outlined')
        self.tests_row.body_layout.addWidget(SettingRow('', self.test_result, self.test_details, self.test_button, sub=True))
        self.test_details.setVisible(False)
        self.test_job = None
        self.checked = None                     # what "Check the app" found
        choose_row.setVisible(not checks)

    def run_tests(self):
        suite, shown = self.test_suite.currentData(), self.test_suite.currentText()
        self.test_button.setEnabled(False)
        self.test_details.setVisible(False)
        self.test_result.setText(texts.TESTING.format(suite=shown))
        set_role(self.test_result, 'dim')
        job = self.ctx.jobs.submit(texts.TEST_JOB.format(suite=shown), 'settings', lambda job: selftest.run(job, suite), start=False)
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
        self.test_result.setText(texts.CHECKING_APP)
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
            return show_details(self.page, texts.CHECK_RESULTS, self.checked.summary(), self.checked.text())
        if self.test_job is not None:
            summary, details = job_text(self.test_job)
            return show_details(self.page, texts.TEST_RESULTS, summary, details)
        return None

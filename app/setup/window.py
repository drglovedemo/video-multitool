"""The setup window: the language, light or dark (``look_step``), the options (``options_step``), then everything the app downloads, a row each: what it is for, whether it is needed, how
large it is and whose it is, with Install / Cancel / Try again. The needed ones come first; then what pages offer
(``core.toolkit.Extra``: Whisper), which is optional and never opens this window. While a needed one is missing its Install is
the main button, afterwards Continue is. It opens a moment after the main window whenever a needed program is missing
(``MainWindow.offer_setup``), and from Settings → General → Run setup again. It does not wait for an answer: the
app stays usable, and installs keep running in Activity when it is closed. Texts: ``app.setup.texts``.

All four steps show on the first start, even when the programs are found, and with Run setup again, and Back leads to the one
before; when only a program is missing the window opens with the downloads. The window is as tall as the tallest of the four from the
beginning, and one step goes over into the next. The language step has a welcome on the first start: two choices, each written in its own language, the computer's language picked to begin with. The choice is saved and the rest of
setup shows in it at once (Run setup again has no welcome). The main window keeps the language it was built in until a restart:
when they differ, the program step says so and offers Restart now. Closed without it, the whole app speaks the window's language
again (``SettingsPage._setup_closed``).
"""
from __future__ import annotations

from contextlib import nullcontext

from PySide6.QtCore import QCoreApplication, QEvent, Qt, Signal
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from core import fonts, language, motion, moves, theme, words
from core import texts as core_texts
from core.details import job_text, show_details
from core.jobs import CANCELLED, FAILED, Job
from core.widgets import Segmented, button, label, on_keyboard, set_icon, set_role

from .. import texts as app_texts
from ..parts import StatusLabel, set_problem
from . import runner, sources, texts
from .look_step import LookStep
from .options_step import OptionsStep

LOGO = 48                   # px, beside the welcome
STEPS = 4


class _Row:
    """One download: its name, whether it is needed and how large it is, what it does, whose it is, its status (a message
    gets the whole width) and a progress bar under each other; the button on the right. A row of a panel like a
    Settings group (``frame``), with the problem look while something needed is missing."""

    def __init__(self, unit: str, name: str, about: str, publisher: str, group: QVBoxLayout, window: 'SetupWindow'):
        self.unit, self.shown_name = unit, name
        self.frame = QFrame()
        self.frame.setObjectName('SetupRow')
        across = QHBoxLayout(self.frame)
        across.setContentsMargins(16, 12, 16, 12)
        across.setSpacing(16)
        column = QVBoxLayout()
        column.setSpacing(3)
        self.name = label(name, 'strong')
        self.kind = label('')
        self.detail = label(about, 'dim', wrap=True)
        self.publisher = label(texts.FROM.format(publisher=publisher), 'small', wrap=True)
        self.status = StatusLabel(role=None, idle=('busy', 'refresh'))
        for item in (self.name, self.kind, self.detail, self.publisher):
            column.addWidget(item)
        column.addSpacing(3)
        column.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(texts.PROGRESS_NAME.format(unit=name))
        column.addWidget(self.bar)
        self.bar.setVisible(False)
        self.publisher.setVisible(bool(publisher))
        across.addLayout(column, 1)
        self.action = button(texts.BUTTON_INSTALL, lambda _=False: window.press(unit), 'outlined', icon='install')
        self.details = button(core_texts.DETAILS_MENU, lambda _=False: window.show_why(unit), 'ghost')     # why it failed
        self.details.setAccessibleName(texts.DETAILS_NAME.format(unit=name))
        keys = QVBoxLayout()
        keys.setSpacing(8)
        keys.addWidget(self.action)
        keys.addWidget(self.details, 0, Qt.AlignmentFlag.AlignRight)
        keys.addStretch()
        across.addLayout(keys)
        self.details.setVisible(False)
        group.addWidget(self.frame)

    def say(self, text: str, role: str | None):
        self.status.setText(text)
        set_role(self.status, role)
        set_problem(self.frame, role == 'error')

    def say_size(self, needed: bool, size: int):
        """Needed or optional, and how large the download is while it is still to come (0: nothing to come)."""
        kind = texts.NEEDED if needed else texts.OPTIONAL
        self.kind.setText(texts.ABOUT_SIZE.format(kind=kind, size=words.size(size)) if size else kind)

    def offer(self, text: str | None, main: bool = False):
        """Show the row's button with this text (Install, Try again, Cancel), or hide it (None). ``main``: it is what to
        do now."""
        self.action.setVisible(text is not None)
        if text is not None:
            self.action.setText(text)
            set_role(self.action, 'primary' if main else 'outlined')
            set_icon(self.action, {texts.BUTTON_CANCEL: 'close', texts.BUTTON_TRY_AGAIN: 'refresh',
                                   texts.BUTTON_REINSTALL: 'refresh'}.get(text, 'install'))
            name = {texts.BUTTON_CANCEL: texts.CANCEL_NAME,
                    texts.BUTTON_REINSTALL: texts.REINSTALL_NAME}.get(text, texts.INSTALL_NAME)
            self.action.setAccessibleName(name.format(unit=self.shown_name))

    def show_job(self, job: Job):
        self.say(job.message or texts.STATUS_WAITING, 'busy')
        if job.progress is None:
            self.bar.setRange(0, 0)              # busy, no percentage
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(int(job.progress))
        self.bar.setVisible(True)


class SetupWindow(QDialog):
    language_chosen = Signal(str)       # the language step saved this language
    appearance_chosen = Signal(str)     # light, dark or the computer's own; Settings saves it and puts it on
    restart_wanted = Signal()           # Restart now: the main window restarts the app in the new language

    def __init__(self, installs: runner.Installs, parent: QWidget | None = None, built_language: str | None = None, mover=None):
        super().__init__(parent)
        fonts.load()                    # the app's fonts, also if this window ever opens before the main window
        self.installs, self.mover = installs, mover         # ``mover``: app.moving.mover.Mover
        # The language the main window was built in: a different choice needs a restart to show everywhere.
        self.built_language = self.language = built_language or language.current()      # ``language``: what setup speaks
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        self.language_step: QWidget | None = None
        self.look_step: LookStep | None = None
        self.options_step: OptionsStep | None = None
        self._chosen = False
        self.opens_videos = False           # Windows' own page follows once this window closes (``SettingsPage._setup_closed``)
        self._welcoming = self._whole = False       # the first start; from the first step on (with Back)
        self.programs_step: QWidget | None = None
        self._programs_language = None
        self._sized = False
        self._begins = self.show_programs           # the step setup begins with
        self._tall, self._measuring = 0, False      # as tall as the tallest step; they are looked at only for that
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)      # it can hold the focus itself (``_lead_to``)
        self._main = None                   # the bright button Enter presses
        self.show_programs()
        installs.changed.connect(self.refresh)
        installs.checked.connect(self.refresh)
        installs.progress.connect(self.show_progress)

    # ----- the steps -----
    def begin(self, language_step: bool = True, goes_on=None):
        """All four steps: language, light or dark, options, programs (the first start, Run setup again), or only the programs (one is
        missing). ``goes_on``: the app has moved and setup carries on after the options; or it could not, and says so there (``moving.note.Note``)."""
        self._whole = language_step
        self._welcoming = language.saved(self.installs.ctx.settings) is None
        self._chosen = False
        self._tall, self.opens_videos = 0, False
        self._begins = self.show_language if language_step else self.show_programs
        if goes_on is not None:
            self._begins = lambda: self._say_why(goes_on.why) if goes_on.why else self.show_programs()
        if language_step and self.isVisible():
            self._measure()
        if goes_on is not None:
            self._chosen = True
            chosen = goes_on.then.get('options')
            self.opens_videos = not goes_on.why and isinstance(chosen, dict) and chosen.get('open_with') is True
        self._begins()

    def _measure(self):
        """How tall the tallest step is, so that the window does not change its size from one to the next."""
        self._measuring = True
        try:
            for show in (self.show_look, self.show_options, self.show_programs, self.show_language, self._begins):       # (the last one stays)
                show()
                # (Qt makes no window lower than its layout's smallest height, which it reckons for narrower texts)
                self._tall = max(self._tall, self._needed(), self.layout().totalMinimumSize().height())
        finally:
            self._measuring = False

    def _goes_over(self):
        """The step that is seen goes over into the next one, as pages do."""
        return nullcontext() if self._measuring else moves.change(self, duration=motion.PAGE)

    def _where(self, number: int) -> str:
        return texts.STEP.format(number=number, count=STEPS)

    def show_language(self):
        with self._goes_over():
            self._show_language()

    def _show_language(self):
        self._clear()
        self.language_step = step = QWidget()
        column = QVBoxLayout(step)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        if self._welcoming:
            column.addLayout(self._welcome())
        else:
            column.addWidget(label(texts.LANGUAGE_TITLE, 'title'))
        column.addWidget(label(texts.LANGUAGE_INTRO, 'dim', wrap=True))
        chosen = language.saved(self.installs.ctx.settings) or language.current()
        self.language_choice = Segmented(list(language.LANGUAGES.items()), chosen)
        self.language_choice.setAccessibleName(texts.LANGUAGE_TITLE)
        choice_row = QHBoxLayout()
        choice_row.addWidget(self.language_choice)
        choice_row.addStretch()
        column.addLayout(choice_row)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addWidget(label(self._where(1), 'small'))
        buttons.addStretch()
        self.language_continue = button(texts.BUTTON_CONTINUE, self.choose_language, 'primary')
        buttons.addWidget(self.language_continue)
        column.addLayout(buttons)
        self._show_step(step, self.language_continue, texts.WELCOME_TITLE if self._welcoming else texts.LANGUAGE_TITLE)

    def show_look(self):
        with self._goes_over():
            self._show_look()

    def _show_look(self):
        self._clear()
        with self._borrowed():
            self.look_step = step = LookStep(self.installs.ctx.settings, self.show_language, self.show_options, self._where(2))
        step.appearance_picked.connect(self.appearance_chosen)
        self._show_step(step, step.go_on, texts.LOOK_TITLE)

    def show_options(self):
        with self._goes_over():
            self._show_options()

    def _show_options(self):
        self._clear()
        with self._borrowed():
            self.options_step = step = OptionsStep(self.installs.ctx, self._welcoming and not self._chosen, self.show_look, self._options_chosen, self._where(3), self.mover)
        self._show_step(step, step.go_on, texts.OPTIONS_TITLE)

    def _say_why(self, why: str):
        """The app could not be moved: back on the options, with the reason."""
        self.show_options()
        self.options_step.say_why(why)

    def _options_chosen(self):
        self._chosen = True             # Back shows what was chosen, not what a new installation begins with
        self.opens_videos = self.opens_videos or self.options_step.opens_videos
        self.show_programs()

    def _show_step(self, step: QWidget, go_on, title: str):
        """One of the steps before the programs, which wait hidden (what they are downloading goes on)."""
        self.programs_step.setVisible(False)        # first: Qt makes the window high enough for all that is shown
        self.layout().addWidget(step)
        step.setVisible(True)               # now, not when Qt gets to it: the window is measured below
        self.done_button.setDefault(False)
        go_on.setDefault(True)
        self._lead_to(go_on)
        self.setWindowTitle(title)
        self._resize_to_step()

    def _clear(self):
        """Take away the step before the programs that is shown now."""
        for step in (self.language_step, self.look_step, self.options_step):
            if step is not None:
                self._drop(step)
        self.language_step = self.look_step = self.options_step = None

    def _welcome(self) -> QHBoxLayout:
        """The logo, and in one line what the app does."""
        across = QHBoxLayout()
        across.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(theme.logo(LOGO, self.devicePixelRatioF()))
        across.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        said = QVBoxLayout()
        said.setSpacing(3)
        said.addWidget(label(texts.WELCOME_TITLE, 'big_title', wrap=True))
        said.addWidget(label(texts.WELCOME_INTRO, wrap=True))
        across.addLayout(said, 1)
        return across

    def choose_language(self):
        """Save the chosen language, speak it from here on and go on. Only setup and what it downloads: the window behind it, and a
        page that is opened there meanwhile, keep the language the app was started in."""
        code = self.language_choice.value()
        self.installs.ctx.settings.set(language.SETTING, code)
        self.speak(code)
        self.language_chosen.emit(code)
        self.show_look()

    def speak(self, code: str):
        self.language = code
        language.use_only(None if code == language.current() else code, texts.__name__)

    def _borrowed(self, *names: str):
        """Texts of the app that setup shows too, in the language of setup."""
        return language.speaking(self.language, *(names or (app_texts.__name__, core_texts.__name__)))

    def _about(self, extra) -> tuple[str, str, str, str]:
        with self._borrowed(type(extra).__module__.rpartition('.')[0] + '.texts'):
            return extra.texts()

    def show_programs(self):
        with self._goes_over():
            self._show_programs()

    def _show_programs(self):
        """The programs step, made again when the language changed since it was made (its texts are in the old one)."""
        if self.programs_step is None or self._programs_language != self.language:
            if self.programs_step is not None:
                self._drop(self.programs_step)
            with self._borrowed():
                self._build_programs()
        self._clear()
        for widget in (self.back_button, self.where):
            widget.setVisible(self._whole)
        self.programs_step.setVisible(True)
        self.setWindowTitle(texts.WINDOW_TITLE)
        chosen = language.saved(self.installs.ctx.settings) or language.current()
        changed = chosen != self.built_language
        with self._borrowed():
            self.restart_note.setText(app_texts.LANGUAGE_RESTART.format(language=language.LANGUAGES[chosen]))
        for widget in (self.restart_note, self.restart_button):
            widget.setVisible(changed)
        self.refresh()
        self._resize_to_step()

    def _build_programs(self):
        self._programs_language = self.language
        self.programs_step = step = QWidget()
        column = QVBoxLayout(step)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.WINDOW_TITLE, 'title'))
        restart = QHBoxLayout()                 # a new language: the rest of the app shows it after a restart
        self.restart_note = label('', 'warning', wrap=True)
        restart.addWidget(self.restart_note, 1)
        self.restart_button = button(app_texts.BUTTON_RESTART, self.restart_wanted.emit, 'outlined',
                                     app_texts.RESTART_TIP)
        restart.addWidget(self.restart_button, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(restart)
        self.intro = label(texts.INTRO, 'dim', wrap=True)
        column.addWidget(self.intro)
        group = QFrame()                        # a panel like a Settings group
        group.setObjectName('SetupGroup')
        rows = QVBoxLayout(group)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        self.rows = {}
        for unit in sources.UNITS:
            recipe = sources.recipe(unit)
            self.rows[unit] = _Row(unit, texts.UNIT_NAMES[unit], texts.PURPOSE[unit],
                                   sources.shown(recipe.publisher) if recipe else '', rows, self)
        self.extras = self.installs.extras()
        for unit, extra in self.extras.items():
            name, about, publisher, _later = self._about(extra)
            self.rows[unit] = _Row(unit, name, about, publisher, rows, self)
        column.addWidget(group)
        self.summary = StatusLabel(texts.ALL_READY, 'ok')       # how the whole stands, and whether to go on
        column.addWidget(self.summary)
        column.addStretch()
        buttons = QHBoxLayout()
        self.back_button = button(texts.BUTTON_BACK, self.show_options, 'outlined')
        buttons.addWidget(self.back_button)
        buttons.addSpacing(8)
        self.where = label(self._where(4), 'small')
        buttons.addWidget(self.where)
        buttons.addStretch()
        self.done_button = button(texts.BUTTON_CONTINUE, self.close, 'primary', texts.CONTINUE_TIP)
        buttons.addWidget(self.done_button)
        column.addLayout(buttons)
        self.layout().addWidget(step)
        # Hidden only once they are in the window (a widget shown without a parent becomes a window)
        for widget in (self.restart_note, self.restart_button, self.back_button, self.where):
            widget.setVisible(False)

    def _drop(self, step: QWidget):
        step.setVisible(False)
        self.layout().removeWidget(step)
        step.deleteLater()

    def _resize_to_step(self):
        if self.isVisible():
            self.fit(exactly=not self._tall)        # (with all steps it never gets lower on the way)
        else:
            self._sized = False             # showEvent fits it

    # ----- size -----
    def fit(self, exactly: bool = False):
        """As tall as the texts need at the current width (Qt would size wrapped texts for a narrower window and
        spread the rest between the rows). Only grows afterwards, so a size the user chose is kept."""
        needed = max(self._needed(), self._tall)
        if exactly or self.height() < needed:
            self.resize(self.width(), needed)

    def _needed(self) -> int:
        self.ensurePolished()                     # the style sheet's fonts first: they decide where texts wrap
        # A row that says something longer now is measured again only when Qt gets to it: here it must be now, or the window
        # stays as tall as the shorter words needed and cuts the letters off.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        self.layout().activate()
        return self.layout().totalHeightForWidth(self.width())

    def showEvent(self, event):
        super().showEvent(event)
        if self._whole and not self._tall:      # only now: before, nothing has the sizes it will have
            self._measure()
        self.fit(exactly=not self._sized)
        self._sized = True
        if self.programs_step.isVisible():
            self._lead_to(self._main)

    # ----- installing -----
    def _lead_to(self, main):
        """Enter presses the bright button. Left alone, Qt gives the focus to the next button it finds when one goes away, and Enter with
        it (e.g. to Whisper's Install). Only a person on the keyboard gets the focus, and its ring, on the button itself."""
        (main if on_keyboard() else self).setFocus()

    def show_why(self, unit: str):
        """The technician's words about an install that failed."""
        job = self.installs.job(unit)
        return None if job is None else show_details(self, texts.WINDOW_TITLE, *job_text(job))

    def press(self, unit: str):
        if self.installs.running(unit):
            self.installs.cancel(unit)
        elif unit in self.extras:
            self.installs.fetch(self.extras[unit])
        else:
            self.installs.start(unit)

    def refresh(self):
        """Look at everything again (after an install started or ended, or when the window is opened)."""
        held = self.focusWidget()
        lacking = [unit for unit in sources.UNITS if self._show_needed(unit, self.rows[unit])]
        later = [unit for unit, extra in self.extras.items() if self._show_extra(extra, self.rows[unit])]
        installs = [unit for unit in lacking if self.rows[unit].action.property('role') == 'primary']
        if any(self.installs.running(unit) for unit in self.rows):
            self.summary.setText(texts.GOES_ON)
        elif lacking:
            self.summary.setText(texts.WITHOUT)
        else:
            self.summary.setText(texts.APP_READY if later else texts.ALL_READY)
        set_role(self.summary, 'dim' if lacking or self.summary.text() == texts.GOES_ON else 'ok')
        self.intro.setText(texts.INTRO if lacking else texts.INTRO_READY)
        # One bright button: what is missing first, then Continue. It is also the one Enter presses.
        set_role(self.done_button, 'outlined' if installs else 'primary')
        if self.language_step is self.look_step is self.options_step is None:     # on those steps their own Continue is the default
            main = self.rows[installs[0]].action if installs else self.done_button
            if self.isVisible() and (main is not self._main or held is None or held.isHidden()):
                self._lead_to(main)
            main.setDefault(True)
            self._main = main
        if self._sized and self.programs_step.isVisible():
            self.fit()

    def _show_needed(self, unit: str, row: _Row) -> bool:
        """A program the app cannot do without. Answers whether it is still lacking."""
        job, recipe = self.installs.job(unit), sources.recipe(unit)
        missing = runner.missing_programs(unit)
        broken = not missing and bool(self.installs.needed(unit))       # there, but it does not start
        lacking = bool(missing) or broken
        row.say_size(True, recipe.size if recipe and lacking else 0)
        if self._show_running(row, job):
            return lacking
        if not lacking:
            row.say(texts.STATUS_INSTALLED, 'ok')
            row.offer(None)
        elif not runner.can_install(unit):
            row.say(texts.STATUS_MISSING_MANUAL.format(manual=sources.manual(unit)), 'error')
            row.offer(None)
        elif job is not None and job.state == FAILED:
            row.say(self._why(job), 'error')
            row.offer(texts.BUTTON_TRY_AGAIN, main=True)
        elif broken:
            row.say(texts.STATUS_BROKEN, 'error')
            row.offer(texts.BUTTON_REINSTALL, main=True)
        else:
            cancelled = job is not None and job.state == CANCELLED
            row.say(texts.STATUS_CANCELLED if cancelled else texts.STATUS_MISSING, 'dim' if cancelled else 'error')
            row.offer(texts.BUTTON_INSTALL, main=True)
        return lacking

    def _show_extra(self, extra, row: _Row) -> bool:
        """Something optional: not having it is no problem. Answers whether it is not here."""
        job, here = self.installs.job(extra.id), extra.here()
        row.say_size(False, 0 if here else extra.size())
        if self._show_running(row, job):
            return not here
        if here:
            row.say(texts.STATUS_INSTALLED, 'ok')
            row.offer(None)
        elif job is not None and job.state == FAILED:
            row.say(self._why(job), 'warning')
            row.offer(texts.BUTTON_TRY_AGAIN)
        else:
            row.say(texts.STATUS_CANCELLED if job is not None and job.state == CANCELLED else self._about(extra)[3], 'dim')
            row.offer(texts.BUTTON_INSTALL)
        return not here

    @staticmethod
    def _show_running(row: _Row, job: Job | None) -> bool:
        running = job is not None and job.active
        row.details.setVisible(job is not None and job.state == FAILED)
        if running:
            row.show_job(job)
            row.offer(texts.BUTTON_CANCEL)
        else:
            row.bar.setVisible(False)
        return running

    @staticmethod
    def _why(job: Job) -> str:
        """Why it failed; an error nobody expected has only a technician's words, which Details… shows."""
        return job.error if job.problem is not None else texts.UNEXPECTED

    def show_progress(self):
        """A running install moved on: only its row changes (nothing is looked up)."""
        for unit, row in self.rows.items():
            job = self.installs.job(unit)
            if job is not None and job.active:
                row.show_job(job)
        if self._sized and self.programs_step.isVisible():
            self.fit()

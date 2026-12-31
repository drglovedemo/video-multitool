"""The Settings page: it puts the sections in the overview and holds what they share. What the window uses of it (contract:
docs/contracts/settings.md): ``installs``, ``updates``, ``open_setup``, ``setup_window``, ``pick_output``, ``home``, ``show_updates``,
``show_programs``, and the signals ``restart_wanted`` and ``shortcuts_wanted``."""
from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from core import language, motion, theme
from core.toolkit import Context
from core.widgets import page

from .. import window_texts
from ..moving.mover import Mover
from ..setup import runner as setup_runner
from ..update.runner import Updates
from .advanced.section import Advanced
from .computer.section import Computer
from .files.section import Files
from .general.section import General
from .look.section import Look
from .overview import Overview
from .player.section import PlayerSection

COLUMN_WIDTH = 860         # px: the page's one column
SECTIONS = (General, Look, PlayerSection, Files, Computer, Advanced)       # in the order they are shown


class SettingsPage(QWidget):
    restart_wanted = Signal()                   # Restart now (a new language): the window restarts the app
    shortcuts_wanted = Signal()                 # the list of keyboard shortcuts: the window shows it
    _setting_said = Signal(str)                 # a setting changed, on any thread (an install saves some on its own)

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack
        page(self)
        self.ctx = ctx
        self.built_language = language.current()    # the language this page (and the window) was built in
        self.installs = setup_runner.Installs(ctx, self)        # Install buttons and the setup window share one set of install jobs
        self.updates = Updates(ctx, self)
        self.mover = Mover(ctx, self)               # the app moves itself to Programs (app/moving)
        self.setup_window = None
        self._coming_in = 0.0
        # One column (at most COLUMN_WIDTH). What is taller than the window scrolls instead of being squeezed together.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        across = QHBoxLayout(content)
        across.setContentsMargins(theme.SIDE, 20, theme.SIDE, theme.SIDE)
        self.overview = Overview(scroll)
        self.overview.setMaximumWidth(COLUMN_WIDTH)
        across.addWidget(self.overview, 1)
        across.addStretch(0)
        self.sections = {}
        for make in SECTIONS:
            section = make(self)
            self.sections[section.key] = section
            self.overview.add(section)
        self.general: General = self.sections['general']
        self.look: Look = self.sections['look']
        self.player: PlayerSection = self.sections['player']
        self.files: Files = self.sections['files']
        self.computer: Computer = self.sections['computer']
        self.advanced: Advanced = self.sections['advanced']
        self.overview.finish()
        self._setting_said.connect(self._setting_changed)
        ctx.settings.on_change(self._say_setting)

    def _say_setting(self, key: str):
        try:
            self._setting_said.emit(key)
        except RuntimeError:            # the window is gone; the settings live on
            pass

    def _setting_changed(self, key: str):
        """Also when something else changed it (setup, the Player's menu)."""
        self.player.setting_changed(key)
        self.overview.refresh()

    # ----- what the sections share -----
    def open_setup(self, language_step: bool = True, goes_on=None):
        """The setup window (Run setup again; at start-up when a program is missing or no language was chosen yet):
        made once, then shown again. ``language_step``: start with the language, else with the programs. ``goes_on``: after a move, a
        ``moving.note.Note``."""
        if self.setup_window is None:
            from ..setup.window import SetupWindow
            self.setup_window = SetupWindow(self.installs, self.window(), self.built_language, self.mover)
            self.setup_window.language_chosen.connect(self.general.language_chosen)
            self.setup_window.appearance_chosen.connect(self.look.appearance_chosen)
            self.setup_window.restart_wanted.connect(self.restart_wanted)
            self.setup_window.finished.connect(self._setup_closed)
        self.setup_window.begin(language_step, goes_on)
        self.setup_window.show()
        self.setup_window.raise_()
        self.setup_window.activateWindow()
        return self.setup_window

    def _setup_closed(self):
        """Setup spoke the language chosen there. The window keeps to its own until the restart, or half of it would change; what an
        install said in the meantime is said again."""
        self.computer.read_again()          # setup's options step may have changed what these rows show
        if self.setup_window.opens_videos:
            self.setup_window.opens_videos = False
            self.computer.choose_in_windows()
        if self.setup_window.language == self.built_language:
            return
        self.setup_window.speak(self.built_language)
        self.general.show_language_state(self.general.language.currentData())
        self.ctx.bus.message.emit(window_texts.READY)     # (a missing program comes after it, with ``changed``)
        self.installs.changed.emit()
        if self.advanced.checked_once:
            self.advanced.check_programs()

    def coming_in(self) -> float:
        """How many ms from now the page has come in: what starts now, or puts new words in it, would hold it up."""
        return self._coming_in

    def when_come_in(self, call):
        if self._coming_in:
            QTimer.singleShot(round(self._coming_in), self, call)
        else:
            call()

    # ----- what the window asks for -----
    def pick_output(self):
        self.files.pick_output()

    def home(self):
        """The overview (another click on Settings in the bar at the top)."""
        self.overview.home()

    def show_updates(self):
        """Settings → General → Updates (the bottom bar's update note)."""
        self.overview.go_to(self.general.updates_box)

    def show_programs(self):
        """Settings → Advanced, with the programs folded out (a job failed because one is missing)."""
        self.overview.go_to(self.advanced.programs_row)
        self.advanced.programs_row.set_open(True)

    def showEvent(self, event):     # noqa: N802 (Qt's name)
        super().showEvent(event)
        self._coming_in = 2 * motion.NORMAL if motion.enabled() and not self.advanced.checked_once else 0
        for section in self.sections.values():
            section.shown()
        self._coming_in = 0
        self.overview.refresh()

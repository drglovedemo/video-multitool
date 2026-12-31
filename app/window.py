"""Main window: the pages' names in a bar at the top, one page per tool, a line at the bottom with an Activity drawer above it."""
from __future__ import annotations

import inspect
import os
import sys
import threading
import time
import traceback

import shiboken6
from PySide6.QtCore import QEventLoop, QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QGuiApplication
from PySide6.QtWidgets import (QApplication, QMainWindow, QPlainTextEdit, QSplitter, QVBoxLayout,
                               QWidget)

import core
from core import applog, clipboard, language, media, motion, moves, proc, programs, running, safety, settings, startlog, theme
from core import texts as core_texts
from core.bus import Bus, missing_note
from core.errors import MultitoolError, TooSlow, technical
from core.folders import in_order
from core.jobs import DONE, FAILED, JobManager
from core.subtitles import cues
from core.theme import app_icon
from core.settings import TAB_ORDER
from core.toolkit import EXTRAS, Context
from core.widgets import add_shortcut, label, page, shortcut_tip

from . import focus, handover, keys_window, launch, lostfiles, made, navigator, pageorder, placement, registry, taborder, titlebar, tray
from . import texts as app_texts
from . import window_texts as texts
from .activity import ACTIVITY_KEYS, ActivityDrawer, BottomBar, LogView, tell_reader
from .dropframe import DropFrame
from .parts import ProblemBlock, QuietStrip, ask as confirm, tell_error as error_box
from .setup import sources as setup_sources
from .update import texts as update_texts


MOST_CARRIED = 25000            # letters: Windows takes about 32,000 on a command line
ANSWER_MS = 200                 # files for a page wait while a question is open: how often it is looked whether it is answered
OPENED_FILES_GO_TO = 'player'     # the page for files opened with the app ("Open with", a double-click, the Dock)
DEFAULT_SIZE = (1440, 900)
MINIMUM_SIZE = (960, 600)       # fits a 1366×768 screen with the taskbar and title bar
SETUP_AFTER_SHOW_MS = 250       # after a hidden start, when the language step opens once the window is shown
LONG_WORK_S = 30        # work that took this long is told of when it ends (``_work_ended``)
CLOSE_WAIT_S = 15               # closing waits this long at most for the cancelled jobs to end, and
HELPER_PATIENCE_S = 20           # closing for an update took longer than this: its helper gets a new start
SWAP_WAIT_S = 45                # this long while a file is being replaced (an update's helper waits 60 s for the app to close)
READ_FIRST_S, OPEN_FIRST_S = 0.06, 0.3      # started with a file: the window waits this long for it at most (open_before_shown)
BUILD_AFTER_MS = 3000           # started with files: the other pages wait for the first picture, at most this long,
BETWEEN_PAGES_MS = 40           # ... and then come one by one, with room for the pictures of a video that plays
SETTLED_MS = 700                # after the window is first shown: it has its real place on the screen (app/placement.py)


def default_size() -> tuple[int, int]:
    """1440×900, or less on a smaller screen: never larger than the screen space left for windows
    (minus room for the title bar and frame), never smaller than MINIMUM_SIZE."""
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return DEFAULT_SIZE
    free = screen.availableGeometry()
    return (max(MINIMUM_SIZE[0], min(DEFAULT_SIZE[0], free.width() - 16)),
            max(MINIMUM_SIZE[1], min(DEFAULT_SIZE[1], free.height() - 40)))


class LogSink(QObject):
    """Thread-safe log: any thread may call write(); lines go to the log file and are shown on the GUI thread."""
    line = Signal(str)

    def write(self, text: str):
        applog.write(str(text))         # the file first: it also hears what comes after the window is gone
        self.show(text)

    def show(self, text: str):
        """Only the Log tab: a job's lines (``Job.log`` writes them into the file itself)."""
        self.line.emit(applog.without_paths(str(text)))


class ToolError(QWidget):
    """Shown in place of a page that failed to load, with the technical details. The other pages keep working."""

    def __init__(self, name: str, details: str, parent=None):
        super().__init__(parent)
        self.details = details
        page(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SIDE, 20, theme.SIDE, theme.SIDE)
        layout.setSpacing(16)
        layout.addWidget(ProblemBlock(texts.PAGE_FAILED.format(name=name)))
        layout.addWidget(label(core_texts.DETAILS, 'heading'))
        text = QPlainTextEdit(details)
        text.setObjectName('Details')
        text.setAccessibleName(core_texts.DETAILS)
        text.setReadOnly(True)
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(text, 1)


class MainWindow(QMainWindow):
    programs_checked = Signal(object)       # the start-up program check's answer: the missing programs (None: failed)
    programs_tried = Signal(object, object)     # programs that started: {name: version}; the ones that did not: [name]
    settings_not_saved = Signal(str)        # saving settings.json keeps failing (any thread): the reason
    _picture_seen = Signal()                # started with a video: its first picture was painted (core/startlog.py)
    files_lost = Signal(object)             # lostfiles.find()'s answer, when there is anything to say

    def __init__(self, lazy: bool = False, files=(), queue: bool = False, to: str = ''):
        """``lazy`` (only ``app.main``): only the page shown first is built now (the page open last time,
        ``app/placement.py``, or the first in the menu); the others, and Settings after them, wait as empty pages until
        ``build_rest()`` builds them one per turn of the event loop, or until they are needed. Without it (tests,
        screenshots) every page is built at once. ``files``: what the app was started with (``open_paths`` or, with ``queue``,
        ``queue_paths`` gets them a moment later; with ``to``, a page's id, ``give_to``): the page they go to is the first one then."""
        super().__init__()
        self.setWindowTitle(f'Video Multitool {core.shown_version()}')
        self.setWindowIcon(app_icon())
        self.setMinimumSize(*MINIMUM_SIZE)
        self.resize(*default_size())
        self.setAcceptDrops(True)

        self.sink = LogSink()
        self.log_view = LogView()
        self.sink.line.connect(self.log_view.append_line)
        safety.set_log(self.sink.write)
        self.settings = settings.current()
        self.settings_not_saved.connect(self.tell_settings_not_saved)
        self.settings.save_failed = self._settings_failed
        self.bus = Bus()
        self.jobs = JobManager(log=self.sink.show)
        self.jobs.ended.connect(self._work_ended)
        self._long_work = False                 # long work ended while the window was not in front
        self.ctx = Context(settings=self.settings, jobs=self.jobs, bus=self.bus, log=self.sink.write,
                           guard=made.guard)
        self.tool_widgets: dict[str, QWidget] = {}     # the pages built so far
        self._waiting: dict[str, tuple] = {}            # tool id → (spec, empty page in its place)
        # Only the real start opens on the page of last time (not the tests and pictures); never Settings, which starts
        # every program to ask for its version when it is shown
        self._lazy, self._first = lazy, placement.last_page(self.settings) if lazy else None
        self._files, self._queueing, self._asked_page = list(files), queue, to
        self._closed = False
        self._files_wait: list[tuple[str, list]] = []       # (give_to: a question is open)
        self._warmed_up = self._rest_begun = False
        self._not_shown_yet = bool(self._files)         # (open_before_shown)
        self._last_tool: str | None = None
        self._page_lines: dict[str, str] = {}           # tool id → its own line for the bottom bar (bus.status)
        self._page_places: dict[str, str] = {}          # tool id → where it saves, when not in the output folder (bus.saves)
        self.listener = None                # app.main's single.Incoming: it stops listening before Restart now
        self._language_when_shown = False   # a hidden start: ask for the language once the window shows
        self._lost_when_shown: list | None = None       # the same for files that are not in their place

        central = QWidget()
        page(central)
        content = QVBoxLayout(central)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        self.stack = navigator.Pages()
        self.tabs = navigator.Navigator(self.stack)
        self.title_bar = titlebar.TitleBar(self, self.tabs, self.close_from_title_bar)
        content.addWidget(self.title_bar)
        # The page and Activity share the height through a splitter: drag the line between them.
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.setChildrenCollapsible(False)
        self.page_area = navigator.PageArea(self.stack)
        self.split.addWidget(self.page_area)
        self.drop_frame = DropFrame(self.page_area)
        self.middle = QWidget()                 # holds it: what is laid over a splitter itself would become one more of its parts
        middle = QVBoxLayout(self.middle)
        middle.setContentsMargins(0, 0, 0, 0)
        middle.addWidget(self.split)
        content.addWidget(self.middle, 1)
        self.drawer = ActivityDrawer(self.jobs, self.log_view, open_settings=self.show_programs)
        self.drawer.setVisible(False)
        self._focus_before_drawer = None        # where the focus was when Activity opened (keyboard users only)
        add_shortcut(self.drawer, 'Escape', self.toggle_drawer, what=texts.CLOSE_ACTIVITY).setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.split.addWidget(self.drawer)
        self.split.setStretchFactor(0, 1)
        self._drawer_sized = False
        self._drawer_open = False
        self._drawer_height = ActivityDrawer.HEIGHT
        self.split.splitterMoved.connect(self._drawer_dragged)
        self.strip = QuietStrip()               # a place for others to fill: docs/contracts/window.md
        content.addWidget(self.strip)
        self.bottom_bar = BottomBar(self.jobs)
        self.bottom_bar.toggle.connect(self.toggle_drawer)
        self.bottom_bar.message_clicked.connect(self.show_message_in_activity)
        content.addWidget(self.bottom_bar)
        self.setCentralWidget(central)
        titlebar.install(self, self.title_bar)
        self.placement = placement.Placement(self, self.settings, MINIMUM_SIZE)
        self.placement.restore()

        self._said_here: tuple | None = None    # words about the open page, and that page: they leave with it
        self.tabs.changed.connect(self._page_opened)
        startlog.note('window frame')
        self.tabs.before_open = self._build_at
        self._places: list[pageorder.Place] = []        # the pages by their numbers, as they stand without anybody's wishes
        self._page_keys: list = []                      # Ctrl+1 to Ctrl+9
        self.load_tools()
        startlog.note('pages loaded')
        # Settings waits too in a lazy start: nobody sees it yet, and it is the largest page (``settings_page``)
        self._settings_page = None
        self._settings_empty = QWidget(self.stack)
        page(self._settings_empty)
        self._updates_wanted = False            # start_updates() came before the page that holds the updates
        settings_index = self.tabs.add_page(self._settings_empty, texts.SETTINGS, navigator.SETTINGS, icon='gear')
        self.tabs.clicked_again.connect(lambda index: self.settings_page.home() if index == settings_index else None)
        self.bottom_bar.change_output.connect(lambda: self.settings_page.pick_output())
        self.show_output()
        first = self.tool_widgets.get(self._first) if self._first else None
        if first is not None and self._files and not self._queueing:
            self._tell(first, 'expect_files')
        self.tabs.open(self.stack.indexOf(first) if first is not None else self.tabs.line[0] if self.tabs.line else 0)
        self._add_shortcuts()
        self._add_mac_menu()
        self.bus.show_tool.connect(self.show_tool)
        self.bus.receiver = self.route_files
        self.bus.offers = self.takes_files
        self.bus.status.connect(self._page_says)
        self.bus.saves.connect(self._page_saves)
        self.bus.message.connect(self._say_here)
        # The programs are looked for on a thread: on the window's thread the search can freeze it for a moment. The settings note follows "Ready".
        self._programs_said = ''                # what the bottom bar was last told about missing programs
        self._programs_missing: list | None = None      # the start-up check's answer, once it came
        self._lacking: list | None = None               # the answer of the latest check, and what was opened before
        self._opened: list = []                         # every program was there (_play_when_ready)
        self._setup_when_checked = False                # offer_setup_when_checked() came before the answer
        self.programs_checked.connect(self._programs_known)
        QTimer.singleShot(200, self.check_programs_in_background)
        self.programs_tried.connect(self._programs_started)
        self.update_question = None
        self.bottom_bar.note_clicked.connect(self.show_updates)
        QTimer.singleShot(1500, self.sweep_temp_folders)
        self.files_lost.connect(self.tell_lost_files)
        self._picture_seen.connect(self._begin_rest, Qt.ConnectionType.QueuedConnection)
        # Tray icon: while "Close button keeps the app running in the tray" is on, or after a hidden start.
        self.tray = None
        self._started_hidden = False
        self._quitting = False
        self._again = None                      # what was being done when a page asked to save first: see close_again
        self.ctx.settings.on_change(lambda key: self.update_tray() if key == tray.SETTING else None)
        self.update_tray()
        self.ctx.settings.on_change(lambda key: self.show_output() if key == 'output_root' else None)
        self.tabs.ordered.connect(self._save_order)
        self.tabs.standard_wanted.connect(lambda: self.settings.set(TAB_ORDER, None))
        self.ctx.settings.on_change(lambda key: self._use_order() if key == TAB_ORDER else None)
        if not lazy:
            self._build_settings()
        # Without this Qt gives the opening focus to the first button it finds (Activity), whose keyboard ring would
        # show before anyone touched the keyboard. The first Tab press then starts from the top of the window.
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    # ----- pages -----
    def load_tools(self):
        for loaded in registry.discover():
            spec = loaded.spec
            if spec is None:
                self.tabs.add_page(ToolError(loaded.name, loaded.error, self.stack), loaded.name, icon='warning-circle')
                self._places.append(pageorder.Place(loaded.name))
                self.sink.write(f'The page {loaded.name} failed to load:\n{loaded.error}')
                continue
            self.bus.tools.append(spec)
            if self._lazy:
                widget = QWidget(self.stack)                # the page (and its code) comes later
                page(widget)
                self._waiting[spec.id] = (spec, widget)
            else:
                widget = self._make_tool(spec)
            self.tabs.add_page(widget, spec.title, spec.section, spec.description, spec.icon)
            self._places.append(pageorder.Place(spec.id, spec.section != EXTRAS))
        self._use_order()
        if self.settings.get(TAB_ORDER) is not None and self._to_save() is None:        # damaged, or no longer another one
            self.settings.set(TAB_ORDER, None)
        if self._lazy and self._waiting:
            self._build_waiting(self._first_page())

    # ----- the order of the tabs (app/pageorder.py) -----
    def _use_order(self):
        """Put the pages where the settings say, and everything that goes by their order with them."""
        order = pageorder.from_saved(self._places, self.settings.get(TAB_ORDER))
        numbers = {place.id: number for number, place in enumerate(self._places)}
        self.tabs.arrange([numbers[page] for page in order.bar])
        row = {page: at for at, page in enumerate(pageorder.everywhere(self._places, order))}
        self.bus.tools.sort(key=lambda spec: row[spec.id])
        self._waiting = {page: self._waiting[page] for page in (*order.bar, *order.extras) if page in self._waiting}
        if self._page_keys:
            self._number_pages()

    def _to_save(self) -> dict | None:
        ids = [place.id for place in self._places]
        return pageorder.to_save(self._places, pageorder.arranged(self._places, [ids[number] for number in self.tabs.line]))

    def _save_order(self, moved: int):
        """The person moved this page. (The settings then say that the order changed: ``_use_order``.)"""
        self.settings.set(TAB_ORDER, self._to_save())
        line, title = self.tabs.line, self.tabs.title(moved)
        tell_reader(self.tabs, texts.TAB_PLACE.format(page=title, place=line.index(moved) + 1, count=len(line)) if moved in line else
                    texts.TAB_IN_EXTRAS.format(page=title))

    def pages_in_order(self) -> list[int]:
        """The numbers of all pages, Settings last, for a list of them."""
        numbers = {place.id: number for number, place in enumerate(self._places)}
        order = pageorder.arranged(self._places, [self._places[number].id for number in self.tabs.line])
        return [numbers[page] for page in pageorder.everywhere(self._places, order)] + [len(self._places)]

    def _first_page(self) -> str:
        """In a lazy start, the one page that does not wait: the one the files go to, else the one of last time, else the first in the menu."""
        if self._files:
            target = self._asked_page or (OPENED_FILES_GO_TO if self._queueing else self.taker(self._files, OPENED_FILES_GO_TO))
            if target in self._waiting:
                self._first = target
        return self._first if self._first in self._waiting else next(iter(self._waiting))

    def _tool_error(self, spec, details: str) -> QWidget:
        self.sink.write(f'Tool {spec.title} failed to start:\n{details}')
        widget = ToolError(spec.title, details, self.stack)
        widget.setProperty('tool_id', spec.id)
        self.tool_widgets[spec.id] = widget
        return widget

    def _make_tool(self, spec) -> QWidget:
        """Load a tool's code and build its page; a tool that fails shows the error page in its place."""
        try:
            widget = self._build_page(registry.widget_class(spec))
        except Exception:
            return self._tool_error(spec, traceback.format_exc())
        widget.setProperty('tool_id', spec.id)
        self.tool_widgets[spec.id] = widget
        startlog.note(f'{spec.title} page')
        return widget

    def tool_widget(self, tool_id: str) -> QWidget | None:
        """A tool's page, built now if it was still waiting. None for a tool that is not there."""
        if tool_id in self._waiting:
            self._build_waiting(tool_id)
        return self.tool_widgets.get(tool_id)

    def _build_at(self, index: int):
        """The Navigator is about to show page ``index``: build it first if it is still waiting."""
        if self._settings_page is None and self.stack.indexOf(self._settings_empty) == index:
            self._build_settings()
            return
        for tool_id, (_spec, empty) in list(self._waiting.items()):
            if self.stack.indexOf(empty) == index:
                self._build_waiting(tool_id)
                return

    def _build_waiting(self, tool_id: str):
        spec, empty = self._waiting.pop(tool_id)
        self._put_in_place(empty, self._make_tool(spec))

    def _put_in_place(self, empty: QWidget, widget: QWidget):
        """Put the real page where its empty one waited: the same place in the stack, the same button."""
        index = self.stack.indexOf(empty)
        current = self.stack.currentWidget() is empty
        self.stack.insertWidget(index, widget)
        if current:
            self.stack.setCurrentWidget(widget)
        self.stack.removeWidget(empty)
        empty.deleteLater()

    # ----- Settings -----
    @property
    def settings_page(self):
        """The Settings page, with the installs and the self-update it holds; built now if it was still waiting."""
        if self._settings_page is None:
            self._build_settings()
        return self._settings_page

    def _build_settings(self):
        """Build the Settings page in its place and connect what it holds to the window."""
        from .settings.page import SettingsPage          # with all its sections: not before the window is there
        self._settings_page = made = self._build_page(SettingsPage)
        startlog.note('Settings page')
        self._put_in_place(self._settings_empty, made)
        made.installs.changed.connect(self.check_programs)
        made.restart_wanted.connect(self.restart_app)
        made.shortcuts_wanted.connect(self.show_shortcuts)
        # Self-update: its note in the bottom bar, the restart question, and closing for the restart.
        made.updates.note_changed.connect(self.show_update_note)
        made.updates.ready.connect(self.ask_restart_for_update)
        made.updates.ready_quietly.connect(lambda: self.settings_page.updates.show_line(self.strip))
        made.updates.restart_wanted.connect(self.restart_for_update)
        made.mover.close_wanted.connect(self.restart_for_move, Qt.ConnectionType.QueuedConnection)
        made.mover.said.connect(self._say_here)
        made.mover.tell.connect(self._tell_of_move)
        self.show_update_note()
        if self._updates_wanted:
            self._updates_wanted = False
            made.updates.startup()
            made.mover.startup()

    def start_updates(self):
        """Self-update's work at the start (``app.main``): confirm an update that has just been finished, then the quiet check. Done as
        soon as the Settings page is there, which holds it: that one is built right after the other pages."""
        if self._settings_page is None:
            self._updates_wanted = True
        else:
            self._settings_page.updates.startup()
            self._settings_page.mover.startup()

    def build_rest(self, after_picture: bool = False):
        """Build the waiting pages, one per turn of the event loop, so the window never stops responding for long
        (``app.main`` calls it once the window is shown), and Settings after them. Those under Extras go on waiting until somebody opens
        them or sends them files. ``after_picture``: the app was started with files, so all this waits for the first picture (``BUILD_AFTER_MS``
        at most) and does not hold it up."""
        if after_picture and startlog.when_finished(self._picture_seen.emit):
            QTimer.singleShot(BUILD_AFTER_MS, self, self._begin_rest)
        else:
            self._begin_rest()

    def _begin_rest(self):
        """Once: the first picture came, or was waited for long enough."""
        if not self._rest_begun:
            self._rest_begun = True
            QTimer.singleShot(BETWEEN_PAGES_MS if self._files else 0, self, self._build_next)

    def _build_next(self):
        in_bar = {self._places[number].id for number in self.tabs.line}
        waiting = next((tool_id for tool_id in self._waiting if tool_id in in_bar), None)
        if waiting is not None:
            self._build_waiting(waiting)
            QTimer.singleShot(BETWEEN_PAGES_MS if self._files else 0, self, self._build_next)
        elif self._settings_page is None:
            self._build_settings()

    def warm_up(self):
        """Let the open page get ready for its first use (a page may have ``warm_up()``: docs/contracts/pages.md). ``app.main`` calls it, at once
        when files were opened with the app, else a moment after the window is there; never the tests. Only the first call does anything, and
        none while the app sits in the tray."""
        if not self._warmed_up and (self._files or self.isVisible()):
            self._warmed_up = True
            self._tell(self.stack.currentWidget(), 'warm_up')

    def build_all(self):
        """Build every waiting page now, Settings too (tests and tools that need them all)."""
        while self._waiting:
            self._build_waiting(next(iter(self._waiting)))
        if self._settings_page is None:
            self._build_settings()

    def current_id(self) -> str | None:
        """The open page's tool id (None on Settings or an error page)."""
        return self.stack.currentWidget().property('tool_id')

    def _page_opened(self, index: int):
        """Remember the page for the next start, tell the old and the new page, and show the new one's own line."""
        shown = self.stack.widget(index)
        for widget in self.tool_widgets.values():
            self._tell(widget, 'shown' if widget is shown else 'hidden')
        self._last_tool = shown.property('tool_id') or self._last_tool
        self._leave_words(shown)
        self.bottom_bar.show_page_line(self._page_lines.get(shown.property('tool_id'), ''))
        self.bottom_bar.show_elsewhere(self._page_places.get(shown.property('tool_id'), ''))

    def _tell(self, widget, what: str):
        call = getattr(widget, what, None)
        if call is not None:
            try:
                call()
            except Exception:
                self.sink.write(applog.without_paths(traceback.format_exc()))

    def _page_says(self, tool_id: str, text: str):
        """A page's own line for the bottom bar (``bus.status``): shown while that page is open."""
        self._page_lines[tool_id] = text
        if tool_id == self.current_id():
            self.bottom_bar.show_page_line(text)

    def _page_saves(self, tool_id: str, words: str):
        """A page saves somewhere else than in the output folder (``bus.saves``): shown while that page is open."""
        self._page_places[tool_id] = words
        if tool_id == self.current_id():
            self.bottom_bar.show_elsewhere(words)

    def show_output(self):
        self.bottom_bar.show_output(str(safety.output_folder()))

    def _add_shortcuts(self):
        """Ctrl+1 to Ctrl+9: the pages as they stand in the bar; Ctrl+comma: Settings; Ctrl+J: Activity (Cmd on a Mac);
        F1: the list of all shortcuts."""
        settings_index = len(self.tabs.pages) - 1
        self._number_pages()
        add_shortcut(self, 'Ctrl+,', lambda: self.tabs.open(settings_index), shown_on=self.tabs.pages[settings_index].button,
                     what=self.tabs.title(settings_index))
        add_shortcut(self, ACTIVITY_KEYS, self.toggle_drawer, shown_on=self.bottom_bar.button,
                     what=texts.ACTIVITY)
        if titlebar.IS_WINDOWS:
            add_shortcut(self, 'F11', self.title_bar.toggle_fullscreen, what=texts.FULLSCREEN).setAutoRepeat(False)
        clipboard.paste_key(self, self.take_files, self.bottom_bar.show_message)
        add_shortcut(self, keys_window.KEY, self.show_shortcuts, what=texts.SHORTCUTS).setAutoRepeat(False)

    def _number_pages(self):
        """Ctrl+1 is the first tab, whichever that is: the keys, what their tooltips say, and the words in the list of shortcuts."""
        line = self.tabs.line
        while len(self._page_keys) > min(9, len(line)):
            shiboken6.delete(self._page_keys.pop())
        while len(self._page_keys) < min(9, len(line)):
            place = len(self._page_keys)
            self._page_keys.append(add_shortcut(self, f'Ctrl+{place + 1}', lambda place=place: self.tabs.open(self.tabs.line[place])))
        for place, number in enumerate(line):
            shown = self.tabs.pages[number]
            key = self._page_keys[place] if place < len(self._page_keys) else None
            shown.button.setToolTip(shortcut_tip(shown.tip, key.key()) if key else shown.tip)
            if key:
                key.setWhatsThis(shown.title)

    def _add_mac_menu(self):
        if titlebar.IS_MAC:
            from . import macmenu
            self.mac_menu = macmenu.add(self)

    def show_shortcuts(self):
        """F1, or Settings → General: every keyboard shortcut, page by page."""
        keys_window.show(self)

    def _drawer_dragged(self, *_):
        """The line above Activity was dragged: that height is kept for the next start too (``placement``)."""
        self.placement.activity = self.split.sizes()[1]

    def open_drawer(self):
        """Opens Activity (it never closes it)."""
        if not self._drawer_open:
            self.toggle_drawer()

    def show_message_in_activity(self, job=None):
        """The bottom bar's words were clicked: open Activity, on the job they are about if there is one."""
        self.open_drawer()
        item = self.drawer.panel.items.get(job)
        if item is not None:
            self.drawer.tabs.setCurrentWidget(self.drawer.panel)
            self.drawer.tree.setCurrentItem(item)
            self.drawer.tree.scrollToItem(item)

    def _build_page(self, cls):
        """A page built straight inside the page stack when it takes a ``parent``. A page built on its own
        and then moved into the stack had its whole look worked out twice (Qt restyles every control it holds when
        it gets a parent): ~20-30 ms per page on Windows. A page that fails halfway is taken out again, so only the
        error page shows."""
        if 'parent' not in inspect.signature(cls.__init__).parameters:
            return cls(self.ctx)
        only = Qt.FindChildOption.FindDirectChildrenOnly
        before = self.stack.findChildren(QWidget, '', only)
        try:
            return cls(self.ctx, parent=self.stack)
        except Exception:
            for child in self.stack.findChildren(QWidget, '', only):
                if not any(child is old for old in before):
                    child.hide()            # never shown, and gone at the next turn of the event loop
                    child.deleteLater()
            raise

    def show_tool(self, tool_id: str):
        """Switch to a tool's page, or to Settings (``'settings'``)."""
        widget = self.settings_page if tool_id == 'settings' else self.tool_widget(tool_id)
        if widget is not None:
            self.tabs.open(self.stack.indexOf(widget))

    def takes_files(self, target: str) -> bool:
        """Whether files can be sent to this tool: it loaded, or its page is still to be built."""
        return target in self._waiting or hasattr(self.tool_widgets.get(target), 'accept_files')

    def route_files(self, target: str, paths: list, play: bool = False) -> str | None:
        """Hand files to a tool (the Bus's ``receiver``). Returns None when it took them, else the plain reason
        (a busy tool says so; nothing is queued for later). ``play``: a page with ``play_files`` plays them at once."""
        widget = self.tool_widget(target)
        handler = play and getattr(widget, 'play_files', None) or getattr(widget, 'accept_files', None)
        if handler is None:
            self.sink.write(f'No tool “{target}” to receive {len(paths)} item(s).')
            return texts.NO_PAGE_TAKES
        try:
            return handler(paths) or None
        except Exception:
            self.sink.write(applog.without_paths(traceback.format_exc()))
            return texts.FILES_NOT_ADDED

    def taker(self, paths: list, first: str | None = None) -> str | None:
        """The page that gets files: ``first``, else the open one, if it takes this kind of file; else the first in the menu
        that is made for it, or takes it at all. Folders alone go to the open page if it takes any files: it says what it did not find."""
        kinds = {media.kind_of(path) or 'video' for path in paths}      # a folder, or a type nobody knows: tried as video
        takers = [spec for spec in self.bus.tools if spec.accepts and self.takes_files(spec.id)]
        able = [spec.id for spec in sorted((spec for spec in takers if kinds & set(spec.accepts)), key=lambda spec: spec.accepts[0] not in kinds)]
        folders = bool(paths) and all(media.kind_of(path) is None and os.path.isdir(path) for path in paths)
        asked = [spec.id for spec in takers] if folders else able
        return next((page for page in (first, self.current_id()) if page in asked), able[0] if able else None)

    def take_files(self, paths: list, first: str | None = None, play: bool = False, rest: bool = False):
        """Hand files to the page they belong to (``taker``), and say so if it does not take them. ``rest``: see ``Bus.send``."""
        target = self.taker(paths, first)
        refusal = texts.NO_PAGE_TAKES if target is None else self.bus.send(target, paths, play=play, rest=rest)
        if refusal:
            self._say_here(refusal, error=True)

    def _say_here(self, text: str, error: bool = False):
        """Words about what was just done on the open page. They can come a moment before the page changes ("Sent 1 file to Trim"), so
        what counts is the page that is open right after."""
        self.bottom_bar.show_message(text, error)
        self._said_here = None

        def settle():
            if self.bottom_bar.message() == text:
                self._said_here = text, self.stack.currentWidget()
        QTimer.singleShot(0, self, settle)

    def _leave_words(self, shown):
        """Another page opened: what was said about the one before goes. What still matters (a missing program) comes back."""
        said = self._said_here
        if said is None or said[1] is shown:
            return
        self._said_here = None
        if self.bottom_bar.message() == said[0]:                # nothing else was said since
            self.bottom_bar.show_message(self._programs_said or texts.READY, error=bool(self._programs_said), announce=False)

    def open_paths(self, paths: list, more: bool = False):
        """Files the computer asked the app to open ("Open with", a double-click once the app is the default, or
        ``run.pyw file ...``), already in order. ``more``: the rest of the same selection, arriving late.
        The first of them plays at once, unless that is switched off in Settings."""
        self.sink.write(f'Asked to open {len(paths)} item(s)')
        play = not more and self.ctx.settings.get(settings.PLAY_OPENED) is not False
        if play and self._lacking != []:         # programs not looked for yet, or missing: see _play_when_ready
            self._opened = list(paths)
        self.take_files(paths, first=OPENED_FILES_GO_TO, play=play, rest=more)
        if focus.enabled(self.ctx.settings) and not more and not self._not_shown_yet:
            self.bring_forward()

    def open_before_shown(self):
        """The app was started with a file, and ``open_paths`` has it: go on, without mouse and keyboard, until its page has opened it, so
        that the window appears with the picture. A page says how far it is with ``opening_first() -> 'reading', 'opening' or ''``. What takes
        longer (a slow disk) does not hold the window back."""
        asked = getattr(self.stack.currentWidget(), 'opening_first', None)
        begun = time.monotonic()
        while asked is not None and (step := asked()) and time.monotonic() - begun < (READ_FIRST_S if step == 'reading' else OPEN_FIRST_S):
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents, 5)
        self._not_shown_yet = False

    def queue_paths(self, paths: list):
        """Files the computer hands in only to join the Player's queue (docs/contracts/window.md): nothing that plays or is open gives
        way, no page changes and the window stays where it is. The bottom bar says how many were added."""
        self.sink.write(f'Asked to queue {len(paths)} item(s)')
        paths = in_order(paths)
        handler = getattr(self.tool_widget(OPENED_FILES_GO_TO), 'queue_files', None)
        refusal = texts.NO_PAGE_TAKES if handler is None else handler(paths) if paths else None
        if refusal:
            self._say_here(refusal, error=True)

    def come_to(self, page_id: str):
        """Files for this page are on their way (``--to`` on the command line): it is shown at once, in front."""
        if self._has_page(page_id) and QApplication.activeModalWidget() is None:
            self.show_tool(page_id)
        if not self._not_shown_yet and (focus.enabled(self.ctx.settings) or not self.isVisible()):
            self.bring_forward()

    def _restarts_soon(self) -> bool:
        """An update is just being checked for the restart, or the app gets ready to move: the new copy shows the files."""
        page = self._settings_page
        return page is not None and (page.updates.finishing or page.mover.working)

    def _give_now(self, waits: tuple[str, list]):
        if self._closed:                        # they go along: ``carried``
            return
        self._files_wait.remove(waits)
        self.give_to(*waits)

    def carried(self) -> list[str]:
        """The answer to the open question was a restart: files that waited for it go along to the new copy, on its command line."""
        if not self._files_wait:
            return []
        page = self._files_wait[0][0]
        paths = [path for name, waiting in self._files_wait if name == page for path in waiting]
        return [handover.TO, page, *paths] if sum(map(len, paths)) < MOST_CARRIED else []

    def _has_page(self, page_id: str) -> bool:
        return any(spec.id == page_id for spec in self.bus.tools)

    def give_to(self, page_id: str, paths: list):
        """All the files chosen for this page, in order. It takes them as it takes a drop: added to what it has, or with its own question
        about what is not saved yet. What it cannot use, and a page that is not there, is said in one sentence. While a question is open,
        they wait for its answer."""
        if QApplication.activeModalWidget() is not None or self._restarts_soon():
            waits = (page_id, list(paths))
            self._files_wait.append(waits)
            QTimer.singleShot(ANSWER_MS, self, lambda: self._give_now(waits))
            return
        self.sink.write(f'Asked to give {len(paths)} item(s) to {page_id if self._has_page(page_id) else "a page that is not there"}')
        if not self._has_page(page_id):
            self._say_here(texts.NO_SUCH_PAGE, error=True)
            return
        there = [path for path in paths if os.path.exists(path)]
        lost = missing_note([path for path in paths if path not in there])
        refusal = None
        if there:
            play = page_id == OPENED_FILES_GO_TO
            if play and self._lacking != []:
                self._opened = list(there)      # see _play_when_ready
            refusal = self.bus.send(page_id, there, play=play)
        if refusal or lost:
            self._say_here(' '.join(filter(None, (refusal, lost))), error=True)

    # ----- tray -----
    def update_tray(self):
        """Show the tray icon while it is wanted and the desktop has a tray; remove it otherwise."""
        wanted = (bool(self.ctx.settings.get(tray.SETTING)) or self._started_hidden) and tray.available()
        if wanted and self.tray is None:
            self.tray = tray.Tray(self)
        elif not wanted and self.tray is not None:
            self.tray.remove()
            self.tray = None

    def start_hidden(self) -> bool:
        """Start in the tray without showing the window (started at sign-in). False where there is no tray."""
        self._started_hidden = True
        self.update_tray()
        return self.tray is not None

    def hides_on_close(self, spontaneous: bool) -> bool:
        """Apply Close to tray to a title bar close or Alt+F4. Quit still closes the app."""
        return (spontaneous and not self._quitting and self.tray is not None
                and bool(self.ctx.settings.get(tray.SETTING)))

    def close_from_title_bar(self):
        if self.hides_on_close(spontaneous=True):
            self.hide()
        else:
            self.close()

    def close_again(self):
        """A page saved its edits after the close question: go on with what was asked, e.g. a restart, not just closing."""
        (self._again or self.quit_app)()

    def quit_app(self, again=None) -> bool:
        """Quit for real (the tray's Quit): the usual close checks still run, e.g. the question about running jobs.
        False: the user chose to stay (a window hidden in the tray is never visible, so only this answer tells)."""
        self._quitting = True
        self._again = again
        try:
            unsaved = [getattr(widget, 'has_unsaved', None) for widget in self.tool_widgets.values()]
            if self.jobs.at_work() or any(check() for check in unsaved if check is not None):
                self.bring_forward()            # the question must be seen
            return self.close()
        finally:
            self._quitting = False

    def bring_forward(self):
        """Show the window in front (another start of the app, or files opened from Explorer/Finder)."""
        if not self.isVisible():
            self.show()
        if not focus.raise_window(self):            # Windows restores and raises it with its own calls; elsewhere Qt does
            if self.isMinimized():
                self.showNormal()
            self.show()
        self.raise_()
        self.activateWindow()

    def focusNextPrevChild(self, forward: bool) -> bool:    # noqa: N802 (Qt's name)
        """Tab and Shift+Tab: the names at the top, the open page, Activity, the bar at the bottom (app/taborder.py)."""
        if not hasattr(self, 'bottom_bar'):                  # Qt may move the focus while the window is still being built
            return super().focusNextPrevChild(forward)
        if self.tabs.turning:                   # the old page had it, and the stack gives it to the new one: nothing to look for
            return True
        self.tabs.drag.settle()                 # it goes by where the tabs stand
        areas = (self.page_area, self.drawer, self.strip, self.bottom_bar)
        return taborder.move(self, forward, self.title_bar, areas) or super().focusNextPrevChild(forward)

    def toggle_drawer(self):
        """Open or close Activity. Opening moves the keyboard focus into it; closing gives the focus back to
        where it was (the Activity button if that control is gone), so keyboard users never lose their place.
        It slides open and closed (``core.moves``); pressing again half-way turns round from there."""
        opening = not self._drawer_open
        self._drawer_open = opening
        keyboard = self.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange) or QAccessible.isActive()
        if opening and keyboard:                # with the mouse, the focus stays where it is
            self._focus_before_drawer = QApplication.focusWidget() or self.bottom_bar.button
        total, line = sum(self.split.sizes()), self.split.handleWidth()         # (the line between them is shown only with Activity)
        if opening and not self._drawer_sized:  # first opening: as tall as it was dragged last time, else 240 px, or less on a small window
            self._drawer_sized = True
            room = total - line - self.stack.currentWidget().minimumSizeHint().height()         # what the page can spare
            wanted = self.placement.activity or min(ActivityDrawer.HEIGHT, total * 2 // 5)
            self._drawer_height = max(ActivityDrawer.MIN_HEIGHT, min(wanted, room))
        elif not opening:
            self._drawer_height = self.split.sizes()[1]                 # a height the person dragged is kept for next time
        with moves.change(self.middle, self._around_drawer, duration=motion.LONG, front=self.drawer, films=True):
            self.bottom_bar.set_open(opening)
            self.drawer.setVisible(opening)
            if opening:
                self.split.setSizes([total - line - self._drawer_height, self._drawer_height])
        if opening:
            if keyboard:
                self.drawer.focus_content()
            return
        before, self._focus_before_drawer = self._focus_before_drawer, None
        if before is not None:
            usable = shiboken6.isValid(before) and before.isVisible() and before.isEnabled()      # (its page may have closed it)
            (before if usable else self.bottom_bar.button).setFocus(Qt.FocusReason.TabFocusReason)

    def _around_drawer(self) -> list:
        """What moves when Activity opens or closes: the page's parts, and Activity with its line, which waits below the lower edge."""
        split, line = self.split, self.split.handleWidth()
        high = split.sizes()[1] + line if self.drawer.isVisible() else self._drawer_height + line
        top = split.height() - high if self.drawer.isVisible() else split.height()
        return [*moves.parts(self.stack.currentWidget(), deep=True), (self.drawer, QRect(0, top, split.width(), high))]

    # ----- drag and drop -----
    def dragEnterEvent(self, event):    # noqa: N802 (Qt's name)
        """Files and folders only: this app takes nothing from the web, and the mouse shows that at once."""
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            target = self.taker(paths)
            known = any(media.kind_of(path) or os.path.splitext(path)[1].lower() in cues.KINDS or os.path.isdir(path) for path in paths)
            self.bottom_bar.show_held(texts.NO_PAGE_TAKES if target is None else (texts.LET_GO if known else texts.LET_GO_TO_TRY).format(
                page=next(spec.title for spec in self.bus.tools if spec.id == target)), error=target is None)
            self.drop_frame.show_on(target is not None)

    def dragLeaveEvent(self, _event):   # noqa: N802
        self.bottom_bar.show_held('')
        self.drop_frame.show_on(False)

    def dropEvent(self, event):         # noqa: N802
        self.dragLeaveEvent(event)
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.take_files(paths)
            event.acceptProposedAction()

    # ----- misc -----
    def check_programs(self):
        """Say in the bottom bar whether every needed program is found (fast: nothing is started). Also after each
        install that starts or ends. At start-up ``check_programs_in_background`` does the same off this thread."""
        self._show_programs(programs.missing())

    def check_programs_in_background(self):
        """The start-up check: look for the programs on a thread and hand only the answer to the window
        (``programs_checked`` → ``_programs_known``), which then says Ready or Missing, then any settings problem, then
        opens the setup window if ``offer_setup_when_checked`` asked for it."""
        def work():
            try:
                programs.put_back_unfinished(applog.write)  # before looking: an update cut off left it aside
                missing = programs.missing()
            except Exception:                       # never lose the answer: the window then checks itself
                missing = None
            try:
                self.programs_checked.emit(missing)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='check-programs', daemon=True).start()

    def _programs_known(self, missing):
        if missing is None:
            missing = programs.missing()
        first = self._programs_missing is None
        self._programs_missing = list(missing)
        self._show_programs(missing)
        if first:
            self.report_settings_problem()          # after "Ready", so it stays in the bar
        if self._setup_when_checked:
            self._setup_when_checked = False
            self.offer_setup(missing)

    def _play_when_ready(self, missing: list):
        """A file opened while a needed program was missing plays once the setup has brought it."""
        lacked, self._lacking = self._lacking, list(missing)
        if missing:
            return
        opened, self._opened = self._opened, []
        if lacked and opened:
            self.take_files(opened, first=OPENED_FILES_GO_TO, play=True)

    def try_programs(self):
        """A little after a real start (``app.main``): start every program whose file changed since it last
        worked, in the background, so one that is there but does not start is noticed before it is needed. Normally none
        has changed and nothing is started. One that is only slow to answer is asked again at the next start."""
        def work():
            worked, broken = {}, []
            for name in programs.NEEDED:
                if programs.find(name) is None or programs.seen_version(name) is not None:
                    continue
                try:
                    worked[name] = proc.version(name)
                except TooSlow:
                    pass
                except MultitoolError as error:
                    broken.append(name)
                    applog.write(f'{name} does not start: {technical(error)}')
            try:
                self.programs_tried.emit(worked, broken)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='try-programs', daemon=True).start()

    def _programs_started(self, worked: dict, broken: list):
        for name, version in worked.items():
            programs.note_version(name, version)
        installs = self.settings_page.installs
        broken = [name for name in broken if not installs.running(setup_sources.unit_of(name))]
        if not broken:
            return
        installs.set_broken(installs.broken | set(broken))
        self.check_programs()
        # the same window as for a missing program, not while the app sits in the tray
        if self.isVisible() and any(installs.offer(name) for name in broken):
            self.settings_page.open_setup(language_step=False)

    def _show_programs(self, missing):
        # (nothing is known to be broken before that page is there)
        broken = [name for name in programs.NEEDED if self._settings_page is not None and name in self._settings_page.installs.broken]
        bar, said = self.bottom_bar, self._programs_said
        self._programs_said = ''
        if missing or broken:
            self._programs_said = texts.BAR_MISSING if missing else texts.BAR_BROKEN
            bar.show_message(self._programs_said, error=True)
        elif bar.message() in ('', said):           # never in the place of something else that was just said
            bar.show_message(texts.READY, announce=False)
        if self._settings_page is not None:
            self._settings_page.advanced.programs_looked.emit(list(missing))
        self._play_when_ready(missing)

    def report_settings_problem(self):
        """Once after start-up: say plainly if settings.json was damaged or unreadable (core.settings.load), in the
        bottom bar and in the Activity log, which keeps it."""
        problem = self.settings.problem
        if not problem:
            return
        kind, kept, detail = problem
        if kind == 'damaged' and kept is not None:
            text = texts.SETTINGS_DAMAGED.format(name=kept.name)
        elif kind == 'damaged':
            text = texts.SETTINGS_DAMAGED_NOT_KEPT.format(name=self.settings.path.name)
        elif kind == 'values':
            text = texts.SETTINGS_WRONG_VALUES.format(names=detail)
            self.settings.save()                # the file is right again: said once, not at every start
        else:
            text = texts.SETTINGS_UNREADABLE
        self.settings.problem = None
        self.bottom_bar.show_message(text, error=True)
        self.sink.write(f'{text} ({detail})')

    def _settings_failed(self, error):          # on the settings' own thread
        try:
            self.settings_not_saved.emit(str(error))
        except RuntimeError:                    # the window was closed meanwhile
            pass

    def tell_settings_not_saved(self, reason: str):
        """Saving settings.json keeps failing (core.settings.save): said once, until a save works again."""
        self.bottom_bar.show_message(texts.SETTINGS_NOT_SAVED, error=True)
        self.sink.write(f'{texts.SETTINGS_NOT_SAVED} ({reason})')

    # ----- self-update -----
    def show_update_note(self):
        note = self.settings_page.updates.note
        self.bottom_bar.show_note(note, update_texts.NOTE_TIP)

    def show_programs(self):
        """Settings → Advanced, at the programs: the fix for a job that failed because one is missing (its Details)."""
        self.show_tool('settings')
        self.settings_page.show_programs()

    def show_updates(self):
        """Settings → General → Updates (the bottom bar's update note)."""
        self.bring_forward()
        self.show_tool('settings')
        self.settings_page.show_updates()

    def ask_restart_for_update(self):
        from .update.panel import ask_restart
        self.update_question = ask_restart(self, self.settings_page.updates)
        return self.update_question

    def restart_for_update(self):
        """Restart now: start the finishing step (it waits for this copy to close), then close as Quit does (the usual
        questions, e.g. about running jobs, still come). If the window stays open after all, the step is stopped."""
        updates, begun = self.settings_page.updates, time.monotonic()
        try:
            helper = updates.finish(also=self.carried())
        except MultitoolError as error:
            updates.finish_failed(str(error))
            self.show_updates()
            return False
        if not self.quit_app(again=self.restart_for_update):
            updates.abort_finish(helper)
            return False
        if time.monotonic() - begun > HELPER_PATIENCE_S:        # it waits a minute only, and the questions took long
            updates.abort_finish(helper)
            try:
                updates.finish(also=self.carried())
            except MultitoolError as error:                     # everything is closed already: then the app as it was comes back
                self.sink.write(str(error))
                self._start_again()
        self._quit_application()
        return True

    def _tell_of_move(self, kind: str, what):
        from .moving.panel import show
        if kind == 'offer' and not self.isVisible():
            return                              # started in the tray: nobody would see it, and it is said only once
        show(self.strip, self.settings_page.mover, kind, what)

    def restart_for_move(self):
        """A tested copy of the app waits beside its place (``app.moving``): close as Quit does, put it there and start it. This copy only ends once
        that one says that it runs; else it comes back."""
        mover = self.settings_page.mover
        if not self.quit_app(again=self.restart_for_move):
            if self._again is None:             # (else a page saves first, and asks again)
                mover.stay()
            return False
        if not mover.go(also=self.carried()):
            self._start_again()
        self._quit_application()
        return True

    def may_make_way(self) -> bool:
        """A newer copy was started and asks this one to close (``single.Incoming.may_leave``): not while something is being made."""
        return not self.jobs.at_work()

    def make_way(self):
        if self.quit_app(again=self.make_way):
            self._quit_application()

    def other_started(self, program: str):
        """Another copy of the app was started and gave way to this one."""
        if self._settings_page is not None:
            self._settings_page.mover.other_started(program)

    def _quit_application(self):
        QApplication.instance().quit()

    def offer_setup(self, missing: list | None = None):
        """Open the setup window when no language was chosen yet (it starts with the language step) or a needed
        program is missing; ``missing``: the programs already known to be missing (None: look now). Nothing to
        ask = no window."""
        if language.saved(self.settings) is None:
            return self.settings_page.open_setup(language_step=True)
        if missing if missing is not None else programs.missing():
            return self.settings_page.open_setup(language_step=False)
        return None

    def offer_setup_when_checked(self):
        """``app.main`` calls this a moment after the window is shown (never for a start hidden in the tray, or in the
        tests). The language step needs no search; otherwise it waits for the start-up program check's answer instead
        of looking for the programs again on the window's thread. After a move setup goes on where it was."""
        from .moving import mover
        if (said := mover.setup_waits()) is not None:
            self.settings_page.open_setup(goes_on=said)
            return
        if language.saved(self.settings) is None or self._programs_missing is not None:
            self.offer_setup(self._programs_missing)
        else:
            self._setup_when_checked = True

    def ask_language_when_shown(self):
        """A start hidden in the tray never waits for an answer: it uses the computer's language, and the
        setup window's language step opens once the window is first shown, if no language was chosen meanwhile."""
        self._language_when_shown = True

    def hideEvent(self, event):     # noqa: N802 (Qt's name)
        """The window closes or goes to the tray (minimizing comes from the system: ``spontaneous``)."""
        super().hideEvent(event)
        if not event.spontaneous():
            maximized = self.title_bar.was_maximized() if self.isFullScreen() else self.isMaximized()
            try:
                self.placement.save(self._last_tool, maximized)
            except OSError as problem:
                self.sink.write(f'The window\'s place could not be saved: {problem}')

    def showEvent(self, event):     # noqa: N802 (Qt's name)
        super().showEvent(event)
        QTimer.singleShot(SETTLED_MS, self, self.placement.settled)
        if self._language_when_shown:
            self._language_when_shown = False
            QTimer.singleShot(SETUP_AFTER_SHOW_MS, self._offer_language)
        if self._lost_when_shown:
            QTimer.singleShot(SETUP_AFTER_SHOW_MS, lambda: self.tell_lost_files(self._lost_when_shown))

    def _offer_language(self):
        if language.saved(self.settings) is None and self.isVisible():
            return self.settings_page.open_setup(language_step=True)
        return None

    def restart_app(self):
        """Restart now (a new language): close as Quit does (the usual questions still come, e.g. about running
        jobs), then stop taking files from new copies, start a new copy and end this one. If the window stays open
        after all, nothing happens."""
        if not self.quit_app(again=self.restart_app):
            return False
        self._start_again()
        self._quit_application()
        return True

    def _start_again(self):
        if self.listener is not None:
            self.listener.stop_listening()          # else the new copy would hand its start back to this one
        self.settings.flush()                       # it reads them: the new language, say
        try:
            launch.start_new_copy(self.carried())
        except OSError as problem:
            error_box(None, 'Video Multitool', app_texts.RESTART_FAILED.format(reason=problem))

    def sweep_temp_folders(self):
        """Delete temp folders a crash or force-quit left in the output folder and in the system's, then look for a file it left without its
        name (``lostfiles``), in the background (the event loop runs this only once the window is up, so
        start-up stays fast)."""
        root, sink = safety.output_folder(), self.sink

        def write(text):
            try:
                sink.write(text)
            except RuntimeError:         # the window was closed meanwhile
                pass

        def work():
            try:
                guard = safety.current_guard(root)
                config = self.settings.path.parent
                removed = (safety.sweep_dead(config) + guard.sweep_workspaces()
                           + safety.sweep_local(spare=running.in_use(config)))
            except Exception:
                write('Clean-up of old temporary folders failed:\n' + applog.without_paths(traceback.format_exc()))
                return
            if removed:
                write(f'Removed {len(removed)} temporary folder(s) left behind by an earlier crash or '
                      'force-quit')
            try:
                lost = lostfiles.find(guard)
            except Exception:
                write('Looking for files left without their name failed:\n' + applog.without_paths(traceback.format_exc()))
                return
            if lost:
                try:
                    self.files_lost.emit(lost)
                except RuntimeError:     # the window was closed meanwhile
                    pass

        threading.Thread(target=work, name='sweep-temp-folders', daemon=True).start()

    def tell_lost_files(self, lost: list | None):
        """Say which files are not in their place and where both versions are; hidden in the tray, once it is shown."""
        if not self.isVisible():
            self._lost_when_shown = lost
            return None
        self._lost_when_shown = None
        if not lost:
            return None
        self.sink.write(f'{len(lost)} file(s) are not in their place')
        return lostfiles.show(self, lost)

    def nativeEvent(self, kind, message):     # noqa: N802 (Qt's name)
        return titlebar.native_event(self, kind, message)

    def _work_ended(self, job):
        """Work that took a while is done and the user is somewhere else: a silent sign in the taskbar (Mac: the Dock), once, when
        nothing more runs. It takes no focus and makes no sound."""
        if QApplication.activeWindow() is not None:
            self._long_work = False
            return
        if job.ask_before_close and job.state in (DONE, FAILED) and job.worked_s >= LONG_WORK_S:
            self._long_work = True
        if self._long_work and not any(other.ask_before_close for other in self.jobs.active()):
            self._long_work = False
            if self.settings.get(settings.TELL_WHEN_DONE) is not False:
                self.alert()

    def alert(self):
        """Its button in the taskbar blinks and stays lit until the window is looked at; the Mac's Dock icon jumps once."""
        QApplication.alert(self)

    def finish_work(self) -> bool:
        """Closing for good: cancel the jobs and wait until they have ended, so a file that is just being
        replaced is never left between its old and its new version. Not for ever: a job that hangs
        is given up after ``CLOSE_WAIT_S`` (``SWAP_WAIT_S`` while a file is being replaced). False: something still
        runs. Another start of the app opens a copy of its own meanwhile instead of waiting for this one."""
        self.settings.flush(0)              # a new copy may start, and read them, as soon as this one takes no more files
        if self.listener is not None:
            self.listener.stop_listening()
        ended = self.jobs.stop(CLOSE_WAIT_S, SWAP_WAIT_S, safety.swap_running)
        if not self.settings.flush():
            self.sink.write('The last changes to the settings could not be saved.')
        return ended

    def _anyway(self, step, *, otherwise=None):
        """One step of closing. A step that fails is logged and the rest still happens: else the app would stay open with
        its window hidden."""
        try:
            return step()
        except Exception:
            self.sink.write('A step of closing the app failed:\n' + applog.without_paths(traceback.format_exc()))
            return otherwise

    def closeEvent(self, event):
        if self.hides_on_close(event.spontaneous()):
            event.ignore()
            self.hide()
            return
        if not self._quitting:
            self._again = None
        for widget in self.tool_widgets.values():
            check = getattr(widget, 'can_close', None)
            if check and not self._anyway(check, otherwise=True):
                event.ignore()
                return
        active = [job for job in self.jobs.active() if job.ask_before_close]
        if active and not confirm(self, 'Video Multitool',
                                  texts.CLOSE_QUESTION.format(count=len(active))):
            event.ignore()
            return
        self._closed = True
        self.hide()                             # gone for the user at once; what follows may take a moment
        for widget in self.tool_widgets.values():       # e.g. playback stops
            stop = getattr(widget, 'shutdown', None)
            if stop:
                self._anyway(stop)
        tray_icon, self.tray = self.tray, None
        if tray_icon is not None:
            self._anyway(tray_icon.remove)
        self._anyway(self.finish_work)
        event.accept()
        if tray_icon is not None:               # with a tray the app does not end by itself when its window closes
            QApplication.instance().quit()


def install_excepthook(window: MainWindow):
    """Unexpected errors in the window, and in plain background threads, are logged instead of closing the app
    or getting lost."""
    def hook(kind, value, tb):
        window.sink.write(applog.without_paths(''.join(traceback.format_exception(kind, value, tb))))
        window.bottom_bar.show_message(texts.UNEXPECTED_ERROR, error=True)
    sys.excepthook = hook

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        details = applog.without_paths(''.join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
        try:
            window.sink.write(f'Unexpected error in the background ({args.thread.name if args.thread else "?"}):\n{details}')
        except RuntimeError:                    # the window is gone; the log file has it
            pass
    threading.excepthook = thread_hook

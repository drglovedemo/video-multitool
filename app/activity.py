"""Bottom bar (what is happening now), the Activity drawer (every job, any tool) and the technical log."""
from __future__ import annotations

import html
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAccessible, QAccessibleAnnouncementEvent, QColor, QDesktopServices, QGuiApplication, QIcon,
                           QPainter)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QTabWidget, QToolTip, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from core import applog, icons
from core import jobs as jobs_module
from core import motion, moves, theme
from core import texts as core_texts
from core.columns import Columns
from core.details import add_details_action, add_details_key, job_text, show_details
from core.errors import ToolMissing
from core.settings import config_path
from core.widgets import EmptyHint, add_shortcut, button, label, set_role, set_words, show_file, tab_focus

from . import made, window_texts

def _state(state: str) -> str:
    """A job's state as shown (it is kept in English: ``core.jobs.DONE`` and the others)."""
    return core_texts.JOB_STATES.get(state, state)


ACTIVITY_KEYS = 'Ctrl+J'        # opens and closes Activity anywhere in the window (Cmd+J on a Mac)
KEY_WIDTH = 132                 # px: the column with Cancel and Show file
STATE_ICONS = {jobs_module.DONE: ('check', 'text'), jobs_module.FAILED: ('warning', 'warning')}   # a job's state: icon + words


def tell_reader(widget: QWidget, words: str):
    """Have a screen reader say ``words``, without a sound. Never ``QAccessible.Event.Alert`` for this: with it Windows plays its alert
    sound for every message ("Saved 1 file"), on each computer where some program listens as a screen reader does."""
    if QAccessible.isActive():
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, words))


class ActivityPanel(QWidget):
    """Every job from every tool, newest first, with progress and Cancel. Double-click, Enter, ⌘I / Ctrl+I or
    right-click → Details… shows a job's whole message and its log lines (``show_details``)."""
    changed = Signal()              # a job came, went on or ended

    def __init__(self, manager: jobs_module.JobManager, parent=None, open_settings=None):
        super().__init__(parent)
        self.manager = manager
        self.open_settings = open_settings          # offered as the fix when a program is missing
        self.items: dict[jobs_module.Job, QTreeWidgetItem] = {}
        self._states: dict[jobs_module.Job, str] = {}        # as the rows show them
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setAccessibleName(window_texts.JOBS_NAME)
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels([*window_texts.JOBS_COLUMNS, ''])
        self.tree.setUniformRowHeights(True)
        header = self.tree.header()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.columns = Columns(self.tree, [*window_texts.JOBS_COLUMNS, ''], keys=['Job', 'Status', 'Progress', 'Cancel'],
                               key=('activity', 'hidden_columns'), widths={0: 180, 2: 150, 3: KEY_WIDTH}, fixed=(2, 3), fill=1,
                               weights={0: 1, 1: 1.4})
        layout.addWidget(self.tree)
        EmptyHint(self.tree, window_texts.JOBS_EMPTY)
        self.tree.itemDoubleClicked.connect(lambda item, _column: self.show_details(item))
        for keys in ('Return', 'Enter'):            # a WidgetShortcut: Qt on a Mac would start renaming instead
            add_shortcut(self.tree, keys, self.show_details, what=core_texts.DETAILS_KEY).setContext(
                Qt.ShortcutContext.WidgetShortcut)
        add_details_key(self.tree, self.show_details)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        manager.added.connect(self.add)
        manager.removed.connect(self.remove)
        self.retheme = lambda: [self.update_job(job) for job in list(self.items)]    # row colours and signs

    def _moving(self):
        """A job that comes, goes or is over: the rows glide."""
        def who(row: int):
            return id(self.job_at(self.tree.topLevelItem(row)))
        return moves.change(self.tree, lambda: moves.rows_in_sight(self.tree, who), duration=motion.QUICK)

    def add(self, job: jobs_module.Job):
        with self._moving():
            self._add(job)

    def _add(self, job: jobs_module.Job):
        item = QTreeWidgetItem([job.title, _state(job.state), '', ''])
        item.setToolTip(0, window_texts.JOB_TOOLTIP.format(tool=job.tool, title=job.title))
        self.tree.insertTopLevelItem(0, item)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setProperty('role', 'thin')
        bar.setAccessibleName(window_texts.JOB_PROGRESS_NAME.format(title=job.title))
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(4, 0, 12, 0)
        box.addWidget(bar)
        self.tree.setItemWidget(item, 2, holder)
        key = QPushButton(window_texts.JOB_CANCEL)          # Cancel; once it is over: Show file, if there is one
        key.setProperty('role', 'ghost')
        tab_focus(key)
        key.clicked.connect(lambda: self.press(job))
        keep = key.sizePolicy()                 # every row is as high as the first one: a finished job on top, without
        keep.setRetainSizeWhenHidden(True)      # its key, made the rows below too low for theirs
        key.setSizePolicy(keep)
        # In a holder: the list shows every widget placed in a row again each time it lays its rows out, so a key
        # hidden directly came back on finished jobs. The holder is what the list shows; the button inside stays hidden.
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(key)
        box.addStretch()
        self.tree.setItemWidget(item, 3, holder)
        self.items[job] = item
        self._states[job] = job.state
        job.changed.connect(lambda job=job: self._job_changed(job))
        self.update_job(job)

    def _job_changed(self, job: jobs_module.Job):
        if job not in self.items or self._states.get(job) == job.state:      # it only goes on: its figures are there at once
            self.update_job(job)
            return
        self._states[job] = job.state
        with self._moving():
            self.update_job(job)

    def update_job(self, job: jobs_module.Job):
        item = self.items.get(job)
        if item is None:
            return
        state = _state(job.state)
        status = state if job.message in ('', state) else window_texts.JOB_STATUS.format(state=state, message=job.message)
        try:
            item.setText(0, job.title)          # (it may change while it runs)
            item.setText(1, status)
        except RuntimeError:        # the window was closed while the job was still finishing
            self.items.pop(job, None)
            return
        item.setToolTip(1, job.error or status)
        item.setForeground(1, QColor(theme.PALETTE['warning' if job.state == jobs_module.FAILED else 'muted']))
        sign = STATE_ICONS.get(job.state)
        item.setIcon(1, QIcon(icons.line_icon(sign[0], theme.PALETTE[sign[1]], 14)) if sign else QIcon())
        holder = self.tree.itemWidget(item, 2)
        bar = holder.findChild(QProgressBar) if holder else None
        if bar is not None:
            bar.setVisible(job.state != jobs_module.FAILED)     # (its last value says nothing)
            if job.progress is None and job.active:
                bar.setRange(0, 0)          # busy indicator
            else:
                bar.setRange(0, 100)
                bar.setValue(int(job.progress or 0))
        self._show_key(job)
        self.changed.emit()

    def _show_key(self, job: jobs_module.Job):
        key = self.cancel_button(job)
        if key is None:
            return
        show = '' if job.active else self._show_words(job)
        words = show or window_texts.JOB_CANCEL
        name = window_texts.JOB_SHOW_NAME.format(show=show, title=job.title) if show else window_texts.JOB_CANCEL_NAME.format(title=job.title)
        if key.accessibleName() != name:            # only then: a job reports often
            key.setText(words)
            key.setAccessibleName(name)
            key.setToolTip('' if show else window_texts.JOB_CANCEL_TIP.format(title=job.title))
        key.setVisible(job.active or bool(show))

    @staticmethod
    def _show_words(job: jobs_module.Job) -> str:
        """"Show file", when it made one."""
        count = len(made.files(job))
        return '' if not count else window_texts.JOB_SHOW_FILE if count == 1 else window_texts.JOB_SHOW_FILES

    def cancel_button(self, job: jobs_module.Job) -> QPushButton | None:
        """The button on a job's row (inside its holder, see ``add``): Cancel, or Show file when it is over."""
        item = self.items.get(job)
        holder = self.tree.itemWidget(item, 3) if item is not None else None
        return holder.findChild(QPushButton) if holder is not None else None

    def press(self, job: jobs_module.Job):
        if job.active:
            job.cancel()
        else:
            self.show_made(job)

    def show_made(self, job: jobs_module.Job):
        """In Explorer or Finder. Of several files the last one: it is there most surely. One that was moved since is said so."""
        if found := made.files(job):
            show_file(found[-1], self)

    def job_at(self, item: QTreeWidgetItem | None):
        return next((job for job, shown in self.items.items() if shown is item), None) if item else None

    def show_details(self, item: QTreeWidgetItem | None = None):
        """The Details window of a job (the current row when no row is given)."""
        job = self.job_at(item or self.tree.currentItem())
        if job is None:
            return None
        summary, details = job_text(job)
        action = None
        if isinstance(job.problem, ToolMissing) and self.open_settings is not None:
            action = (window_texts.JOB_OPEN_SETTINGS, self.open_settings)
        return show_details(self, window_texts.JOB_DETAILS_TITLE, summary, details, action)

    def _context_menu(self, point):
        item = self.tree.itemAt(point)
        if item is None:
            return
        menu = self.menu_of(item)
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def menu_of(self, item: QTreeWidgetItem) -> QMenu:
        menu, job = QMenu(self), self.job_at(item)
        if job is not None and not job.active and (words := self._show_words(job)):
            menu.addAction(words, lambda: self.show_made(job))
        add_details_action(menu, lambda: self.show_details(item))
        if job is not None and job.waiting:
            menu.addAction(core_texts.JOB_START_NOW, job.start_now)
        return menu

    def remove(self, job: jobs_module.Job):
        with self._moving():
            item = self.items.pop(job, None)
            self._states.pop(job, None)
            if item is not None:
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))

    def clear_finished(self):
        for job in list(self.items):
            if not job.active:
                self.remove(job)
        self.manager.clear_finished()


class LogView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Log')
        self.setAccessibleName(window_texts.LOG_NAME)
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.empty = QLabel(window_texts.LOG_EMPTY, self.viewport())         # as an empty list says it
        self.empty.setProperty('role', 'empty')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.empty.setGeometry(self.viewport().rect().adjusted(40, 0, -40, 0))

    def append_line(self, text: str):
        self.empty.setVisible(False)
        self.appendPlainText(f'{datetime.now():%H:%M:%S}  {text}')


class ActivityDrawer(QFrame):
    """Opens above the bottom bar: the job list and the technical log. Its height can be dragged (it shares the window
    with the page through a splitter); it opens at ``HEIGHT``, or less on a small window."""
    HEIGHT = 240
    MIN_HEIGHT = 120

    def __init__(self, manager: jobs_module.JobManager, log_view: LogView, parent=None, open_settings=None):
        super().__init__(parent)
        self.setObjectName('Drawer')
        self.setMinimumHeight(self.MIN_HEIGHT)       # drag the line above it to make it taller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        self.panel = ActivityPanel(manager, open_settings=open_settings)
        self.tabs = tabs = QTabWidget()
        tabs.setAccessibleName(window_texts.ACTIVITY)
        tabs.setDocumentMode(True)
        tabs.tabBar().setDrawBase(False)            # no loose line above the tabs (it showed in the dark)
        tabs.addTab(self.panel, window_texts.TAB_JOBS)
        tabs.addTab(log_view, window_texts.TAB_LOG)
        corner = QWidget()
        corner_box = QHBoxLayout(corner)
        corner_box.setContentsMargins(0, 0, 0, 4)
        cancel_all = self.cancel_all = button(window_texts.CANCEL_ALL, manager.cancel_work, 'ghost', icon='close')
        cancel_all.setAccessibleName(window_texts.CANCEL_ALL_NAME)
        self.panel.changed.connect(lambda: cancel_all.setEnabled(bool(manager.at_work())))
        cancel_all.setEnabled(bool(manager.at_work()))
        clear = button(window_texts.CLEAR_FINISHED, self.panel.clear_finished, 'ghost', icon='clear')
        clear.setAccessibleName(window_texts.CLEAR_FINISHED_NAME)
        # The log's own two, only while the log is shown
        self.log_view = log_view
        self.copy_log = button(window_texts.LOG_COPY, self.copy_the_log, 'ghost', window_texts.LOG_COPY_TIP, icon='copy')
        self.copy_log.setAccessibleName(window_texts.LOG_COPY_NAME)
        self.open_log = button(window_texts.LOG_OPEN, self.open_the_log, 'ghost',
                               window_texts.LOG_OPEN_TIP.format(path=config_path().with_name(applog.LOG)), icon='open_window')
        self.open_log.setAccessibleName(window_texts.LOG_OPEN_NAME)
        for key in (self.copy_log, self.open_log):
            corner_box.addWidget(key)
            key.setVisible(False)
        corner_box.addWidget(cancel_all)
        corner_box.addWidget(clear)
        tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        self._shown_tab = 0
        tabs.currentChanged.connect(self._tab_changed)
        layout.addWidget(tabs)
        # Backwards-compatible names
        self.tree = self.panel.tree

    def _tab_changed(self, index: int):
        """The one goes over into the other, as pages do. Qt has switched already: for the picture of how it was it goes back once."""
        before, self._shown_tab = self._shown_tab, index
        if motion.enabled() and self.tabs.isVisible():
            self._show_tab(before)
        with moves.change(self.tabs, duration=motion.PAGE, pressed=True):
            self._show_tab(index)

    def _show_tab(self, index: int):
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(index)
        self.tabs.blockSignals(False)
        for key in (self.copy_log, self.open_log):
            key.setVisible(self.tabs.widget(index) is self.log_view)

    def copy_the_log(self):
        QGuiApplication.clipboard().setText(self.log_view.toPlainText())
        self.copy_log.setText(window_texts.LOG_COPIED)
        QTimer.singleShot(2000, self.copy_log, lambda: self.copy_log.setText(window_texts.LOG_COPY))

    def open_the_log(self):
        path = applog.file()
        if path is None:
            self.log_view.append_line(window_texts.LOG_NO_FILE)
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            show_file(path, self)               # nothing opens .log files here: show where it is

    def focus_content(self):
        """Put the keyboard focus on what the open tab shows (the job list or the log)."""
        shown = self.tabs.currentWidget()
        (self.tree if shown is self.panel else shown).setFocus(Qt.FocusReason.TabFocusReason)


WORDS_ROOM = 150        # px the words keep while there is something else that can give way
PROGRESS = 80           # px: the line that fills while something works


class StatusText(QLabel):
    """The bar's words on one line: too long for the room, they end in "…" and the tooltip has all of them.
    ``text()`` and screen readers always give the whole message; only what is painted is shortened. A click opens
    Activity; a right-click offers Copy."""
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def is_cut(self) -> bool:
        return self.fontMetrics().horizontalAdvance(self._line()) > self.contentsRect().width()

    def _line(self) -> str:
        return ' '.join(self.text().split())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self._line(), Qt.TextElideMode.ElideRight, self.contentsRect().width())

    def tip(self) -> str:
        """The whole message when it is cut off (as rich text, so a long one wraps), and what a click does."""
        whole = f'<p>{html.escape(self.text())}</p>' if self.is_cut() else ''
        return f'{whole}<p>{html.escape(window_texts.MESSAGE_TIP)}</p>'

    def paintEvent(self, _event):                   # noqa: N802 (Qt's name)
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(Qt.AlignmentFlag.AlignLeft
                                  | Qt.AlignmentFlag.AlignVCenter), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:     # made when asked for: the words change with every progress report
            if self.text():
                QToolTip.showText(event.globalPos(), self.tip(), self)
            return True
        return super().event(event)

    def mouseReleaseEvent(self, event):             # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def contextMenuEvent(self, event):              # noqa: N802
        if not self.text():
            return
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction(window_texts.COPY_MESSAGE, lambda text=self.text(): QGuiApplication.clipboard().setText(text))
        menu.popup(event.globalPos())


class BottomBar(QFrame):
    """The line at the bottom: what is happening (or the last message), where results are saved, a note about an update,
    and Activity. A problem has its sign and the amber words. ``message_clicked``: the words were clicked; it carries the job
    they are about, or None. ``change_output``: "Change…" was pressed. Quiet jobs (``core.jobs``) are never spoken of here."""
    toggle = Signal()
    note_clicked = Signal()
    change_output = Signal()
    message_clicked = Signal(object)

    def __init__(self, manager: jobs_module.JobManager, parent=None):
        super().__init__(parent)
        self.setObjectName('BottomBar')
        self.setFixedHeight(theme.FOOTER)
        self.manager = manager
        self.job = None                     # the job the words are about
        self._message, self._error, self._message_after = '', False, None
        self._message_serial = 0            # counts show_message calls, so the same words twice are read out twice
        self._announced = None
        self._held, self._held_error = '', False    # said while files are held over the window
        self._seen = None                   # what the words are about: something else comes softly, news of the same at once
        self._page_line = ''                # the open page's own line while it works ("2 of 5, about 3 min left")
        self._note, self._output, self._opened = '', '', False
        self._folder, self._elsewhere = '', ''      # the output folder; where the open page saves when it is not there
        layout = QHBoxLayout(self)
        layout.setContentsMargins(theme.SIDE, 0, theme.SIDE - 9, 0)
        layout.setSpacing(theme.GAP)
        self.said = QWidget()                   # the sign or the progress, and the words
        said = QHBoxLayout(self.said)
        said.setContentsMargins(0, 0, 0, 0)
        said.setSpacing(theme.GAP)
        self.sign = QLabel()                    # before a problem's words
        theme.bind(self.sign, lambda: self.sign.setPixmap(icons.line_icon('warning', theme.PALETTE['warning'], 16)))
        self.sign.setFixedSize(16, 16)
        said.addWidget(self.sign)
        self.sign.setVisible(False)             # only once it is in the bar: before, it would be a window of its own
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setProperty('role', 'thin')
        self.progress.setFixedWidth(PROGRESS)
        self.progress.setAccessibleName(window_texts.JOBS_COLUMNS[2])
        said.addWidget(self.progress)
        self.progress.setVisible(False)
        self.text = StatusText()
        self.text.clicked.connect(lambda: self.message_clicked.emit(self.job))
        # The words give way first when the window is narrow; they never push the buttons off.
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.text.setMinimumWidth(60)
        said.addWidget(self.text, 1)
        layout.addWidget(self.said, 1)
        self.note = button('', self.note_clicked.emit, icon='install')       # "Update available: 0.2.0" until dealt with
        layout.addWidget(self.note)
        self.note.setVisible(False)
        layout.addSpacing(10)
        self.output = label('', 'dim')
        self.output.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(self.output)
        self.change = button(window_texts.CHANGE, self.change_output.emit, tip=window_texts.CHANGE_TIP)
        self.change.setAccessibleName(window_texts.CHANGE_TIP)
        layout.addWidget(self.change)
        layout.addSpacing(4)
        self.button = button(window_texts.ACTIVITY, self.toggle.emit, tip=window_texts.ACTIVITY_TIP)
        layout.addWidget(self.button)
        manager.added.connect(self._watch)

    # ----- the parts at the right -----
    def show_output(self, folder: str):
        """"Save to Videos/Video Multitool": the last two parts of the output folder; its tooltip has all of it."""
        self._folder = folder
        self.show_elsewhere(self._elsewhere)

    def show_elsewhere(self, words: str):
        """Where the open page saves when it is not the output folder (``bus.saves``); '' shows the output folder again."""
        said, self._elsewhere = self._output, words
        self._output = words or window_texts.SAVE_TO.format(folder='/'.join(Path(self._folder).parts[-2:]).replace('\\', ''))
        self.output.setToolTip('' if words else self._folder)
        with self._moving(self._output != said):
            self.change.setVisible(not words)           # it changes the output folder, which this page does not use now
            self._make_room()

    def show_note(self, text: str, tip: str = ''):
        """The note button ('' hides it); pressing it emits ``note_clicked``."""
        said, self._note = self._note, text
        self.note.setToolTip(tip)
        self.note.setAccessibleName(text)
        with self._moving(text != said):
            self.note.setVisible(bool(text))
            self._make_room()

    def _moving(self, really: bool):
        """Other words go over into one another, and what stands beside them glides. Not for the figures of a job that goes on."""
        if not really:
            return nullcontext()
        return moves.change(self, (self.note, self.output, self.change, self.button), duration=motion.MENU, pressed=True, ground='raised')

    def _make_room(self):
        """In a narrow window the folder's words go first (its button's tooltip has them), then the note keeps only its icon."""
        self.output.setText(self._output)
        self.change.setText(window_texts.CHANGE)
        set_words(self.note, self._note)
        change = 0 if self._elsewhere else self.change.sizeHint().width()
        taken = (self.button.sizeHint().width() + change + WORDS_ROOM + 2 * theme.SIDE
                 + 8 * self.layout().spacing())
        room = self.width() - taken - (self.note.sizeHint().width() if self._note else 0)
        if self.output.sizeHint().width() > room:
            self.output.setText('')
            self.change.setText(window_texts.SAVE_TO_SHORT)
        if room < 0:
            set_words(self.note, '')

    def resizeEvent(self, event):                   # noqa: N802
        super().resizeEvent(event)
        self._make_room()

    def set_open(self, opened: bool):
        """The button is lit while Activity is open; a screen reader says so instead."""
        self._opened = opened
        self.button.setText(self._button_text())
        if self.button.property('open') != opened:
            self.button.setProperty('open', opened)
            self.button.style().unpolish(self.button)
            self.button.style().polish(self.button)
        self.button.setAccessibleName(self._button_text().replace(' · ', ', ')
                                      + (window_texts.ACTIVITY_SHOWN if opened else window_texts.ACTIVITY_HIDDEN))

    def _button_text(self) -> str:
        active = self.manager.at_work()
        running = sum(job.state == jobs_module.RUNNING for job in active)
        if 0 < running < len(active):
            return window_texts.ACTIVITY_BOTH.format(running=running, count=len(active))
        if active:
            return (window_texts.ACTIVITY_RUNNING if running else window_texts.ACTIVITY_WAITING).format(count=len(active))
        return window_texts.ACTIVITY

    # ----- the words at the left -----
    def _watch(self, job):
        job.changed.connect(self.refresh)
        self.refresh()

    def _last_finished(self):
        finished = [job for job in self.manager.jobs if not job.active and not job.quiet]
        return finished[-1] if finished else None

    def show_message(self, text: str, error: bool = False, announce: bool = True):
        """``announce=False``: words that are no news ("Ready"), so a screen reader is not interrupted."""
        self._message, self._error = text, error
        self._message_serial += 1
        if announce:
            self._message_after = self._last_finished()     # newer jobs replace this message
        else:                                               # no news: never in the place of what a job said
            self._announced = ('message', self._message_serial)
        self.refresh()

    def message(self) -> str:
        """The last words of ``show_message``, also while a job's words stand in their place."""
        return self._message

    def show_page_line(self, text: str):
        """What the open page says about its own work; '' when it has nothing to say."""
        self._page_line = text
        self.refresh()

    def show_held(self, text: str, error: bool = False):
        """What letting go of the files that are held over the window would do; '' when they are gone. Before everything else."""
        self._held, self._held_error = text, error
        self.refresh()

    def refresh(self):
        active = self.manager.at_work()
        role, key, about, percent = None, None, None, None
        if active:
            job = next((j for j in reversed(active) if j.state == jobs_module.RUNNING), active[-1])   # not one that waits
            self.job = job
            text, about = self._page_line or self._job_line(job), ('at work', id(job))
            if job.ask_before_close and job.state == jobs_module.RUNNING and job.progress:         # (not for a short look at a file)
                percent = int(job.progress)
        else:
            last = self._last_finished()
            if last is self._message_after:
                last = None
            self.job = last if last is not None and (last.state == jobs_module.FAILED or last.message) else None
            if last is not None and last.state == jobs_module.FAILED:
                text = window_texts.JOB_FAILED_LINE.format(title=last.title, message=last.message)
                role, key = 'error', ('job', id(last))
            elif last is not None and last.state == jobs_module.DONE and last.message:
                text, key = last.message, ('job', id(last))
            else:
                text, key = self._message, ('message', self._message_serial)
                role = 'error' if self._error else None
        if self._held:
            text, role, key, about, percent = self._held, 'error' if self._held_error else None, None, ('held', self._held), None
        seen = about or key, percent is not None
        other = seen != self._seen and self.text.text() != text
        self._seen = seen
        with self._moving(other or self.button.text() != self._button_text()):
            self._say(text, role, percent)
            self.set_open(self._opened)
        if key is not None:
            self._announce(key)

    def _say(self, text: str, role: str | None, percent: int | None):
        self.text.setText(text)
        if self.text.property('role') != role:          # only then: a job reports often, and restyling costs time
            set_role(self.text, role)
        self.sign.setVisible(role == 'error' and bool(text))
        if percent is not None:
            self.progress.setValue(percent)
        self.progress.setVisible(percent is not None)

    @staticmethod
    def _job_line(job) -> str:
        line = window_texts.JOB_RUNNING_LINE.format(title=job.title, message=job.message) if job.message else job.title
        return line if job.progress is None or job.state != jobs_module.RUNNING else f'{line} · {int(job.progress)}%'

    def _announce(self, key):
        """Tell a screen reader about a finished job or a new message, once. Progress is never read out."""
        if key != self._announced and self.text.text():
            self._announced = key
            tell_reader(self.text, self.text.text())

    def currentMessage(self) -> str:     # noqa: N802 (as QStatusBar's)
        return self.text.text()

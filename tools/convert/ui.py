"""The Convert page: a command line, the list of videos, and what joins the two."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QMenu, QScrollArea, QVBoxLayout, QWidget

from core import encode, media, motion, moves, parallel, safety, sendto, theme, words
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.jobs import FAILED
from core.widgets import button, label, page, show_file

from . import logic, rows, texts
from .options import CommandLine

AT_ONCE = 4             # files read at the same time when they are added
TOLD_EVERY = 500        # ms between two updates of the bottom bar's line


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    found = Signal(list)                    # paths, in order
    read = Signal(object, object)           # path, Clip or MultitoolError
    began = Signal(int)
    moved = Signal(int, float, object)
    ended = Signal(int, object)


class _Teller:
    """logic.Queue's ``tell``: plain calls turned into signals."""

    def __init__(self, told: _Told):
        self.began, self.moved, self.ended = told.began.emit, told.moved.emit, told.ended.emit


class ConvertPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.rows: dict[int, rows.Row] = {}
        self._next_key = 1
        self.queue: logic.Queue | None = None
        self.job = None
        self._reading = 0                   # jobs that read added files
        self.told = _Told(self)
        self.told.found.connect(self._add_rows)
        self.told.read.connect(self._read)
        self.told.began.connect(self._began)
        self.told.moved.connect(self._moved)
        self.told.ended.connect(self._ended)
        self.command = CommandLine(logic.usable(ctx.settings.section('convert', logic.DEFAULTS)))
        self.command.changed.connect(self._remember)
        self.command.pressed.connect(self.press)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.command)
        layout.addWidget(self._tools())
        layout.addWidget(self._drop_area(), 1)
        layout.addWidget(self._list(), 1)
        self.line_timer = QTimer(self)
        self.line_timer.setInterval(TOLD_EVERY)
        self.line_timer.timeout.connect(self._tell_line)
        self._refresh()

    # ----- the parts -----
    def _tools(self) -> QWidget:
        self.tools = QWidget()
        line = QHBoxLayout(self.tools)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE - 9, 4)
        line.setSpacing(0)
        self.count = label('', 'dim')
        self.beside = label(texts.BESIDE_ON, 'dim')         # also seen while the options are folded in
        self.clear = button(texts.CLEAR, self.clear_list, tip=texts.CLEAR_TIP)
        line.addWidget(self.count)
        line.addSpacing(18)
        line.addWidget(self.beside)
        line.addStretch(1)
        line.addWidget(button(texts.ADD_FILES, self.choose_files))
        line.addWidget(button(texts.ADD_FOLDER, self.choose_folder))
        line.addWidget(self.clear)
        return self.tools

    def _drop_area(self) -> QWidget:
        """Nothing in the list: the whole area takes the drop."""
        self.empty = QWidget()
        around = QVBoxLayout(self.empty)
        around.setContentsMargins(theme.SIDE, 8, theme.SIDE, theme.SIDE)
        area = QFrame()
        area.setProperty('role', 'drop')
        line = QHBoxLayout()
        line.setContentsMargins(28, 26, 28, 0)
        line.setSpacing(8)
        line.addWidget(label(texts.DROP_HERE, 'big_title'))
        line.addSpacing(16)
        line.addWidget(button(texts.CHOOSE_FILES, self.choose_files, 'line'))
        line.addWidget(button(texts.CHOOSE_FOLDER, self.choose_folder, 'line'))
        line.addStretch(1)
        inside = QVBoxLayout(area)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addLayout(line)
        inside.addStretch(1)
        around.addWidget(area)
        return self.empty

    def _list(self) -> QWidget:
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inside = QWidget()
        self.column = QVBoxLayout(inside)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.column.addStretch(1)
        self.scroll.setWidget(inside)
        return self.scroll

    # ----- adding videos -----
    def choose_files(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        chosen, _ = QFileDialog.getOpenFileNames(self, texts.CHOOSE_TITLE, '',
                                                 f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(chosen)

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, texts.CHOOSE_FOLDER_TITLE)
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> None:
        """Files and folders for the list; also while it works. They are looked at in the background."""
        listed, mine = {row.path for row in self.rows.values()}, []

        def read(job):
            found, _skipped = media.collect(paths)
            fresh = [path for path in found if path not in listed]
            mine.extend(fresh)
            self.told.found.emit(fresh)

            def one(_number, path):
                job.token.check()
                try:
                    clip = media.read(path, cancel=job.token)
                    if clip.video is None:
                        raise MediaError(texts.SOUND_ONLY)
                    self.told.read.emit(path, clip)
                except Cancelled:
                    raise
                except MultitoolError as error:
                    self.told.read.emit(path, error)
                except OSError as error:
                    self.told.read.emit(path, any_file_problem(error))
            parallel.run_all(one, fresh, workers=AT_ONCE, cancel=job.token)
            return len(fresh), len(found) - len(fresh), len(_skipped)
        self._reading += 1
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=lambda result: self._all_read(result, mine),
                             ask_before_close=False)

    def _moving(self, whole: bool):
        """The rows glide to their places; when the list begins or ends, the page goes over from the one picture to the other."""
        return moves.change(self if whole else self.scroll, () if whole else self.rows.values)

    def _add_rows(self, paths: list):
        with self._moving(whole=not self.rows):
            self._put_in(paths)

    def _put_in(self, paths: list):
        for path in paths:
            row = rows.Row(self._next_key, path)
            row.action.connect(self._act)
            row.off.connect(self.take_off)
            row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            row.customContextMenuRequested.connect(lambda spot, row=row: self._menu(row, spot))
            self.rows[self._next_key] = row
            self._next_key += 1
            self.column.insertWidget(self.column.count() - 1, row)
        self._refresh()

    def _read(self, path, outcome):
        for row in self.rows.values():
            if row.path == path and row.state == rows.READING:
                if isinstance(outcome, Exception):
                    row.fail(outcome)
                else:
                    row.set_clip(outcome)
                    if self.working() and self.queue.add(row.key, row.clip):     # it joins the queue
                        row.made_with = self.queue.settings, self.queue.beside
                        row.set_state(rows.WAITING)
                break
        self._refresh()

    def _all_read(self, result, paths):
        self._reading -= 1
        for row in list(self.rows.values()):            # stopped before their turn: off the list, so they can be added again
            if result is None and row.state == rows.READING and row.path in paths:
                self.take_off(row)
        if result is not None:
            added, already, skipped = result
            if not added:
                from core.bus import intake_note
                self.ctx.bus.message.emit(intake_note(added, already, skipped))
        self._refresh()

    # ----- the list -----
    def take_off(self, row):
        with self._moving(whole=len(self.rows) < 2):
            self._take_out(row)

    def _take_out(self, row):
        if self.queue is not None:
            self.queue.take_out(row.key)
        self.rows.pop(row.key, None)
        row.release()
        self.column.removeWidget(row)
        row.hide()
        row.deleteLater()
        self._refresh()

    def clear_list(self):
        if not self.rows:
            return
        with self._moving(whole=True):
            for row in list(self.rows.values()):
                self._take_out(row)

    def _act(self, row):
        """The button in a row's line."""
        if row.state == rows.DONE:
            show_file(row.made.path, self)
        elif row.needs_file():
            kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
            chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, str(row.path.parent),
                                                    f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
            if chosen:
                self.take_off(row)
                self.accept_files([chosen])
        else:
            self.start([row])

    def _menu(self, row, spot):
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        if row.state == rows.DONE:
            menu.addAction(texts.SHOW_FILE, lambda: show_file(row.made.path, self))
        menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(row.path, self))
        path = row.made.path if row.state == rows.DONE else row.path
        sendto.add_send_menu(menu, self.ctx.bus, 'convert', lambda target: self._send(target, path))
        menu.addSeparator()
        menu.addAction(texts.TAKE_OFF_WORKING if row.state == rows.WORKING else texts.TAKE_OFF, lambda: self.take_off(row))
        menu.popup(row.mapToGlobal(spot))
        return menu

    def _send(self, target, path):
        self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, target, [path]))

    # ----- converting -----
    def working(self) -> bool:
        return self.job is not None and self.job.active

    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        elif self.command.ready():
            made_so = logic.settings_of(self.command.choice), self.command.choice['beside']
            readable = [row for row in self.rows.values() if row.clip is not None]
            # what is done exactly like this stays; everything else, and all of it when nothing else is left, is made
            todo = [row for row in readable if not (row.state == rows.DONE and row.made_with == made_so)]
            self.start(todo or readable)

    def start(self, chosen: list):
        """Convert these rows with the choices made now, or add them to the queue that is running."""
        chosen = [row for row in chosen if row.clip is not None and row.key in self.rows]
        if not chosen:
            return
        if self.queue is not None and not self.working():       # the last one has ended this moment and is still being cleared
            QTimer.singleShot(20, self, lambda: self.start(chosen))
            return
        if not self.working():
            settings = logic.settings_of(self.command.choice)
            self.queue = logic.Queue(settings, 'Converted', _Teller(self.told), self.command.choice['beside'])
        waiting = [row for row in chosen if self.queue.add(row.key, row.clip)]
        with moves.change(self.scroll, self.rows.values, duration=motion.QUICK):
            for row in waiting:
                row.made_with = self.queue.settings, self.queue.beside
                row.set_state(rows.WAITING)
        if not self.working():
            queue, root = self.queue, safety.output_folder()
            self.job = self.ctx.jobs.submit(texts.JOB_CONVERT.format(count=len(waiting)), texts.TITLE,
                                            lambda job: queue.run(job, self.ctx.guard(root)), on_done=lambda _result: self._over())
            self.line_timer.start()
            self._tell_line()
        self._refresh()

    def _began(self, key):
        if (row := self.rows.get(key)) is not None:
            row.set_state(rows.WORKING)

    def _moved(self, key, percent, left):
        row = self.rows.get(key)
        if row is not None and row.state == rows.WORKING:
            row.moved(percent, left)

    def _ended(self, key, outcome):
        if (row := self.rows.get(key)) is None:
            return
        if isinstance(outcome, encode.Made):
            row.set_state(rows.DONE, percent=100.0, made=outcome)
        elif isinstance(outcome, Cancelled):
            row.set_state(rows.STOPPED)
        else:
            row.fail(outcome)
        self._refresh()

    def _over(self):
        """The job ended: done, stopped, or failed as a whole."""
        self.line_timer.stop()
        self.ctx.bus.status.emit('convert', '')
        left = [row for row in self.rows.values() if row.state in (rows.WAITING, rows.WORKING)]
        stopped, failed = self.job.token.cancelled, self.job.state == FAILED
        self.queue = None
        for row in left:
            if stopped:
                row.set_state(rows.STOPPED)
            elif failed:
                row.fail(self.job.problem or MultitoolError(self.job.error))
        if left and not stopped and not failed:             # they came in the very moment the queue ended
            self.start(left)
        self._refresh()

    def _tell_line(self):
        if self.working() and self.queue is not None:
            self.ctx.bus.status.emit('convert', self.queue.line())

    # ----- the page as a whole -----
    def _remember(self):
        self.ctx.settings.update_section('convert', **self.command.choice)
        self._refresh()

    def _refresh(self):
        filled = bool(self.rows)
        self.tools.setVisible(filled)
        self.scroll.setVisible(filled)
        self.empty.setVisible(not filled)
        clips = [row.clip for row in self.rows.values() if row.clip is not None]
        self.count.setText(texts.COUNT.format(count=len(self.rows), size=words.size(sum(clip.size for clip in clips))))
        working = self.working()
        # while it works: where these go, not what was chosen since for the next ones
        beside = self.queue.beside if working and self.queue is not None else self.command.choice['beside']
        moves.show(self.beside, beside)
        self.ctx.bus.saves.emit('convert', texts.BESIDE if beside else '')
        self.command.show_working(working, working and self.job.token.cancelled, able=bool(clips))

    def shown(self):
        self.command.ask_engine()

    def shutdown(self):
        for row in self.rows.values():
            row.release()

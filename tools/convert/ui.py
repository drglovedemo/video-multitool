"""The Convert page: a command line, the list of videos, and what joins the two."""
from __future__ import annotations

import os
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QMenu, QScrollArea, QVBoxLayout, QWidget

from core import encode, media, motion, moves, parallel, safety, sendto, theme, words
from core.bus import intake_note, missing_note
from core.details import add_details_action, add_details_key
from core.emptypage import EmptyPage
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.jobs import FAILED
from core.result import add_result_actions
from core.shortlabel import ShortLabel
from core.widgets import add_shortcut, button, label, page, show_file

from . import leftover, logic, rows, texts
from .options import CommandLine

SHORT = 20              # rows; a list up to here is brought up to date at once
AT_ONCE = 4             # files read at the same time when they are added
TURN = 0.006            # s the window's thread works on a long list before the mouse and the keys have their turn (drawing comes on top)
NOTED_AFTER = 300       # ms after a change to the queue until it is written down for the case of a crash
TOLD_EVERY = 500        # ms between two updates of the bottom bar's line


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    found = Signal(list)                    # (path, the folders it lay in), in order
    read = Signal(object, object)           # path, Clip or MultitoolError
    began = Signal(int)
    moved = Signal(int, float, object)
    ended = Signal(int, object)


class _Teller:
    """logic.Queue's ``tell``: plain calls turned into signals. What is over is also crossed off the ``notes``."""

    def __init__(self, told: _Told, notes: leftover.Notes):
        self.began, self.moved, self._told, self._notes = told.began.emit, told.moved.emit, told, notes

    def ended(self, key: int, outcome):
        self._notes.done(key)
        self._told.ended.emit(key, outcome)


class ConvertPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.rows: dict[int, rows.Row] = {}
        self._next_key = 1
        self.queue: logic.Queue | None = None
        self.job = None
        self.notes: leftover.Notes | None = None        # of the queue at work
        self.before = leftover.found()
        self._reading = 0                   # jobs that read added files
        self._coming: list = []             # (path, folders) that will get a row, a few at a time (``_put_more``)
        self._early: dict = {}              # path -> what was read of it before its row was there
        self._unseen: list[rows.Row] = []   # rows that are to say what will become of them (``_foresee_more``)
        self._by_path: dict = {}
        self.told = _Told(self)
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.began.connect(self._began)
        self.told.moved.connect(self._moved)
        self.told.ended.connect(self._ended)
        self.command = CommandLine(logic.usable(ctx.settings.section('convert', logic.DEFAULTS)))
        self.command.changed.connect(self._remember)
        self.command.pressed.connect(self.press)
        self.command.knows.connect(self._foresee)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.command)
        layout.addWidget(self._offer())
        layout.addWidget(self._tools())
        layout.addWidget(self._drop_area(), 1)
        layout.addWidget(self._list(), 1)
        self.line_timer = QTimer(self)
        self.line_timer.setInterval(TOLD_EVERY)
        self.line_timer.timeout.connect(self._tell_line)
        self.put_timer, self.foresee_timer, self.count_timer = QTimer(self), QTimer(self), QTimer(self, singleShot=True, interval=100)
        self.put_timer.timeout.connect(self._put_more)
        self.foresee_timer.timeout.connect(self._foresee_more)
        self.count_timer.timeout.connect(self._refresh)
        self.note_timer = QTimer(self, singleShot=True, interval=NOTED_AFTER)
        self.note_timer.timeout.connect(self._note)
        add_shortcut(self, 'Ctrl+O', self.choose_files, shown_on=self.add_files)
        add_shortcut(self, 'Ctrl+S', self._start_key, what=texts.CONVERT)
        remove = add_shortcut(self.scroll, 'Delete', self._take_off_focused, what=texts.REMOVE_KEY)
        remove.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        add_details_key(self.scroll, self._details_of_focused)
        self._refresh()

    # ----- the parts -----
    def _offer(self) -> QWidget:
        """After a crash: what was not finished then. It is only offered; nothing starts by itself."""
        self.offer = QWidget()
        line = QHBoxLayout(self.offer)
        line.setContentsMargins(theme.SIDE, 4, theme.SIDE - 9, 8)
        line.setSpacing(8)
        count, total = (len(self.before.files), self.before.total) if self.before else (0, 0)
        self.offer_words = label((texts.LEFT_SOME if count < total else texts.LEFT_ALL).format(count=count, total=total))
        line.addWidget(self.offer_words)
        line.addSpacing(8)
        self.put_back = button(texts.PUT_BACK.format(count=count), lambda: self._answer(True), 'outlined', texts.PUT_BACK_TIP)
        self.forget = button(texts.FORGET, lambda: self._answer(False))
        line.addWidget(self.put_back)
        line.addWidget(self.forget)
        line.addStretch(1)
        return self.offer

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
        self.turn = ShortLabel('dim', Qt.TextElideMode.ElideRight)      # what it waits for: one video is made at a time in the app
        self.turn.setVisible(False)
        line.addWidget(self.turn)
        line.addStretch(1)
        self.add_files = button(texts.ADD_FILES, self.choose_files)
        line.addWidget(self.add_files)
        line.addWidget(button(texts.ADD_FOLDER, self.choose_folder))
        line.addWidget(self.clear)
        return self.tools

    def _drop_area(self) -> QWidget:
        """Nothing in the list: the whole area takes the drop."""
        self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILES, self.choose_files),
                                                                    (texts.CHOOSE_FOLDER, self.choose_folder)], under_keys=True)
        self.first = self.empty.buttons[0]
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

    def _answer(self, wanted: bool):
        """To the offer. The question does not come again, whatever the answer is."""
        before, self.before = self.before, None
        before.forget()
        with moves.change(self):
            self._refresh()
        if wanted:
            self.command.use(before.choice)
            self.accept_files(before.files, before.folders)

    def accept_files(self, paths, folders: dict | None = None) -> None:
        """Files and folders for the list; also while it works. They are looked at in the background. ``folders``: the ones that
        the files of an earlier start came in; that some of those are gone is then said, also when others are there."""
        listed, mine = {row.path for row in self.rows.values()}, []

        def read(job):
            found, _skipped = media.collect(paths)
            fresh = [path for path in found if path not in listed]
            mine.extend(fresh)
            places = logic.folders_of(paths, fresh)
            if folders is not None:
                places |= {path: folders[str(path)] for path in fresh if str(path) in folders}
            self.told.found.emit([(path, places[path]) for path in fresh])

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
            gone = missing_note([path for path in paths if not os.path.exists(path)]) if folders is not None else ''
            return len(fresh), len(found) - len(fresh), len(_skipped), gone
        self._reading += 1
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=lambda result: self._all_read(result, mine),
                             ask_before_close=False)

    def _moving(self, whole: bool):
        """The rows glide to their places; when the list begins or ends, the page goes over from the one picture to the other."""
        return moves.change(self if whole else self.scroll, () if whole else self.rows.values)

    def _found(self, found: list):
        """The first ones come in as one movement; of a long list the others follow a few at a time, so the window never stands still."""
        first, known = not self._coming, {path for path, _ in self._coming} | self._by_path.keys()
        self._coming += [(path, into) for path, into in found if path not in known]     # added twice while they come in
        if first and self._coming:
            with self._moving(whole=not self.rows):
                self._put_more()
            if self._coming or self._early:
                self.put_timer.start()

    def _put_more(self):
        until = time.monotonic() + TURN
        while self._coming and time.monotonic() < until:
            self._put_in(*self._coming.pop(0))
        while self._early and not self._coming and time.monotonic() < until:
            path = next(iter(self._early))
            self._read(path, self._early.pop(path))
        if not self._coming and not self._early:
            self.put_timer.stop()
        self._refresh() if len(self.rows) < SHORT else self._soon()

    def _put_in(self, path, into: tuple):
        row = rows.Row(self._next_key, path)
        row.into = into
        row.action.connect(self._act)
        row.off.connect(self.take_off)
        row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        row.customContextMenuRequested.connect(lambda spot, row=row: self._menu(row, spot))
        self.rows[self._next_key] = self._by_path[path] = row
        self._next_key += 1
        self.column.insertWidget(self.column.count() - 1, row)

    def _read(self, path, outcome):
        if self._coming:                    # first all rows: their pictures would only hold that up
            self._early[path] = outcome
            return
        row = self._by_path.get(path)
        if row is None or row.state != rows.READING:
            return
        if isinstance(outcome, Exception):
            row.fail(outcome)
        else:
            row.set_clip(outcome)
            if self.working() and self._join(row):
                row.made_with = self.queue.way
                row.set_state(rows.WAITING)
            self._foresee([row])
        self._soon()

    def _soon(self):
        """The words above the list after one row has changed; many changes in a moment are one."""
        self.command.show_working(self.working(), self.working() and self.job.token.cancelled, able=True)
        if not self.count_timer.isActive():
            self.count_timer.start()

    def _all_read(self, result, paths):
        if self._coming or self._early:                 # their rows come first
            QTimer.singleShot(10, self, lambda: self._all_read(result, paths))
            return
        self._reading -= 1
        for row in list(self.rows.values()):            # stopped before their turn: off the list, so they can be added again
            if result is None and row.state == rows.READING and row.path in paths:
                self.take_off(row)
        if result is not None:
            added, already, skipped, gone = result
            if gone or not added:
                self.ctx.bus.message.emit(gone or intake_note(added, already, skipped))
        self._refresh()

    # ----- the list -----
    def take_off(self, row):
        with self._moving(whole=len(self.rows) < 2):
            self._take_out(row)

    def _take_out(self, row):
        if self.queue is not None:
            self.queue.take_out(row.key)
            self.notes.drop(row.key)
            self.note_timer.start()
            if self.queue.total == 0 and self.job is not None and self.job.waiting:     # nothing is left to wait for
                self.job.cancel()
        self.rows.pop(row.key, None)
        self._by_path.pop(row.path, None)
        row.release()
        self.column.removeWidget(row)
        row.hide()
        row.deleteLater()
        self._refresh()

    def clear_list(self):
        self._coming.clear()
        self._early.clear()
        if not self.rows:
            return
        with self._moving(whole=True):
            for row in list(self.rows.values()):
                self._take_out(row)

    def _act(self, row):
        """The button in a row's line."""
        if row.state == rows.DONE:
            show_file(row.made.path, self)
        elif row.rescued_at():
            self.start([row], until=row.rescued_at())
        elif row.needs_file():
            self._other_file(row)
        else:
            self.start([row])

    def _other_file(self, row):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, str(row.path.parent),
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.take_off(row)
            self.accept_files([chosen])

    # ----- the row that has the focus -----
    def _focused(self) -> rows.Row | None:
        """The one whose button the Tab key has reached."""
        found = self.focusWidget()
        return next((row for row in self.rows.values() if found is not None and row.isAncestorOf(found)), None)

    def _take_off_focused(self):
        row = self._focused()
        if row is None:
            return
        listed = list(self.rows.values())
        at = listed.index(row)
        after = next(iter(listed[at + 1:] or listed[at - 1:at]), None)
        self.take_off(row)
        (after.cross if after is not None else self.first).setFocus(Qt.FocusReason.TabFocusReason)     # so that the next one can go too

    def _details_of_focused(self):
        if (row := self._focused()) is not None:
            row.show_details()

    def _start_key(self):
        """Ctrl+S starts; it never stops what is at work."""
        if not self.working() and self.command.main.isEnabled():
            self.press()

    # ----- what will become of them -----
    def _foresee(self, chosen=None):
        """Say in these rows (None: in all) how big the result will be; a few at a time."""
        if chosen is None:
            self._unseen = list(self.rows.values())
        else:
            self._unseen += chosen
        if self._unseen and self.command.engine is not None:
            self.foresee_timer.start()

    def _foresee_more(self):
        until, choice = time.monotonic() + TURN, self.command.choice
        settings = logic.settings_of(choice)
        while self._unseen and time.monotonic() < until:
            row = self._unseen.pop(0)
            if row.clip is not None and row.key in self.rows:
                row.foresee(logic.foresee(row.clip, settings, self.command.engine))
        if not self._unseen:
            self.foresee_timer.stop()

    def _menu(self, row, spot):
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        if row.state == rows.DONE:
            add_result_actions(menu, self.ctx.bus, 'convert', [row.made.path], self)
        elif row.rescued_at():
            menu.addAction(texts.OTHER_FILE, lambda: self._other_file(row))
        add_details_action(menu, row.show_details)
        menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(row.path, self))
        if row.state != rows.DONE:
            sendto.add_send_menu(menu, self.ctx.bus, 'convert', lambda target: self._send(target, row.path))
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
            made_so = logic.way_of(self.command.choice)
            readable = [row for row in self.rows.values() if row.clip is not None]
            # what is done exactly like this stays; everything else, and all of it when nothing else is left, is made
            todo = [row for row in readable if not (row.state == rows.DONE and row.made_with == made_so)]
            self.start(todo or readable)

    def start(self, chosen: list, *, until: int | None = None):
        """Convert these rows with the choices made now, or add them to the queue that is running. ``until``: only up to this second."""
        chosen = [row for row in chosen if row.clip is not None and row.key in self.rows]
        if not chosen:
            return
        if self.queue is not None and not self.working():       # the last one has ended this moment and is still being cleared
            QTimer.singleShot(20, self, lambda: self.start(chosen, until=until))
            return
        if not self.working():
            settings, beside, folders = logic.way_of(self.command.choice)
            self.notes = leftover.Notes(self.command.choice)
            self.queue = logic.Queue(settings, 'Converted', _Teller(self.told, self.notes), beside, folders)
        waiting = [row for row in chosen if self._join(row, until)]
        with moves.change(self.scroll, self.rows.values, duration=motion.QUICK):
            for row in waiting:
                row.made_with = self.queue.way
                row.set_state(rows.WAITING)
        if not self.working():
            queue, root = self.queue, safety.output_folder()
            self.job = self.ctx.jobs.submit(texts.JOB_CONVERT.format(count=len(waiting)), texts.TITLE,
                                            lambda job: queue.run(job, self.ctx.guard(root)), on_done=lambda _result: self._over(),
                                            heavy=True)
            self.job.changed.connect(self._tell_line)
            self.line_timer.start()
            self._tell_line()
        self._refresh()

    def _join(self, row, until: int | None = None) -> bool:
        """Into the queue, and noted for the case of a crash. False: the queue has just ended."""
        self.notes.put(row.key, row.path, row.into)
        joined = self.queue.add(row.key, row.clip, into=row.into, until=until)
        if joined:
            self.note_timer.start()
        else:
            self.notes.drop(row.key)
        return joined

    def _note(self):
        if self.notes is not None:
            threading.Thread(target=self.notes.write, name='convert-notes', daemon=True).start()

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
        self.notes.end()
        self._tell_line()
        for row in left:
            if stopped:
                row.set_state(rows.STOPPED)
            elif failed:
                row.fail(self.job.problem or MultitoolError(self.job.error, details=self.job.details))
        if left and not stopped and not failed:             # they came in the very moment the queue ended
            self.start(left)
        self._refresh()

    def _tell_line(self):
        turn = ''
        if self.working() and self.queue is not None:
            turn = self.job.message if self.job.waiting else ''
            self.ctx.bus.status.emit('convert', turn or self.queue.line())
        if turn != self.turn.text():
            self.turn.set_words(turn)
            self.turn.setVisible(bool(turn))

    # ----- the page as a whole -----
    def _remember(self):
        self.ctx.settings.update_section('convert', **self.command.choice)
        self._foresee()
        self._refresh()

    def _refresh(self):
        filled = bool(self.rows)
        self.tools.setVisible(filled)
        self.scroll.setVisible(filled)
        self.empty.setVisible(not filled)
        self.offer.setVisible(self.before is not None and not self.working())      # (put back while it works, they would start)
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
        if not self.rows:                   # the first thing to do here
            self.first.setFocus(Qt.FocusReason.OtherFocusReason)

    def shutdown(self):
        for timer in (self.put_timer, self.foresee_timer, self.count_timer, self.line_timer, self.note_timer):
            timer.stop()
        if self.notes is not None:
            self.notes.end()                # closed by hand: nothing to offer
        for row in self.rows.values():
            row.release()

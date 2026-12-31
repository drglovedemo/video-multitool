"""The Convert page: a command line, the list of videos, what was made of them, and what joins the three."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QMenu, QVBoxLayout, QWidget

from core import encode, intake, media, motion, moves, parallel, safety, sendto, theme, words
from core.details import add_details_action, add_details_key, show_details
from core.emptypage import EmptyPage
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.history import History
from core.jobs import FAILED
from core.result import ResultRow, add_result_actions
from core.shortlabel import ShortLabel
from core.widgets import add_shortcut, add_undo_keys, button, label, page, shortcut_text, show_file

from . import leftover, logic, texts, videos
from .listing import List
from .options import CommandLine
from .videos import Video

SHORT = 20              # videos; the words around a list up to here are brought up to date at once
AT_ONCE = 4             # files read at the same time when they are added
SOON = 100              # ms until the words around a longer list are brought up to date: many changes are one
NOTED_AFTER = 300       # ms after a change to the queue until it is written down for the case of a crash
TOLD_EVERY = 500        # ms between two updates of the bottom bar's line
MOST_KEPT = 5000        # videos that were taken out and can come back; with more the way back begins anew
READ_KEPT = 200         # of so many at once what was read is kept, too; more are read again when they come back, which saves memory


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
        self.rows: dict[int, Video] = {}        # all videos in the list, in its order
        self._next_key = 1
        self._made = 0                      # videos made so far, to know the newest
        self.queue: logic.Queue | None = None
        self.job = None
        self.notes: leftover.Notes | None = None        # of the queue at work
        self.before = leftover.found()
        self.history = History(())          # what was taken out: one ((place, video), ...) for each time
        self._reading = 0                   # jobs that read added files
        self._awaited: dict = {}            # path -> the video that is being read
        self._by_path: dict = {}
        self._settings = None               # the choices as the engine takes them, for ``_foresee``
        self.told = _Told(self)
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.began.connect(self._began)
        self.told.moved.connect(self._moved)
        self.told.ended.connect(self._ended)
        self.command = CommandLine(logic.usable(ctx.settings.section('convert', logic.DEFAULTS)))
        self.command.changed.connect(self._remember)
        self.command.pressed.connect(self.press)
        self.command.knows.connect(self._foresee_all)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.command)
        layout.addWidget(self._offer())
        layout.addWidget(self._tools())
        layout.addWidget(self._drop_area(), 1)
        layout.addWidget(self._list(), 1)
        layout.addWidget(self._results())
        self.line_timer = QTimer(self, interval=TOLD_EVERY)
        self.line_timer.timeout.connect(self._tell_line)
        self.count_timer = QTimer(self, singleShot=True, interval=SOON)
        self.count_timer.timeout.connect(self._refresh)
        self.note_timer = QTimer(self, singleShot=True, interval=NOTED_AFTER)
        self.note_timer.timeout.connect(self._note)
        add_shortcut(self, 'Ctrl+O', self.choose_files, shown_on=self.add_files)
        add_shortcut(self, 'Ctrl+S', self._start_key, what=texts.CONVERT)
        add_shortcut(self, 'Ctrl+A', self._choose_all, what=texts.CHOOSE_ALL)
        add_undo_keys(self, self.undo, self.redo)
        remove = add_shortcut(self.list, 'Delete', self._take_out_chosen, what=texts.REMOVE_KEY)
        remove.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        add_details_key(self.list, self._details_of_focused)
        self._foresee_all()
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
        self.clear = button(texts.CLEAR, self.clear_list, tip=texts.CLEAR_TIP.format(keys=shortcut_text('Ctrl+Z')))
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
        self.list = List(self._foresee)
        self.list.action.connect(self._act)
        self.list.off.connect(self.take_off)
        self.list.details.connect(self.show_details)
        self.list.opened.connect(self._play_chosen)
        self.list.choice.connect(self._refresh)
        self.list.customContextMenuRequested.connect(self._open_menu)
        return self.list

    def _results(self) -> QWidget:
        """All that was made of the videos in the list, or of the selected ones."""
        self.done = QWidget()
        line = QHBoxLayout(self.done)
        line.setContentsMargins(theme.SIDE, 8, theme.SIDE, 8)
        self.result = ResultRow(self.ctx.bus, 'convert')
        line.addWidget(self.result)
        self.done.setVisible(False)
        return self.done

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
        """Files and folders for the list; also while it works. They are looked at in the background; what could not be used is
        said. ``folders``: the ones that the files of an earlier start came in."""
        listed = set(self._by_path)

        def look():
            taken = intake.take(paths)
            fresh = [path for path in taken.files if path not in listed]
            places = logic.folders_of(paths, fresh)
            if folders is not None:
                places |= {path: folders[str(path)] for path in fresh if str(path) in folders}
            self.told.found.emit([(path, places[path]) for path in fresh])
            return fresh, taken.note() if fresh else taken.said(0, len(taken.files))
        self._read_all(look)

    def _read_all(self, look):
        """In the background: ``look()`` gives (the files to read, what is to be said at the end)."""
        mine = []

        def read(job):
            fresh, said = look()
            mine.extend(fresh)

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
            return said or ''
        self._reading += 1
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=lambda result: self._all_read(result, mine),
                             ask_before_close=False)

    def _moving(self, whole: bool):
        """The rows glide to their places; when the list begins or ends, the page goes over from the one picture to the other."""
        return moves.change(self if whole else self.list, () if whole else self.list.places)

    def _found(self, found: list):
        fresh = []
        for path, into in found:
            if path not in self._by_path:           # (added twice while they were looked at)
                video = self._by_path[path] = self._awaited[path] = self.rows[self._next_key] = Video(self._next_key, path, into)
                fresh.append(video)
                self._next_key += 1
        if fresh:
            first, at_start = len(self.rows) == len(fresh), self.empty.isAncestorOf(QApplication.focusWidget() or self)
            with self._moving(whole=first):
                self.list.add(fresh)
                self._refresh()
            if at_start:
                self.list.setFocus(Qt.FocusReason.OtherFocusReason)

    def _read(self, path, outcome):
        video = self._awaited.pop(path, None)
        if video is None:
            return
        if isinstance(outcome, Exception):
            video.fail(outcome)
        else:
            video.set_clip(outcome)
            if self.working() and self.rows.get(video.key) is video:
                self._enqueue([video])
        self._soon()

    def _soon(self):
        """The words around the list after a video has changed."""
        if len(self.rows) < SHORT:
            self._refresh()
        elif not self.count_timer.isActive():
            self.count_timer.start()

    def _all_read(self, result, paths):
        self._reading -= 1
        if result is None:                              # stopped before their turn: off the list, so they can be added again
            waited = {video for path in paths if (video := self._awaited.pop(path, None)) is not None}
            if waited:
                self._leave(waited)
        if result:                                      # all is well when there is nothing to say: the list shows what came
            self.ctx.bus.message.emit(result)
        self._refresh()

    # ----- the list -----
    def take_off(self, video: Video):
        self._leave([video], back=True)

    def clear_list(self):
        self._leave(self.rows.values(), back=True)

    def _leave(self, gone, *, back: bool = False):
        """Off the list, all in one go. ``back``: Undo brings them back."""
        gone = {video for video in gone if self.rows.get(video.key) is video}
        if not gone:
            return
        places, had_focus = tuple((number, video) for number, video in enumerate(self.rows.values()) if video in gone), self._at_list()
        if self.queue is not None:
            self.queue.take_out(*(video.key for video in gone))
            for video in gone:
                self.notes.drop(video.key)
            self.note_timer.start()
            if self.queue.total == 0 and self.job is not None and self.job.waiting:     # nothing is left to wait for
                self.job.cancel()
        with self._moving(whole=len(gone) == len(self.rows)):
            for video in gone:
                del self.rows[video.key], self._by_path[video.path]
            self.list.remove(gone)
            self._refresh()
        if had_focus and not self.rows:
            self.first.setFocus(Qt.FocusReason.TabFocusReason)
        if back:
            if len(places) > READ_KEPT:
                for video in gone:
                    video.forget()
            if sum(map(len, self.history.now)) + len(places) > MOST_KEPT:
                self.history.start(())
            self.history.change((*self.history.now, places))
            self.ctx.bus.message.emit(texts.TAKEN_OFF.format(count=len(places), keys=shortcut_text('Ctrl+Z')))

    def undo(self):
        """What was taken out last is back in its place."""
        gone = self.history.now
        if self.history.undo() is not None:
            self._bring_back([(number, video) for number, video in gone[-1] if video.path not in self._by_path])

    def redo(self):
        gone = self.history.redo()
        if gone is not None:
            self._leave([video for _, video in gone[-1]])

    def _bring_back(self, places: list):
        if not places:                                  # added again meanwhile
            return
        waited, unread = [], []
        for _, video in places:
            video.key = self._next_key                  # (the queue may still be ending it under its old one)
            self._next_key += 1
            self._by_path[video.path] = video
            if video.state in videos.QUEUED:
                video.set_state(videos.READY)
                waited.append(video)
            elif video.state == videos.READING and self._awaited.get(video.path) is not video:
                self._awaited[video.path] = video
                unread.append(video.path)
        with self._moving(whole=not self.rows):
            self.list.put_back(places)
            self.rows = {video.key: video for video in self.list.videos.shown}
            self._refresh()
        if waited and self.working():
            self._enqueue(waited)
            self._refresh()
        if unread:
            self._read_all(lambda: (unread, ''))

    def _act(self, video: Video):
        """The button in a row's line."""
        if video.state == videos.DONE:
            show_file(video.made.path, self)
        elif video.rescued_at():
            self.start([video], until=video.rescued_at())
        elif video.needs_file():
            self._other_file(video)
        else:
            self.start([video])

    def _other_file(self, video: Video):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, str(video.path.parent),
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.take_off(video)
            self.accept_files([chosen])

    # ----- the selection and the keys -----
    def _at_list(self) -> bool:
        found = QApplication.focusWidget()
        return found is not None and (found is self.list or self.list.isAncestorOf(found))

    def _choose_all(self):
        if self.rows:
            self.list.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.list.selectAll()

    def _meant(self) -> list[Video]:
        """What a key means: the selected videos, or the one the keyboard is at when it is none of them."""
        chosen, at = self.list.chosen(), self.list.focused()
        return chosen if at is None or at in chosen else [at]

    def _take_out_chosen(self):
        if meant := self._meant():
            self.list.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self._leave(meant, back=True)
            self.list.by_key()                          # the next one has the ring, and can go too

    def _details_of_focused(self):
        if meant := self._meant():
            self.show_details(meant[0])

    def show_details(self, video: Video):
        self._foresee(video)
        return show_details(self.window(), texts.DETAILS_TITLE, texts.DETAILS_LINE.format(name=video.path.name, state=video.how()),
                            video.details())

    def _play_chosen(self):
        paths = [video.result() for video in self._meant()]
        if sendto.can_play(self.ctx.bus, 'convert', paths):
            self._say(sendto.play_files(self.ctx.bus, paths))

    def _start_key(self):
        """Ctrl+S starts; it never stops what is at work."""
        if not self.working() and self.command.main.isEnabled():
            self.press()

    def _say(self, said: str):
        if said:
            self.ctx.bus.message.emit(said)

    # ----- what will become of them -----
    def _foresee(self, video: Video):
        """How big the result will be, with the choices made now. Asked only for videos in sight."""
        if video.clip is not None and self.command.engine is not None and video.foreseen_with is not self._settings:
            video.foreseen, video.foreseen_with = logic.foresee(video.clip, self._settings, self.command.engine), self._settings

    def _foresee_all(self):
        self._settings = logic.settings_of(self.command.choice)
        self.list.look_again()

    # ----- the right-click menu -----
    def _open_menu(self, spot) -> QMenu | None:
        chosen = self.list.chosen()
        return self._menu(chosen, self.list.viewport().mapToGlobal(spot)) if chosen else None

    def _menu(self, chosen: list[Video], place) -> QMenu:
        menu, bus = QMenu(self), self.ctx.bus
        menu.aboutToHide.connect(menu.deleteLater)
        one, paths = chosen[0] if len(chosen) == 1 else None, [video.result() for video in chosen]
        done = all(video.state == videos.DONE for video in chosen)
        if done:
            add_result_actions(menu, bus, 'convert', paths, self, newest=max(chosen, key=lambda video: video.turn).result())
        if ready := [video for video in chosen if video.clip is not None and video.state not in videos.QUEUED]:
            menu.addAction(texts.CONVERT_AGAIN if done else texts.CONVERT if one else texts.JOB_CONVERT.format(count=len(ready)),
                           lambda: self._convert(ready))
        if one and one.rescued_at():
            menu.addAction(texts.OTHER_FILE, lambda: self._other_file(one))
        if one:
            add_details_action(menu, lambda: self.show_details(one))
            menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(one.path, self))
        if not done:
            if sendto.can_play(bus, 'convert', paths):
                menu.addAction(texts.PLAY, lambda: self._say(sendto.play_files(bus, paths)))
            sendto.add_send_menu(menu, bus, 'convert', lambda target: self._say(sendto.send_files(bus, target, paths)))
        menu.addSeparator()
        menu.addAction(texts.TAKE_OFF_WORKING if one and one.state == videos.WORKING else texts.TAKE_OFF,
                       lambda: self._leave(chosen, back=True))
        menu.popup(place)
        return menu

    # ----- converting -----
    def working(self) -> bool:
        return self.job is not None and self.job.active

    def _todo(self) -> list[Video]:
        """What the main button converts: the selected videos, done or not. With none selected all of them, but for those that were made
        exactly like this already, unless nothing else is left."""
        chosen = self.list.chosen()
        readable = [video for video in chosen or self.rows.values() if video.clip is not None]
        if chosen:
            return readable
        made_so = logic.way_of(self.command.choice)
        return [video for video in readable if not (video.state == videos.DONE and video.made_with == made_so)] or readable

    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        else:
            self._convert()

    def _convert(self, chosen: list[Video] | None = None):
        if self.working() or self.command.ready():
            self.start(self._todo() if chosen is None else chosen)

    def start(self, chosen: list, *, until: int | None = None):
        """Convert these with the choices made now, or add them to the queue that is running. ``until``: only up to this second."""
        if self.queue is not None and not self.working():       # the last one has ended this moment and is still being cleared
            QTimer.singleShot(20, self, lambda: self.start(chosen, until=until))
            return
        chosen = [video for video in chosen
                  if video.clip is not None and self.rows.get(video.key) is video and video.state not in videos.QUEUED]
        if not chosen:
            return
        if not self.working():
            settings, beside, folders = logic.way_of(self.command.choice)
            self.notes = leftover.Notes(self.command.choice)
            self.queue = logic.Queue(settings, 'Converted', _Teller(self.told, self.notes), beside, folders)
        with moves.change(self.list, self.list.places, duration=motion.QUICK):
            count = self._enqueue(chosen, until)
        if not self.working():
            queue, root = self.queue, safety.output_folder()
            self.job = self.ctx.jobs.submit(texts.JOB_CONVERT.format(count=count), texts.TITLE,
                                            lambda job: queue.run(job, self.ctx.guard(root)), on_done=lambda _result: self._over(),
                                            heavy=True)
            self.job.changed.connect(self._tell_line)
            self.line_timer.start()
            self._tell_line()
        self._refresh()

    def _enqueue(self, chosen: list[Video], until: int | None = None) -> int:
        """Into the queue, and noted for the case of a crash. How many are in: none when it has just ended."""
        count = 0
        for video in chosen:
            self.notes.put(video.key, video.path, video.into)
            if self.queue.add(video.key, video.clip, into=video.into, until=until):
                video.made_with = self.queue.way
                video.set_state(videos.WAITING)
                count += 1
            else:
                self.notes.drop(video.key)
        if count:
            self.note_timer.start()
        return count

    def _note(self):
        if self.notes is not None:
            threading.Thread(target=self.notes.write, name='convert-notes', daemon=True).start()

    def _began(self, key):
        if (video := self.rows.get(key)) is not None:
            video.set_state(videos.WORKING)

    def _moved(self, key, percent, left):
        video = self.rows.get(key)
        if video is not None and video.state == videos.WORKING:
            video.moved(percent, left)

    def _ended(self, key, outcome):
        if (video := self.rows.get(key)) is None:
            return
        if isinstance(outcome, encode.Made):
            self._made += 1
            video.turn = self._made
            video.set_state(videos.DONE, percent=100.0, made=outcome)
        elif isinstance(outcome, Cancelled):
            video.set_state(videos.STOPPED)
        else:
            video.fail(outcome)
        self._soon()

    def _over(self):
        """The job ended: done, stopped, or failed as a whole."""
        self.line_timer.stop()
        self.ctx.bus.status.emit('convert', '')
        left = [video for video in self.rows.values() if video.state in videos.QUEUED]
        stopped, failed = self.job.token.cancelled, self.job.state == FAILED
        self.queue = None
        self.notes.end()
        self._tell_line()
        for video in left:
            if stopped:
                video.set_state(videos.STOPPED)
            elif failed:
                video.fail(self.job.problem or MultitoolError(self.job.error, details=self.job.details))
            else:                                       # they came in the very moment the queue ended
                video.set_state(videos.READY)
        if left and not stopped and not failed:
            self.start(left)
        self._refresh()

    def _tell_line(self):
        turn = ''
        if self.working() and self.queue is not None:
            turn = self.job.message if self.job.waiting else ''
            self.ctx.bus.status.emit('convert', turn or self.queue.line())
        if turn != self.turn.text():
            with moves.change(self.tools, lambda: moves.parts(self.tools), duration=motion.QUICK):
                self.turn.set_words(turn)
                self.turn.setVisible(bool(turn))

    # ----- the page as a whole -----
    def _remember(self):
        self.ctx.settings.update_section('convert', **self.command.choice)
        self._foresee_all()
        self._refresh()

    def _refresh(self):
        self.count_timer.stop()
        filled = bool(self.rows)
        self.tools.setVisible(filled)
        self.list.setVisible(filled)
        self.empty.setVisible(not filled)
        self.offer.setVisible(self.before is not None and not self.working())      # (put back while it works, they would start)
        chosen = self.list.chosen()
        size = words.size(sum(video.clip.size for video in chosen or self.rows.values() if video.clip is not None))
        self.count.setText((texts.COUNT_CHOSEN if chosen else texts.COUNT).format(count=len(chosen or self.rows), total=len(self.rows), size=size))
        working = self.working()
        # while it works: where these go, not what was chosen since for the next ones
        beside = self.queue.beside if working and self.queue is not None else self.command.choice['beside']
        moves.show(self.beside, beside)
        self.ctx.bus.saves.emit('convert', texts.BESIDE if beside else '')
        self.command.show_working(working, working and self.job.token.cancelled, count=0 if working else len(self._todo()))
        self._show_results(chosen)

    def _show_results(self, chosen: list[Video]):
        done = [video for video in chosen if video.state == videos.DONE]
        some = bool(done)
        done = done or [video for video in self.rows.values() if video.state == videos.DONE]
        if done:
            before, after = sum(video.clip.size for video in done), sum(video.made.size for video in done)
            self.result.say(texts.RESULTS.format(count=len(done), before=words.size(before), after=words.size(after),
                                                 change=words.shorter(before, after)),
                            [video.made.path for video in done], newest=max(done, key=lambda video: video.turn).made.path,
                            means='chosen' if some else 'all')
        self.done.setVisible(bool(done))

    def shown(self):
        self.command.ask_engine()
        if not self.rows:                   # the first thing to do here
            self.first.setFocus(Qt.FocusReason.OtherFocusReason)

    def shutdown(self):
        for timer in (self.count_timer, self.line_timer, self.note_timer):
            timer.stop()
        if self.notes is not None:
            self.notes.end()                # closed by hand: nothing to offer
        self.list.release()

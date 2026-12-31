"""The Join page: a sentence that says what is made, what happens to the clips and why, and the clips in their order."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMenu, QVBoxLayout, QWidget

from core import intake, media, moves, parallel, safety, sendto, theme, words
from core.bus import missing_note
from core.details import add_details_action, add_details_key
from core.emptypage import EmptyPage
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.folders import in_order
from core.history import History
from core.ingroups import InGroups
from core.jobs import CANCELLED
from core.result import ResultRow
from core.widgets import (MenuButton, add_shortcut, add_undo_keys, button, label, page, set_action, set_role, shortcut_text,
                          show_file)

from . import leftover, plan, texts, work
from .rows import Row, Rows, new_number

AT_ONCE = 4             # files read at the same time when they are added


class Gone(MediaError):
    """A clip of the list is not where it was."""


def remembered(saved: dict) -> tuple[list[str], tuple[int, int] | None]:
    """The list of the last start, from the settings: what this version does not understand is left out."""
    clips, size = saved.get('clips'), saved.get('size')
    clips = [one for one in clips if isinstance(one, str) and one] if isinstance(clips, list) else []
    good = isinstance(size, list) and len(size) == 2 and all(type(side) is int and side > 0 for side in size)
    return clips, tuple(size) if good else None


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    found = Signal(list)                    # paths, in order
    read = Signal(object, object)           # Row's key, plan.Look or MultitoolError
    moved = Signal(float, object)


class SizePick(MenuButton):
    """The picture sizes to choose from; ``picked(size or None)``: None is the usual one."""
    picked = Signal(object)

    def __init__(self):
        super().__init__('', role='menu')
        self.setProperty('words', 'false')
        self.setToolTip(texts.PICTURE)
        self.sizes: list = []

    def offer(self, sizes: list, usual, chosen):
        words_of = {None: texts.SIZE_USUAL.format(width=usual[0], height=usual[1]),
                    **{size: texts.SIZE.format(width=size[0], height=size[1]) for size in sizes if size != usual}}
        if list(words_of.items()) != self.sizes:
            self.sizes = list(words_of.items())
            self.menu.clear()
            for size, text in self.sizes:
                self.add_action(text, lambda _checked=False, size=size: self.picked.emit(size)).setCheckable(True)
        for action, (size, _text) in zip(self.menu.actions(), self.sizes):
            action.setChecked(size == chosen)
        shown = chosen or usual
        self.setText(texts.SIZE.format(width=shown[0], height=shown[1]))
        self.setAccessibleName(f'{texts.PICTURE}: {self.text()}')


class JoinPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.size: tuple[int, int] | None = None        # None: the usual one
        self.may_copy = True
        self.decision: plan.Decision | None = None
        self.job = self.made = None
        self.notes = None                       # what the job at work still has to do (core/unfinished.py)
        self.before = leftover.found()          # what a crash left undone, until it is answered
        self._then: tuple[int, int] | None = None       # the picture size to choose once the clips put back are read
        self._waits = ''                        # what is said while another page's video is being made
        self.said = ('', '')                    # what the last try ended with: (sign, words)
        self._waiting: dict[int, Row] = {}      # rows whose file is being read
        self._next = 1
        self._soon = QTimer(self)               # many clips are read at once: the page is brought up to date for several together
        self._soon.setSingleShot(True)
        self._soon.setInterval(40)
        self._soon.timeout.connect(self._some_read)
        self._fresh: list[Row] = []             # new rows whose file nobody reads yet
        self._coming = InGroups(self, self._put_in, self._look_at_fresh)       # (number, path) of rows not there yet
        self.history = History(())              # the list as (number, path) of each clip
        self._looks: dict[int, plan.Look] = {}  # what was read of clips that were taken out, for Undo
        self._dropped: set[int] = set()         # taken out because reading them was stopped: Undo leaves them out
        self._restored = False                  # the list of the last start is put back when the page is first needed
        self.told = _Told(self)
        self.told.found.connect(self._add_rows)
        self.told.read.connect(self._read)
        self.told.moved.connect(self._moved)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command())
        layout.addWidget(self._offer())
        layout.addWidget(self._tools())
        choose = (texts.CHOOSE_FILES, self.choose_files), (texts.CHOOSE_FOLDER, self.choose_folder)
        self.empty = EmptyPage(texts.DROP_HERE, texts.DROP_ORDER, choose, under_keys=True)
        layout.addWidget(self.empty, 1)
        self.list = Rows()
        self.list.order_changed.connect(self._order_changed)
        self.list.off.connect(self.take_off)
        self.list.menu_wanted.connect(self._menu)
        layout.addWidget(self.list, 1)
        add_shortcut(self, 'Ctrl+O', self.choose_files, shown_on=self.add_files)
        add_shortcut(self, 'Ctrl+S', self._start_key, what=texts.JOIN)
        remove = add_shortcut(self.list, 'Delete', self._take_off_focused, what=texts.REMOVE_KEY)
        remove.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        add_details_key(self.list, self._details_of_focused)
        add_undo_keys(self, self.undo, self.redo)
        theme.bind(self, self._refresh)

    # ----- the parts -----
    def _command(self) -> QWidget:
        self.command = QWidget()
        line = QHBoxLayout(self.command)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.whole = label('')
        self.whole.setProperty('kind', 'strong')
        self.word_as = label(texts.AS, 'dim')
        self.pick = SizePick()
        self.pick.picked.connect(self.choose_size)
        self.one_size = label('', 'data')
        self.main = button(texts.JOIN, self.press, 'main')
        for widget, space in ((self.whole, 8), (self.word_as, 8), (self.pick, 0), (self.one_size, 0)):
            line.addWidget(widget)
            line.addSpacing(space)
        line.addStretch(1)
        line.addWidget(self.main)
        return self.command

    def _offer(self) -> QWidget:
        """After a crash: what was not joined then. It is only offered; nothing starts by itself."""
        self.offer = QWidget()
        line = QHBoxLayout(self.offer)
        line.setContentsMargins(theme.SIDE, 4, theme.SIDE - 9, 8)
        line.setSpacing(8)
        self.offer_words = label(texts.LEFT.format(count=len(self.before.files) if self.before else 0))
        line.addWidget(self.offer_words)
        line.addSpacing(8)
        self.put_back = button(texts.PUT_BACK, lambda: self._answer(True), 'outlined', texts.PUT_BACK_TIP)
        self.forget = button(texts.FORGET, lambda: self._answer(False))
        line.addWidget(self.put_back)
        line.addWidget(self.forget)
        line.addStretch(1)
        return self.offer

    def _answer(self, wanted: bool):
        """To the offer. The question does not come again, whatever the answer is."""
        self._restore()
        before, self.before = self.before, None
        before.forget()
        with moves.change(self):
            self._show()
        if not wanted:
            if not self.list.rows and not len(self._coming):
                self._remember()                # declined: it does not come back at the next start either
            return
        self._then = before.size

        def find(_job):                         # (not intake.take: the same clip may stand in the list more than once)
            there = {path: Path(path).is_file() for path in dict.fromkeys(before.files)}
            self.told.found.emit([Path(path) for path in before.files if there[path]])
            return missing_note([path for path in there if not there[path]])
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, find, on_done=self._say, ask_before_close=False)

    def _say(self, note):
        if note:
            self.ctx.bus.message.emit(note)

    def _tools(self) -> QWidget:
        """What happens and why, or how the last try ended; beside it what changes the list."""
        self.tools = QWidget()
        self.tools.setMinimumHeight(42)         # two lines of words; the list stays where it is when the buttons go
        line = QHBoxLayout(self.tools)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE - 9, 10)
        line.setSpacing(0)
        self.percent = label('')
        self.percent.setProperty('kind', 'percent')
        self.result = ResultRow(self.ctx.bus, 'join', room=32)
        self.adders = QWidget()
        adders = QHBoxLayout(self.adders)
        adders.setContentsMargins(12, 0, 0, 0)
        adders.setSpacing(0)
        self.add_files = button(texts.ADD_FILES, self.choose_files)
        adders.addWidget(self.add_files)
        adders.addWidget(button(texts.ADD_FOLDER, self.choose_folder))
        adders.addWidget(button(texts.CLEAR, self.clear_list, tip=texts.CLEAR_TIP))
        line.addWidget(self.percent)
        line.addWidget(self.result, 1)
        line.addWidget(self.adders)
        return self.tools

    # ----- adding clips -----
    def choose_files(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        chosen, _ = QFileDialog.getOpenFileNames(self, texts.CHOOSE_TITLE, '', f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(in_order(chosen))

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, texts.CHOOSE_FOLDER_TITLE)
        if chosen:
            self.accept_files([chosen])

    def accept_files(self, paths) -> str | None:
        """Files and folders for the end of the list. A clip may be in it more than once."""
        if self.working():
            return texts.BUSY
        self._restore()                         # what is new goes behind it

        def find(job):
            taken = intake.take(paths)
            self.told.found.emit(taken.files)
            return taken.note() if taken.files else taken.nothing()
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, find, on_done=self._say, ask_before_close=False)
        return None

    def _add_rows(self, paths: list):
        if self.working():                      # the joining began in the meantime
            self.ctx.bus.message.emit(texts.BUSY)
            return
        if not paths:
            return
        with self._moving(whole=not self.list.rows):
            self._coming.add((new_number(), path) for path in paths)
            if len(self._coming):               # the others follow in groups, below what is seen
                self._changed()
        self._note_step()
        self._remember()

    def _put_in(self, numbered):
        uid, path = numbered
        row = self.list.add(path, uid=uid)
        row.set_place(len(self.list.rows), len(self.list.rows) + 1, '', False)          # as if more came: ``_changed`` corrects the last one
        self._fresh.append(row)

    def _look_at_fresh(self):
        rows, self._fresh = [row for row in self._fresh if row in self.list.rows], []
        if rows:
            self._look_at(rows)

    def _look_at(self, rows: list):
        todo = {}
        for row in rows:
            todo[self._next] = row.path
            self._waiting[self._next] = row
            self._next += 1

        def read(job):
            def one(_number, item):
                key, path = item
                job.token.check()
                try:
                    if not path.is_file():
                        raise Gone(texts.GONE)
                    self.told.read.emit(key, plan.look(path, cancel=job.token))
                except Cancelled:
                    raise
                except MultitoolError as error:
                    self.told.read.emit(key, error)
                except OSError as error:
                    self.told.read.emit(key, any_file_problem(error))
            parallel.run_all(one, list(todo.items()), workers=AT_ONCE, cancel=job.token)
            return True

        def over(result):
            for key in todo:                    # stopped before their turn: off the list, so they can be added again
                if (row := self._waiting.pop(key, None)) is not None and result is None and row in self.list.rows:
                    self._dropped.add(row.uid)
                    self._take(row)
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=over, ask_before_close=False)
        self._changed(moving=len(rows) < 50)            # (what moves was seen when the first of them came)

    def _read(self, key, outcome):
        row = self._waiting.pop(key, None)
        if row is None or row not in self.list.rows:
            return
        if isinstance(outcome, Exception):
            row.fail(outcome)
        else:
            row.set_look(outcome)
        if not self._soon.isActive():
            self._soon.start()

    def _some_read(self):
        """The lines above the list are brought up to date for several at once; all rows only when the last one was read."""
        if self._waiting or len(self._coming):
            self._show(every_row=False)
        else:
            if self._then is not None:
                self.size, self._then = self._then, None        # (one that no clip has any more is dropped)
            self._changed()

    # ----- the list -----
    def take_off(self, row):
        if self.working():
            return
        self._take(row)
        self._note_step()

    def _take(self, row):
        with self._moving(whole=len(self.list.rows) < 2):
            self._keep_look(row)
            self.list.take(row)
            self._changed()

    def _keep_look(self, row):
        if row.ready:
            self._looks[row.uid] = row.look

    def clear_list(self):
        if self.working():
            return
        had = bool(self.list.rows)
        self._coming.drop()
        with self._moving(whole=True):
            for row in list(self.list.rows):
                self._keep_look(row)
                self.list.take(row)
            self.size = self._then = None
            self._changed()
        self._note_step()
        if had:
            self.ctx.bus.message.emit(texts.CLEARED.format(keys=shortcut_text('Ctrl+Z')))

    def add_again(self, row):
        with self._moving():
            fresh = self.list.add(row.path, self.list.rows.index(row) + 1)
            fresh.set_look(row.look)
            self._changed()
        self._note_step()

    def _order_changed(self):
        self._changed()
        self._note_step()

    # ----- Undo and Redo of the list, and the list of the last start -----
    def _state(self) -> tuple:
        return (*((row.uid, row.path) for row in self.list.rows), *self._coming.left)

    def _note_step(self):
        self.history.change(self._state())

    def undo(self):
        self._step(self.history.undo)

    def redo(self):
        self._step(self.history.redo)

    def _step(self, way):
        if self.working():
            return
        self._coming.finish()
        state = way()
        if state is None:
            return
        self._put_back([(uid, path) for uid, path in state if uid not in self._dropped])

    def _put_back(self, state: list):
        """The list is these clips, in this order. What was read of one that comes back is not read again."""
        wanted = {uid for uid, _path in state}
        fresh = []
        with self._moving(whole=not state or not self.list.rows):
            for row in list(self.list.rows):
                if row.uid not in wanted:
                    self._keep_look(row)
                    self.list.take(row)
            there = {row.uid: row for row in self.list.rows}
            for at, (uid, path) in enumerate(state):
                if (row := there.get(uid)) is not None:
                    self.list.move(row, at)
                    continue
                row = self.list.add(path, at, uid)
                if (look := self._looks.get(uid)) is not None:
                    row.set_look(look)
                else:
                    fresh.append(row)
            self._changed()
        if fresh:
            self._look_at(fresh)

    def _restore(self):
        """The list as it was at the last start. Only the list: nothing is made. A crash's clips that are the same list are left
        to its own offer."""
        if self._restored:
            return
        self._restored = True
        clips, size = remembered(self.ctx.settings.section('join', {}))
        if not clips or self.before is not None and clips == self.before.files:
            return
        self._then = size
        self._add_rows([Path(clip) for clip in clips])
        self.history.start(self._state())       # there is no way back to the empty page it began with

    def _remember(self):
        clips = [str(row.path) for row in self.list.rows] + [str(path) for _uid, path in self._coming.left]
        size = self.size or self._then
        self.ctx.settings.update_section('join', clips=clips, size=list(size) if size else [])

    def showEvent(self, event):                 # noqa: N802 (Qt's name)
        super().showEvent(event)
        self._restore()

    def _focused(self) -> Row | None:
        """The clip whose button the Tab key has reached."""
        found = self.focusWidget()
        return next((row for row in self.list.rows if found is not None and row.isAncestorOf(found)), None)

    def _take_off_focused(self):
        row = self._focused()
        if row is None or self.working():
            return
        at = self.list.rows.index(row)
        self.take_off(row)
        left = self.list.rows[at:at + 1] or self.list.rows[-1:]
        if left:                                # so that the next one can go too
            left[0].cross.setFocus(Qt.FocusReason.TabFocusReason)

    def _details_of_focused(self):
        if (row := self._focused()) is not None and row.error is not None:
            row.show_details()

    def _start_key(self):
        """Ctrl+S starts; it never stops what is at work."""
        if not self.working():
            self.press()

    def _menu(self, row, spot):
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        if row.ready and not self.working():
            menu.addAction(texts.TWICE, lambda: self.add_again(row))
        if row.error is not None:
            add_details_action(menu, row.show_details)
        menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(row.path, self))
        sendto.add_send_menu(menu, self.ctx.bus, 'join', lambda target: self._send(target, row.path))
        if not self.working():
            menu.addSeparator()
            menu.addAction(texts.TAKE_OFF, lambda: self.take_off(row))
        menu.popup(spot)
        return menu

    def _send(self, target, path):
        self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, target, [path]))

    def choose_size(self, size):
        self.size = size
        self._changed()                         # (no step of Undo: that is for the clips)

    # ----- joining -----
    def working(self) -> bool:
        return self.job is not None and self.job.active

    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        elif self.decision is not None and self.main.isEnabled():
            self._start()

    def _start(self):
        looks, decision, root = [row.look for row in self.list.rows], self.decision, safety.output_folder()
        name = texts.FILE.format(name=Path(looks[0].clip.path).stem)
        self.made, self.said = None, ('', '')
        self.notes = leftover.begin([row.path for row in self.list.rows], self.size)

        def make(job):
            def progress(percent, left=None):
                self.told.moved.emit(percent, left)
                job.report(min(99.0, percent))
            made = work.join(looks, decision, self.ctx.guard(root), work.FOLDER, name, progress=progress, cancel=job.token, log=job.log)
            job.report(message=texts.SUMMARY.format(count=len(looks)))
            return made
        self.job = self.ctx.jobs.submit(texts.JOB_JOIN.format(count=len(looks)), texts.TITLE, make,
                                        on_done=lambda _made: self._over(), heavy=True, start=False)
        self._waits = ''
        self.job.changed.connect(self._turn)
        self.job.start()
        self.ctx.bus.status.emit('join', texts.STATUS.format(count=len(looks)))
        self._refresh()
        self._moved(0.0, None)

    def _turn(self):
        """Another video is being made: this one waits until that is over, and says so."""
        waits = self.job.message if self.working() and self.job.waiting else ''
        if waits != self._waits:
            self._waits = waits
            self.ctx.bus.status.emit('join', waits or (texts.STATUS.format(count=len(self.list.rows)) if self.working() else ''))
            self._refresh()

    def _moved(self, percent: float, left):
        """The whole is shown on the clips: those before the place that is reached are done."""
        if not self.working() or self._waits:
            return
        reached = percent / 100 * work.seconds_of([row.look for row in self.list.rows])
        for row in self.list.rows:
            share = min(1.0, max(0.0, reached / (row.look.seconds or 1.0)))
            row.strip.set_done(share, 'done' if share >= 1 else 'working' if reached > 0 or row.number == 1 else 'waiting')
            reached -= row.look.seconds
        if not self.job.token.cancelled:
            self.percent.setText(f'{texts.PERCENT.format(percent=int(percent))}  ')
            self.result.say(words.short_left(left))
            count = len(self.list.rows)
            self.ctx.bus.status.emit('join', f'{texts.STATUS.format(count=count)} {words.about_left(left)}'.rstrip())

    def _over(self):
        self.ctx.bus.status.emit('join', '')
        if self.notes is not None:
            self.notes.end()
        job, problem = self.job, getattr(self.job, 'problem', None)
        for row in self.list.rows:
            row.strip.set_done(0.0, 'waiting')
        if job.state == CANCELLED:
            self.said = ('', texts.STOPPED)
        elif job.result is not None:
            self.made = job.result
            for row in self.list.rows:
                row.strip.set_done(1.0, 'done')
            notes = ' '.join(self.made.notes)
            facts = f'{words.size(self.made.size)}, {words.clock(self.made.seconds)}'
            self.said = ('check', f'{texts.SAVED.format(name=self.made.path.name, facts=facts)} {notes}'.rstrip())
        elif isinstance(problem, plan.ClipProblem) and problem.number < len(self.list.rows):
            row = self.list.rows[problem.number]
            row.fail(problem, min(0.99, (problem.at or 0.0) / (row.look.seconds or 1.0)))
            self.said = ('warning', texts.PROBLEM_AT.format(number=problem.number + 1, problem=problem))
        else:
            self.said = ('warning', str(problem or job.error))
            if isinstance(problem, work.NotTheSame):
                self.may_copy = False
        self._refresh()

    # ----- the page as a whole -----
    def _changed(self, moving: bool = True):
        """Another list, order or size: what was said about the last try is over."""
        self._soon.stop()
        self.said, self.made, self.may_copy = ('', ''), None, True
        for row in self.list.rows:
            row.forget_error()
            if row.ready:
                row.strip.set_done(0.0, 'waiting')
        if moving:
            self._refresh()
        else:
            self._show()
        if self._restored:
            self._remember()

    @contextmanager
    def _moving(self, whole: bool = False):
        """The rows glide, and so does what the two lines above them say; when the list begins or ends, the page goes over from the one
        picture to the other."""
        if whole:
            with moves.change(self):
                yield
            return
        with (moves.change(self.list, lambda: self.list.rows), moves.change(self.command, lambda: moves.parts(self.command)),
              moves.change(self.tools, lambda: moves.parts(self.tools))):
            yield

    def _refresh(self):
        with self._moving():
            self._show()

    def _show(self, every_row: bool = True):
        rows = self.list.rows
        looks = [row.look for row in rows if row.ready]
        clips = [look.clip for look in looks]
        count = len(rows) + len(self._coming)           # also those that are still to come
        complete = len(looks) == count
        if self.size is not None and self.size not in plan.sizes(clips):
            self.size = None
        self.decision = plan.decide(looks, self.size, may_copy=self.may_copy) if complete and len(rows) > 1 else None
        working, stopping = self.working(), self.working() and self.job.token.cancelled
        self.offer.setVisible(self.before is not None and not working)
        self.tools.setVisible(bool(rows))
        self.list.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.whole.setText(texts.WHOLE.format(count=count, length=words.clock(work.seconds_of(looks))) if rows else texts.JOIN_WORDS)
        set_role(self.whole, None if rows else 'dim')
        self._show_size(clips, working)
        self._show_main(working, stopping, complete)
        self._show_said(working, stopping, complete)
        self.list.fixed = working
        for number, row in enumerate(rows, 1) if every_row else ():
            row.set_place(number, len(rows), self.decision.changes[number - 1] if self.decision else '', working)

    def _show_size(self, clips, working: bool):
        several = len(plan.sizes(clips)) > 1 and self.decision is not None
        self.word_as.setVisible(bool(clips))
        self.pick.setVisible(several)
        self.pick.setEnabled(not working)
        self.one_size.setVisible(bool(clips) and not several)
        if clips:
            usual = plan.usual_size(clips)
            self.one_size.setText(texts.SIZE.format(width=usual[0], height=usual[1]))
            if several:
                self.pick.offer(plan.sizes(clips), usual, self.size)

    def _show_main(self, working: bool, stopping: bool, complete: bool):
        rows = self.list.rows
        count = len(rows) + len(self._coming)
        unread = [row.error for row in rows if not row.ready and row.error]
        why = (texts.ADD_TWO if count < 2 else '' if complete else
               texts.SOME_GONE if any(isinstance(error, Gone) for error in unread) else
               texts.NOT_READABLE if unread else texts.STILL_READING)
        joins = texts.JOB_JOIN.format(count=count) if count > 1 else texts.JOIN
        self.main.setText(texts.STOPPING if stopping else texts.STOP if working else joins)
        self.main.setAccessibleName(self.main.text())
        set_action(self.main, working)
        self.main.setEnabled(not stopping if working else not why)
        self.main.setToolTip('' if working else why)

    def _show_said(self, working: bool, stopping: bool, complete: bool):
        sign, text = self.said
        if working:
            sign, text = '', texts.STOPPING if stopping else self._waits
        elif not text and self.decision is not None:
            text = ' '.join((self.decision.why, *self.decision.notes))
        elif not text:
            text = self.main.toolTip()
        self.percent.setVisible(working and not stopping and not self._waits)
        self.result.say(text, [self.made.path] if self.made is not None and not working else (), sign=sign,
                        role=None if sign or working else 'dim')
        self.adders.setVisible(not working)

    def shutdown(self):
        self._restored = False                  # nothing more is written down
        if self.notes is not None:
            self.notes.end()                    # closed by hand: nothing to offer
        self._coming.stop()
        for row in self.list.rows:
            row.release()

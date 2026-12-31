"""The GIFs & frames page: the picture between two narrow columns, and the strip of the whole video under it."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core import fonts, moves, page_texts, safety, theme, timefield, words
from core.encode import damage
from core.errors import Cancelled, MultitoolError
from core.history import History
from core.jobs import CANCELLED
from core.onevideo import OneVideoPage
from core.playback import Picture, Player
from core.proc import CancelToken
from core.result import ResultRow
from core.volume import PageVolume
from core.widgets import add_shortcut, add_undo_keys, button, label, set_action, set_icon, set_role

from . import animate, logic, stills, texts
from .options import Options
from .partstrip import PartStrip

LEFT, RIGHT, BETWEEN = 196, 240, 20         # px: the two columns and the space beside the picture
KEYS_WIDE = 182                             # px: all the keys beside "play"
LOW = 640                                   # px: in a page lower than this the choices take less room
LONG = 3600                                 # s: from here on the clock shows tenths, to fit its column


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    webp = Signal(bool)
    stops = Signal(object, float)       # the clip, where it ends too early
    moved = Signal(float, str)          # percent, words for the bottom bar


@dataclass(frozen=True)
class Outcome:
    said: str
    notes: tuple[str, ...] = ()
    paths: tuple = ()
    wrong: bool = False


class GifsPage(OneVideoPage):
    texts = texts

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.marked: logic.Part | None = None
        self.outcome: Outcome | None = None
        self.history = History(None)            # the marks, for Undo
        self._look = CancelToken()              # stops looking where the video ends
        self._waits = ''                        # what a job says while another video is being made
        self.webp = True                        # until ffmpeg says otherwise
        self.choice = logic.usable(ctx.settings.section('gifs', logic.DEFAULTS))
        self.told = _Told(self)
        self.told.webp.connect(self._found_webp)
        self.told.stops.connect(self._found_end)
        self.told.moved.connect(self._moved)
        self.player = Player(self)
        self.player.moved.connect(self._player_moved)
        self.player.state_changed.connect(self._show_playing)
        self.player.failed.connect(lambda text: self.ctx.bus.message.emit(text))
        self.lay_out(self._work())
        self._shortcuts()
        self._refresh()

    # ----- the parts of the page -----
    def _work(self) -> QWidget:
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        top = QHBoxLayout()
        top.setContentsMargins(theme.SIDE, 10, theme.SIDE, 6)
        top.setSpacing(BETWEEN)
        self.picture = Picture(self.player)
        top.addWidget(self._left())
        top.addWidget(self.picture, 1)
        top.addWidget(self._right())
        layout.addLayout(top, 1)
        self.strip = PartStrip()
        self.strip.went.connect(self._went)
        self.strip.moved.connect(self._edge_moved)
        self.strip.typed.connect(self._typed)
        self.strip.check = lambda side, seconds: '' if self._part_typed(side, seconds) else texts.NO_ROOM
        layout.addWidget(self.strip)
        return outer

    def _left(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(LEFT)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.name = label('', 'name')
        self.facts, self.rate = label('', 'data'), label('', 'data')
        self.another = button(texts.OPEN_ANOTHER, self.choose_file, 'words')
        self.clock = label('', 'clock')
        self.clock.setAccessibleName(texts.NOW)
        keys = QHBoxLayout()
        keys.setSpacing(8)
        self.keys = {}
        for name, icon, slot in ((texts.MARK_BEFORE, 'skip-back', lambda: self._to_mark(-1)),
                                 (texts.FRAME_BACK, 'caret-left', lambda: self.step(-1)),
                                 (texts.PLAY, 'play', self.toggle), (texts.FRAME_ON, 'caret-right', lambda: self.step(1)),
                                 (texts.MARK_AFTER, 'skip-forward', lambda: self._to_mark(1))):
            key = button('', slot, 'icon', name)
            key.setAccessibleName(name)
            set_icon(key, icon, theme.ICON)
            key.setIconSize(QSize(theme.ICON, theme.ICON))
            key.setFixedWidth(30)
            keys.addWidget(key)
            self.keys[icon] = key
        keys.addStretch(1)
        self.volume = PageVolume(self.ctx, self.player, wide=KEYS_WIDE - 34)
        self.start = button(texts.START_HERE, self.start_here, 'line')
        self.end = button(texts.END_HERE, self.end_here, 'line')
        self.clear_mark = button(texts.CLEAR_MARK, self.clear, 'words')
        self.back, self.again = button(page_texts.UNDO, self.undo, 'words'), button(page_texts.REDO, self.redo, 'words')
        more = QHBoxLayout()
        more.setSpacing(12)
        more.addWidget(self.back)
        more.addWidget(self.again)
        more.addStretch(1)
        for item, space in ((self.name, 4), (self.facts, 2), (self.rate, 8), (self.another, 0), (None, 0), (self.clock, 6),
                            (keys, 0), (self.volume, 10), (self.start, 6), (self.end, 4), (self.clear_mark, 0), (more, 0)):
            if item is None:
                column.addStretch(1)
            elif item in (keys, more):
                column.addLayout(item)
            else:
                column.addWidget(item)
            column.addSpacing(space)
        return side

    def _right(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(RIGHT)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.options = Options(self.choice)
        self.options.changed.connect(self._chosen)
        self.note = label('', 'dim', wrap=True)
        self.result = ResultRow(self.ctx.bus, 'gifs')
        self.make = button(texts.MAKE_GIF, self.press, 'main')
        column.addWidget(self.options)
        column.addStretch(1)
        column.addWidget(self.note)
        column.addWidget(self.result)
        column.addSpacing(6)
        column.addWidget(self.make)
        return side

    def _shortcuts(self):
        for keys, slot, what, shown_on in (
                ('Space', self.toggle, texts.PLAY, self.keys['play']), ('Left', lambda: self.step(-1), texts.FRAME_BACK, self.keys['caret-left']),
                ('Right', lambda: self.step(1), texts.FRAME_ON, self.keys['caret-right']),
                ('Shift+Left', lambda: self._go(self.player.position - 1), texts.SECOND_BACK, None),
                ('Shift+Right', lambda: self._go(self.player.position + 1), texts.SECOND_ON, None),
                ('Up', lambda: self._to_mark(-1), texts.MARK_BEFORE, self.keys['skip-back']),
                ('Down', lambda: self._to_mark(1), texts.MARK_AFTER, self.keys['skip-forward']),
                ('I', self.start_here, texts.START_HERE, self.start), ('O', self.end_here, texts.END_HERE, self.end),
                ('Ctrl+O', self.choose_file, texts.CHOOSE_TITLE, self.another), ('Ctrl+S', self._make_key, texts.MAKE_KEY, None)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)
        self.volume.add_keys(self, up_down=False)
        add_undo_keys(self, self.undo, self.redo, self.back, self.again)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.options.be_close(self.height() < LOW)

    # ----- opening -----
    def show_clip(self, clip):
        self._look.cancel()
        self._look = CancelToken()
        self.clip, self.marked, self.outcome = clip, None, None
        self.history.start(None)
        video = clip.video
        self.name.setText(self.name.fontMetrics().elidedText(clip.path.name, Qt.TextElideMode.ElideMiddle, LEFT - 4))
        self.name.setToolTip(clip.path.name)
        self.facts.setText(texts.FACTS.format(width=video.width, height=video.height, length=words.clock(clip.seconds)))
        self.rate.setText(texts.RATE.format(rate=f'{float(video.fps):.4g}') if video.fps else '')
        self.rate.setToolTip('')
        set_role(self.rate, 'data')
        self.strip.set_clip(clip, logic.length(clip))
        self.volume.set_possible(bool(clip.audio))
        self.player.open(clip)
        self._player_moved(0.0)
        self.stack.setCurrentIndex(1)
        self._look_for_webp()
        self._look_for_the_end()
        self._refresh()

    def _look_for_the_end(self):
        clip, token = self.clip, self._look

        def look():
            try:
                if (stop := damage.stops_at(clip, token)) is not None:
                    self.told.stops.emit(clip, stop)
            except (Cancelled, MultitoolError, OSError, RuntimeError):      # (RuntimeError: the window is gone)
                pass
        threading.Thread(target=look, name='frames-end', daemon=True).start()

    def _found_end(self, clip, stop: float):
        """Half a download names its whole length: only what is there can be used."""
        if clip is not self.clip or self.working():
            return
        self.clip = logic.ends_at(clip, stop)
        if self.marked is not None:
            part = logic.Part(self.marked.start, min(self.marked.end, stop))
            self.marked = part if part.seconds >= logic.SHORTEST_PART else None
            self.history.change(self.marked)
        time = words.clock(stop, 0)
        self.rate.setText(texts.STOPS.format(time=time))
        self.rate.setToolTip(texts.STOPS_TIP.format(time=time))
        set_role(self.rate, 'warning')
        self._refresh()

    def _look_for_webp(self):
        def look():
            try:
                found = animate.can_make(logic.WEBP)
            except (MultitoolError, OSError):
                found = True                        # making it will say what is wrong
            try:
                self.told.webp.emit(found)
            except RuntimeError:                    # the window is gone
                pass
        threading.Thread(target=look, name='frames-engine', daemon=True).start()

    def _found_webp(self, found: bool):
        self.webp = found
        self._refresh()

    # ----- moving about -----
    def toggle(self):
        if self.clip is not None:
            self.player.toggle()

    def step(self, frames: int):
        if self.clip is not None:
            self.player.pause()
            self.player.step(frames)

    def _go(self, seconds: float, exact: bool = True):
        if self.clip is not None:
            self.player.seek(min(self.clip.seconds, max(0.0, seconds)), exact=exact)

    def _part(self) -> logic.Part:
        return logic.part_for(self.clip, self.choice['mode'], self.marked)

    def _to_mark(self, way: int):
        if self.clip is None:
            return
        self.player.pause()
        now = self.player.position
        part = self._part()
        marks = sorted({0.0, part.start, part.end, logic.length(self.clip)})
        if way < 0:
            self._go(max((mark for mark in marks if mark < now - 0.02), default=0.0))
        else:
            self._go(min((mark for mark in marks if mark > now + 0.02), default=marks[-1]))

    def _went(self, seconds: float, dragging: bool):
        self._go(seconds, exact=not dragging)

    def _player_moved(self, seconds: float):
        self.strip.set_now(seconds)
        length = logic.length(self.clip) if self.clip else 0.0
        self.clock.setText(words.clock(seconds, 1 if length >= LONG else 2))

    def _show_playing(self, playing: bool):
        key = self.keys['play']
        set_icon(key, 'pause' if playing else 'play', theme.ICON)
        key.setAccessibleName(texts.PAUSE if playing else texts.PLAY)

    # ----- the part -----
    def _here(self) -> float:
        return logic.snapped(self.clip, self.player.position)

    def start_here(self):
        if self.clip is not None and not self.working():
            self._mark(logic.mark_start(self.clip, self.choice['mode'], self.marked, self._here()))

    def end_here(self):
        if self.clip is not None and not self.working():
            self._mark(logic.mark_end(self.clip, self.choice['mode'], self.marked, self._here()))

    def clear(self):
        if not self.working():
            self.marked = None
            self._changed()

    def _mark(self, part):
        if part is not None:
            self.marked = part
            self._changed()

    def _edge_moved(self, side: str, seconds: float, dragging: bool):
        if self.clip is None or self.working():
            return
        part = logic.moved(self.clip, self._part(), side, logic.snapped(self.clip, seconds))
        self.marked = part
        self._go(part.start if side == 'start' else part.end, exact=not dragging)
        self._changed(side)
        if not dragging:
            self.history.settle()

    def _part_typed(self, side: str, seconds: float):
        return logic.typed(self.clip, self._part(), side, logic.snapped(self.clip, seconds))

    def _typed(self, side: str, seconds: float):
        if self.clip is None or self.working():
            return
        part = self._part_typed(side, seconds)
        if part is None:
            self.ctx.bus.message.emit(texts.NO_ROOM)
            self._refresh()                 # the time that was there is shown again
            return
        self._mark(part)
        self._go(part.start if side == 'start' else part.end)

    def undo(self):
        self._go_back(self.history.can_undo, self.history.undo)

    def redo(self):
        self._go_back(self.history.can_redo, self.history.redo)

    def _go_back(self, can: bool, step):
        if can and self.clip is not None and not self.working():
            self.marked = step()            # (None is a state too: nothing marked)
            self.outcome = None
            self._refresh()

    # ----- the choices -----
    def _chosen(self, key: str, value):
        if self.choice.get(key) == value:
            return
        self.choice[key] = value
        if key != 'limit' or logic.read_limit(value) is not False:
            self.ctx.settings.update_section('gifs', **{key: value})
        self._changed()

    def _changed(self, joins=None):
        """The marks or the choices are other ones. ``joins``: changes of the marks that are one step for Undo."""
        self.outcome = None
        self.history.change(self.marked, joins)
        self._refresh()

    def _kind(self) -> str:
        return self.choice['format'] if self.webp else logic.GIF

    def _rate(self) -> float:
        return logic.rate_for(self._kind(), self.choice['rate'], self.clip)

    def _box(self) -> int:
        box = self.choice['size']
        longest = max(self.clip.video.width, self.clip.video.height)
        return box if box < longest else 0

    def _plan(self) -> tuple[str, str, list[float]]:
        """(what will come out, why it cannot be made or '', where pictures will be taken)."""
        choice, mode, part = self.choice, self.choice['mode'], self._part()
        video = self.clip.video
        what = texts.THE_PART if self.marked is not None else texts.THE_VIDEO
        if part.seconds < logic.SHORTEST_PART:
            return '', texts.TOO_SHORT, []
        if mode == logic.ANIMATION:
            if logic.read_limit(choice['limit']) is False:
                return '', texts.LIMIT_WRONG, []
            if part.seconds > logic.LONGEST_ANIMATION + 0.01:
                return '', texts.TOO_LONG.format(most=words.clock(logic.LONGEST_ANIMATION)), []
            width, height = logic.size_for(self.clip, self._box())
            count = logic.frame_count(part.seconds, self._rate())
            return texts.NOTE_ANIMATION.format(count=count, width=width, height=height), '', []
        if mode == logic.SHEET:
            times = logic.sheet_times(self.clip, part, choice['across'], choice['down'])
            layout = logic.sheet_layout(self.clip, len(times), choice['across'])
            return texts.NOTE_SHEET.format(count=len(times), what=what, width=layout.width, height=layout.height), '', times
        if choice['which'] == logic.THIS_FRAME:
            return texts.NOTE_FRAME.format(width=video.width, height=video.height), '', []
        count = max(1, len(logic.still_times(part, choice['every'])))
        if count > logic.MOST_STILLS:
            return '', texts.TOO_MANY.format(count=count, most=logic.MOST_STILLS), []
        times = logic.still_times(part, choice['every'])
        return texts.NOTE_STILLS.format(count=count, what=what), '', times

    def _action_words(self) -> str:
        choice = self.choice
        if choice['mode'] == logic.ANIMATION:
            return texts.MAKE_GIF if self._kind() == logic.GIF else texts.MAKE_WEBP
        if choice['mode'] == logic.SHEET:
            return texts.MAKE_SHEET
        if choice['which'] == logic.THIS_FRAME or self.clip is None:
            return texts.SAVE_FRAME
        return texts.SAVE_STILLS.format(count=len(logic.still_times(self._part(), choice['every'])))

    # ----- making -----
    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        elif problem := timefield.unsettled(self):
            self.ctx.bus.message.emit(problem)
        elif self.clip is not None and not self._plan()[1]:
            self._make()

    def _make_key(self):
        """Ctrl+S makes it; it never stops what is being made."""
        if not self.working():
            self.press()

    def _make(self):
        self.player.pause()
        fonts.load()                        # the sheet draws with them on its own thread
        clip, part, choice, mode = self.clip, self._part(), dict(self.choice), self.choice['mode']
        root, told = safety.output_folder(), self.told
        self.outcome = None
        if mode == logic.ANIMATION:
            spec = animate.Spec(self._kind(), part, self._box(), self._rate(), choice['loop'], logic.read_limit(choice['limit']))
            title = texts.JOB_GIF if spec.kind == logic.GIF else texts.JOB_WEBP

            def work(job):
                def progress(percent, left, attempt):
                    said = (texts.STATUS_AGAIN.format(number=attempt) if attempt > 1 else
                            texts.STATUS_ANIMATION.format(kind=logic.FORMAT_NAMES[spec.kind]))
                    job.report(percent)
                    told.moved.emit(percent, f'{said} {words.about_left(left)}'.rstrip())
                told.moved.emit(0.0, texts.STATUS_ANIMATION.format(kind=logic.FORMAT_NAMES[spec.kind]))
                return animate.make(job, clip, spec, self.ctx.guard(root), logic.stem(clip), progress=progress)
        elif mode == logic.SHEET:
            title = texts.JOB_SHEET

            def work(job):
                def moved(number, count):
                    told.moved.emit(number / count * 90, texts.STATUS_SHEET.format(number=number, count=count))
                return stills.save_sheet(job, clip, part, choice['across'], choice['down'], choice['picture'],
                                         self.ctx.guard(root), moved=moved)
        else:
            times = ([self.player.position] if choice['which'] == logic.THIS_FRAME
                     else logic.still_times(part, choice['every']))
            title = texts.JOB_STILLS.format(count=len(times))

            def work(job):
                def moved(number, count):
                    told.moved.emit(number / count * 100, texts.STATUS_STILLS.format(number=number, count=count))
                return stills.save_stills(job, clip, times, choice['picture'], self.ctx.guard(root), moved=moved)
        self._waits = ''
        self.job = job = self.ctx.jobs.submit(title, texts.TITLE, work, on_done=lambda result: self._done(job, mode, result),
                                              heavy=mode == logic.ANIMATION, start=False)      # (a few pictures need not wait)
        job.changed.connect(self._turn)
        job.start()
        self._refresh()

    def _turn(self):
        """Another video is being made: this one waits until that is over, and says so."""
        waits = self.job.message if self.working() and self.job.waiting else ''
        if waits != self._waits:
            self._waits = waits
            self.ctx.bus.status.emit('gifs', waits)
            self._refresh()

    def _moved(self, percent: float, said: str):
        if self.working() and not self._waits:
            self.strip.show_working(percent)
            self.ctx.bus.status.emit('gifs', said)

    def _done(self, job, mode: str, result):
        if job is not self.job:
            return
        self.ctx.bus.status.emit('gifs', '')
        self._waits = ''
        if result is not None:
            self.outcome = self._said(mode, result)
        elif job.state == CANCELLED:
            self.outcome = Outcome(texts.STOPPED)
        elif job.error:
            self.outcome = Outcome(job.error, wrong=True)
        self._refresh()

    def _said(self, mode: str, result) -> Outcome:
        if mode == logic.ANIMATION:
            said = texts.DONE_ANIMATION.format(size=words.size(result.size), width=result.width, height=result.height,
                                               length=words.clock(result.seconds, 1))
            return Outcome(said, result.notes, (result.path,))
        if mode == logic.SHEET:
            return Outcome(texts.DONE_SHEET.format(size=words.size(Path(result).stat().st_size)), paths=(result,))
        return Outcome(texts.DONE_STILLS.format(count=len(result)), paths=tuple(result))

    # ----- the look of it all -----
    def _gliding(self) -> list:
        """Where a change is seen as a movement. The strip only while nothing plays: its line must not stand still."""
        return [self.name.parentWidget(), self.make.parentWidget(), *([] if self.player.playing else [(self.strip, ())])]

    @moves.gliding(_gliding)
    def _refresh(self):
        working = self.working()
        self.options.show_choice(self.choice, self.clip, self.webp)
        note, wrong, marks = self._plan() if self.clip is not None else ('', '', [])
        outcome = self.outcome
        self.note.setText(self._waits or wrong or note)
        set_role(self.note, 'warning' if wrong else 'dim')
        self.note.setVisible(outcome is None and bool(wrong or note))
        if outcome is not None:
            self.result.say('\n'.join([outcome.said, *outcome.notes]), outcome.paths, sign='warning' if outcome.wrong else None)
        else:
            self.result.say()
        if self.clip is not None:
            self.strip.show_part(self._part(), marks)
        if not working:
            self.strip.show_working(None)
        stopping = working and self.job.token.cancelled
        set_action(self.make, working)
        self.make.setText(texts.STOPPING if stopping else texts.STOP if working else self._action_words())
        self.make.setEnabled(not stopping if working else self.clip is not None and not wrong)
        self.make.setToolTip(wrong if wrong and not working else '')
        for item in (self.start, self.end, self.options, self.another, self.clear_mark):
            item.setEnabled(not working)
        self.clear_mark.setVisible(self.marked is not None)
        self.back.setEnabled(not working and self.history.can_undo)
        self.again.setEnabled(not working and self.history.can_redo)

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def shutdown(self):
        self._look.cancel()
        self.strip.release()
        self.player.close()

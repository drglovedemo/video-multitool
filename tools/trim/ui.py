"""The Trim page: the picture between two narrow columns, and the strip of the whole video under it."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from core import media, moves, page_texts, safety, theme, timefield, words
from core.encode import damage, limits
from core.errors import Cancelled, MultitoolError
from core.history import History
from core.jobs import CANCELLED
from core.onevideo import OneVideoPage
from core.playback import Picture, Player
from core.proc import CancelToken
from core.result import ResultRow
from core.volume import PageVolume
from core.widgets import (Pick, Segmented, add_shortcut, add_undo_keys, button, confirm, keep_until_closed, label, set_action, set_icon,
                          set_role)

from . import logic, texts
from .cutstrip import CutStrip
from .split_window import SplitWindow

LEFT, RIGHT, BETWEEN = 196, 190, 20         # px: the two columns and the space beside the picture
LIMIT_WIDTH = 92                            # px: the box for "Fit under"
FOLDER = 'Trimmed'
ROOMY = 560                                 # px: from this height on the name may take three lines, and the volume a line of its own
KEYS_APART, KEYS_WIDE = 8, 182              # px: between the keys beside "play", and all of them
LONG = 3600                                 # s: from here on the clock shows tenths, to fit its column


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    keyframes = Signal(object, object)      # the clip, its key frames (a list)
    stops = Signal(object, float)           # the clip, where it ends too early
    moved = Signal(object, float, object)   # the part's number (None: one video of all), percent, seconds left


class TrimPage(OneVideoPage):
    texts = texts

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.parts = logic.Parts(0.0)
        self.keyframes: list[float] | None = None       # None: still looking
        self.outcome = None
        self.history = History(())                      # the marks, for Undo
        self.way = logic.SEPARATE
        self.stops: float | None = None                 # where a file that was cut off really ends
        self._waits = ''                                # what a job says while another video is being made
        self._look = CancelToken()                      # stops looking through the video
        self._saved_parts: list = []                    # the parts as they were last saved
        self.told = _Told(self)
        self.told.keyframes.connect(self._found_keyframes)
        self.told.stops.connect(self._found_end)
        self.told.moved.connect(self._saving)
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
        top.setContentsMargins(theme.SIDE, 18, theme.SIDE, 14)
        top.setSpacing(BETWEEN)
        self.picture = Picture(self.player)
        top.addWidget(self._left())
        top.addWidget(self.picture, 1)
        top.addWidget(self._right())
        layout.addLayout(top, 1)
        self.strip = CutStrip()
        self.strip.went.connect(self._went)
        self.strip.moved.connect(self._edge_moved)
        self.strip.typed.connect(self._typed)
        self.strip.check = self._cannot
        self.strip.removed.connect(self.remove)
        layout.addWidget(self.strip)
        return outer

    def _left(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(LEFT)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.name = label('', 'name', wrap=True)
        self.name.setMaximumHeight(60)
        self.facts, self.rate = label('', 'data'), label('', 'data')
        self.another = button(texts.OPEN_ANOTHER, self.choose_file, 'words')
        self.clock = label('', 'clock')
        self.clock.setAccessibleName(texts.NOW)
        self.key_row = keys = QHBoxLayout()
        keys.setSpacing(KEYS_APART)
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
        self.volume = PageVolume(self.ctx, self.player, wide=KEYS_WIDE - 34, gives_way=True)
        self.start = button(texts.START_HERE, self.start_here, 'line')
        self.end = button(texts.END_HERE, self.end_here, 'line')
        self.back, self.again = button(page_texts.UNDO, self.undo, 'words'), button(page_texts.REDO, self.redo, 'words')
        self.split = button(texts.SPLIT, self.ask_split, 'words', texts.SPLIT_TIP)
        more = QHBoxLayout()
        more.setSpacing(12)
        more.addWidget(self.back)
        more.addWidget(self.again)
        more.addStretch(1)
        more.addWidget(self.split)
        for item, space in ((self.name, 4), (self.facts, 2), (self.rate, 4), (self.another, 0), (None, 0), (self.clock, 6),
                            (keys, 0), (self.volume, 10), (self.start, 6), (self.end, 4), (more, 0)):
            if item is None:
                column.addStretch(1)
            elif item in (keys, more):
                column.addLayout(item)
            else:
                column.addWidget(item)
            column.addSpacing(space)
        self.column = column
        return side

    def _place_volume(self):
        """In a low window there is no room for its line under the keys: the speaker stands beside them and the line opens over it."""
        low = self.height() < ROOMY
        if low != self.volume.small:
            self.volume.be_small(low, self)
            self.key_row.setSpacing(2 if low else KEYS_APART)
            if low:
                self.key_row.addWidget(self.volume)
            else:
                self.column.insertWidget(self.column.indexOf(self.key_row) + 2, self.volume)       # (after the key row's own space)

    def _right(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(RIGHT)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        saved = self.ctx.settings.section('trim', logic.DEFAULTS).get('how')
        self._how = saved if saved in texts.HOWS else logic.EXACT
        self.how = Segmented(list(texts.HOWS.items()), self._how, big=True)
        self.how.setAccessibleName(texts.HOW)
        self.how.setToolTip(texts.HOW)
        self.how.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)          # as wide as the boxes round it
        self.how.on_change(self._how_changed)
        self.becomes = Pick(texts.WAYS, texts.WAY, self.way, texts.WAY_TIPS)
        self.becomes.picked.connect(self._way_changed)
        self.limit = QLineEdit()
        self.limit.setPlaceholderText(texts.LIMIT_HINT)
        self.limit.setAccessibleName(texts.LIMIT)
        self.limit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.limit.setFixedSize(LIMIT_WIDTH, theme.KEY)
        self.limit.textChanged.connect(lambda _text: self._changed())
        self.limit_row = QWidget()
        line = QHBoxLayout(self.limit_row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        said = label(texts.LIMIT, 'dim')
        said.setBuddy(self.limit)
        line.addWidget(said, 1)
        line.addWidget(self.limit)
        self.note = label('', 'dim', wrap=True)
        self.result = ResultRow(self.ctx.bus, 'trim')
        self.save = button(texts.SAVE_NONE, self.press, 'main')
        column.addWidget(self.becomes)
        column.addSpacing(8)
        column.addWidget(self.how)
        column.addSpacing(8)
        column.addWidget(self.limit_row)
        column.addSpacing(10)
        column.addWidget(self.note)
        column.addStretch(1)
        column.addWidget(self.result)
        column.addSpacing(10)
        column.addWidget(self.save)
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
                ('Delete', self.remove_here, texts.REMOVE_HERE, None),
                ('Ctrl+O', self.choose_file, texts.CHOOSE_TITLE, self.another), ('Ctrl+S', self._save_key, texts.SAVE_NONE, None)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)
        self.volume.add_keys(self, up_down=False)
        add_undo_keys(self, self.undo, self.redo, self.back, self.again)

    # ----- opening -----
    def saving(self) -> bool:
        return self.working()

    def unsaved(self) -> bool:
        return self.clip is not None and len(self.parts) > 0 and self.parts.all != self._saved_parts

    def keeps(self) -> str | None:
        given_up = not self.unsaved() or confirm(self, texts.OTHER_TITLE, texts.OTHER_QUESTION, yes=texts.OTHER_YES)
        return None if given_up else texts.OTHER_KEPT

    def show_clip(self, clip):
        self._look.cancel()
        self._look = CancelToken()
        self.clip, self.keyframes, self.outcome = clip, None, None
        self.parts = logic.Parts(clip.seconds)
        self.history.start(())
        self._saved_parts, self.stops = [], None
        video = clip.video
        self._show_name()
        self.name.setToolTip(clip.path.name)
        self.facts.setText(f'{video.width}×{video.height}  {words.clock(clip.seconds)}')
        self.rate.setText(texts.RATE.format(rate=f'{float(video.fps):.4g}') if video.fps else '')
        self.rate.setToolTip('')
        set_role(self.rate, 'data')
        self.strip.set_clip(clip)
        self.volume.set_possible(bool(clip.audio))
        self.player.open(clip)
        self._player_moved(0.0)
        self.stack.setCurrentIndex(1)
        self._look_for_keyframes()
        self._refresh()

    def _show_name(self):
        """In as many lines as there is room for under it; the middle of a longer one goes, and the tooltip has it whole."""
        lines = 3 if self.height() >= ROOMY else 2
        wide = round(LEFT * (lines - 0.3))
        self.name.setText(self.name.fontMetrics().elidedText(self.clip.path.name, Qt.TextElideMode.ElideMiddle, wide))

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._place_volume()
        if self.clip is not None:
            self._show_name()

    def _look_for_keyframes(self):
        clip, token = self.clip, self._look

        def look():
            try:
                found = media.keyframes(clip.path, clip.video.index, cancel=token)
            except Cancelled:
                return
            except (MultitoolError, OSError):
                found = []
            try:
                self.told.keyframes.emit(clip, found)
                stop = damage.stops_at(clip, token)
                if stop is not None:
                    self.told.stops.emit(clip, stop)
            except (Cancelled, MultitoolError, OSError, RuntimeError):      # (RuntimeError: the window is gone)
                pass
        threading.Thread(target=look, name='frames-key', daemon=True).start()

    def _found_keyframes(self, clip, found):
        if clip is self.clip:
            self.keyframes = found
            self._refresh()

    def _found_end(self, clip, stop: float):
        """Half a download names its whole length: parts can only be marked where there is something to see."""
        if clip is not self.clip or self.saving():
            return
        self.stops = self.parts.length = stop
        kept = [logic.Part(part.start, min(part.end, stop)) for part in self.parts if part.start + logic.SHORTEST <= stop]
        self.parts.all = kept
        self.history.change(tuple(kept))
        time = words.clock(stop, 0)
        self.rate.setText(texts.STOPS.format(time=time))
        self.rate.setToolTip(texts.STOPS_TIP.format(time=time))
        set_role(self.rate, 'warning')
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

    def _to_mark(self, way: int):
        if self.clip is not None:
            self.player.pause()
            now = self.player.position
            self._go(self.parts.mark_before(now) if way < 0 else self.parts.mark_after(now))

    def _went(self, seconds: float, dragging: bool):
        self._go(seconds, exact=not dragging)

    def _player_moved(self, seconds: float):
        self.strip.set_now(seconds)
        self._show_clock(seconds)

    def _show_clock(self, seconds: float):
        self.clock.setText(words.clock(seconds, 1 if self.parts.length >= LONG else 2))

    def _show_playing(self, playing: bool):
        key = self.keys['play']
        set_icon(key, 'pause' if playing else 'play', theme.ICON)
        key.setAccessibleName(texts.PAUSE if playing else texts.PLAY)

    # ----- parts -----
    def _here(self) -> float:
        return logic.nearest_frame(self.clip, self.player.position)

    def start_here(self):
        if self.clip is not None and not self.saving():
            self.parts.start_here(self._here())
            self._changed()

    def end_here(self):
        if self.clip is not None and not self.saving():
            self.parts.end_here(self._here())
            self._changed()

    def remove(self, number: int):
        if not self.saving() and number < len(self.parts):
            self.parts.remove(number)
            self._changed()

    def remove_here(self):
        if self.clip is not None and (number := self.parts.at(self.player.position)) is not None:
            self.remove(number)

    def _edge_moved(self, number: int, side: str, seconds: float, dragging: bool):
        if self.saving():
            self._refresh()             # what is being saved stays as it is; the edge goes back
        elif self.parts.move(number, **{side: logic.nearest_frame(self.clip, seconds)}):
            part = self.parts[number]
            self._go(part.start if side == 'start' else part.end, exact=not dragging)
            self._changed((number, side))
        if not dragging:
            self.history.settle()

    def _put(self, parts, number: int, side: str, seconds: float) -> int | None:
        return parts.put(number, side, min(logic.nearest_frame(self.clip, seconds), self.parts.length))

    def _cannot(self, number: int, side: str, seconds: float) -> str:
        """Why this time cannot be typed, or ''."""
        if number >= len(self.parts):
            return ''
        tried = logic.Parts(self.parts.length)
        tried.all = list(self.parts)
        return texts.TAKEN if self._put(tried, number, side, seconds) is None else ''

    def _typed(self, number: int, side: str, seconds: float):
        if self.saving() or number >= len(self.parts):
            return
        if (number := self._put(self.parts, number, side, seconds)) is None:
            self.ctx.bus.message.emit(texts.TAKEN)
            self._refresh()                 # the time that was there is shown again
            return
        self._go(self.parts[number].start if side == 'start' else self.parts[number].end)
        self._changed()

    def _changed(self, joins=None):
        """The marks or the choices are other ones. ``joins``: changes of the marks that are one step for Undo."""
        self.outcome = None
        self.history.change(tuple(self.parts), joins)
        self._refresh()

    def undo(self):
        self._go_back(self.history.undo)

    def redo(self):
        self._go_back(self.history.redo)

    def _go_back(self, step):
        if self.clip is not None and not self.saving() and (marks := step()) is not None:
            self.parts.all = list(marks)
            self.outcome = None
            self._refresh()

    def ask_split(self):
        if self.clip is None or self.saving():
            return
        self.player.pause()
        window = SplitWindow(self.clip, self.parts.length, bool(len(self.parts)), self)
        window.go.connect(self._split)
        keep_until_closed(window).open()

    def _split(self, pieces: list):
        if self.saving():
            return
        self.parts.all = list(pieces)
        if self.way == logic.CUT_OUT:           # everything is marked: nothing would be left
            self.way = logic.SEPARATE
            self.becomes.set_value(self.way)
        self._changed()

    # ----- the choices -----
    def _how_changed(self, how: str):
        self._how = how
        self.ctx.settings.update_section('trim', how=how)
        self._changed()

    def _way_changed(self, way: str):
        self.way = way
        self._changed()

    def _lossless(self) -> bool:
        """One video of several parts is always made anew."""
        return self._how == logic.LOSSLESS and self.way == logic.SEPARATE

    def _wanted(self) -> list:
        return logic.wanted(self.parts, self.way, self.parts.length)

    def _limit(self) -> int | None | bool:
        return None if self._lossless() else logic.read_limit(self.limit.text())

    # ----- saving -----
    def press(self):
        if self.saving():
            self.job.cancel()
            self._refresh()
        elif problem := timefield.unsettled(self):
            self.ctx.bus.message.emit(problem)
        elif self.save.isEnabled():
            self._save()

    def _save_key(self):
        """Ctrl+S saves; it never stops what is being saved."""
        if not self.saving():
            self.press()

    def _save(self):
        self.player.pause()
        clip, marked, parts, way, limit = self.clip, list(self.parts), self._wanted(), self.way, self._limit()
        how = logic.LOSSLESS if self._lossless() else logic.EXACT
        keyframes, root, told, made, whole = self.keyframes, safety.output_folder(), self.told, [], []

        def work(job):
            guard = self.ctx.guard(root)
            if way != logic.SEPARATE:
                whole.append(logic.save_together(job, clip, parts, way, guard, FOLDER, told.moved.emit, limit))
                return whole[0]
            return logic.save(job, clip, parts, how, keyframes, guard, FOLDER, told.moved.emit, made, limit)
        self.outcome, self._waits = None, ''
        self.job = self.ctx.jobs.submit(
            texts.JOB.format(count=len(parts)) if way == logic.SEPARATE else texts.JOB_TOGETHER, texts.TITLE, work,
            on_done=lambda outcome: self._saved(outcome or (whole[0] if whole else self._cut_short(made, way)), marked,
                                                len(parts) if way == logic.SEPARATE else 1),
            heavy=True, start=False)
        self.job.changed.connect(self._turn)
        self.job.start()
        self._refresh()

    def _turn(self):
        """Another video is being made: this one waits until that is over, and says so."""
        waits = self.job.message if self.saving() and self.job.waiting else ''
        if waits != self._waits:
            self._waits = waits
            self.ctx.bus.status.emit('trim', waits)
            self._refresh()

    def _saving(self, number: int | None, percent: float, left):
        if self.saving() and not self._waits:
            self.strip.show_working((number, percent))
            self.ctx.bus.status.emit('trim', logic.line(number, len(self.parts), left))

    def _cut_short(self, made: list, way: str):
        """What there is to say after a Stop, or after an error that nobody expected: that one ends the whole work, not only its part."""
        if self.job.state != CANCELLED and self.job.error:
            return logic.Outcome((*made, MultitoolError(self.job.error)), way if made else logic.TOGETHER)        # nothing saved: the reason is enough
        return logic.Outcome(tuple(made)) if made or self.job.state == CANCELLED else None

    def _saved(self, outcome, marked: list, files: int):
        """``outcome``: also after a Stop, with the parts that were saved before it, if any. ``files``: how many there should be."""
        self.ctx.bus.status.emit('trim', '')
        self.outcome, self._waits = outcome, ''
        if outcome is not None and len(outcome.saved) == files:
            self._saved_parts = marked
        self._refresh()

    # ----- the look of it all -----
    def _gliding(self) -> list:
        """Where a change is seen as a movement. The strip only while nothing plays: its line must not stand still."""
        return [self.save.parentWidget(), *([] if self.player.playing else [(self.strip, ())])]

    @moves.gliding(_gliding)
    def _refresh(self):
        saving, count, lossless = self.saving(), len(self.parts), self._lossless()
        looking = lossless and self.clip is not None and self.keyframes is None
        nowhere = lossless and self.keyframes == []
        limit, wanted = self._limit(), self._wanted()
        nothing_left = bool(count) and not wanted
        self._show_choices(lossless, limit)
        if self.clip is not None:
            starts = [logic.real_start(self.clip, part, self.keyframes) if lossless else None for part in self.parts]
            self.strip.set_parts(self.parts, [start if start is not None and abs(start - part.start) > logic.SAME else None
                                              for part, start in zip(self.parts, starts)], self.way)
        if not saving:
            self.strip.show_working(None)
        stopping = saving and self.job.token.cancelled
        set_action(self.save, saving)
        self.save.setText(texts.STOPPING if stopping else texts.STOP if saving else texts.SAVE_NONE if not count else
                          texts.SAVE.format(count=count) if self.way == logic.SEPARATE else texts.SAVE_TOGETHER)
        wrong = (texts.MARK_FIRST if not count else texts.NOTHING_LEFT if nothing_left else texts.LIMIT_WRONG if limit is False else '')
        self.save.setEnabled(not stopping if saving else not wrong and not looking and not nowhere)
        self.save.setToolTip('' if saving else wrong)
        for item in (self.start, self.end, self.how, self.another, self.becomes, self.limit, self.split):
            item.setEnabled(not saving)
        self.back.setEnabled(not saving and self.history.can_undo)
        self.again.setEnabled(not saving and self.history.can_redo)
        self._show_note(lossless, looking, nowhere, limit, nothing_left)
        self._show_result()

    def _show_choices(self, lossless: bool, limit):
        """One video is made anew whatever is chosen: Exact shows as chosen then, and the choice made before comes back with separate files."""
        shown, last = logic.LOSSLESS if lossless else logic.EXACT, self.how.buttons[logic.LOSSLESS]
        if self.how.value() != shown:
            self.how.group.blockSignals(True)
            self.how.set_value(shown)
            self.how.group.blockSignals(False)
        last.setEnabled(self.way == logic.SEPARATE)
        last.setToolTip('' if self.way == logic.SEPARATE else texts.ONLY_EXACT)
        self.limit_row.setVisible(not lossless)
        if bool(self.limit.property('error')) != (limit is False):
            self.limit.setProperty('error', limit is False)
            self.limit.style().unpolish(self.limit)
            self.limit.style().polish(self.limit)
        self.limit.setToolTip(texts.LIMIT_WRONG if limit is False else texts.LIMIT_TIP.format(email=limits.EMAIL_MB))

    def _show_note(self, lossless: bool, looking: bool, nowhere: bool, limit, nothing_left: bool):
        if lossless:
            said = texts.LOSSLESS_LOOKING if looking else texts.LOSSLESS_NONE if nowhere else texts.LOSSLESS_NOTE
        elif nothing_left or limit is False:
            said = texts.NOTHING_LEFT if nothing_left else texts.LIMIT_WRONG
        else:
            first = {logic.SEPARATE: texts.EXACT_NOTE, logic.TOGETHER: texts.TOGETHER_NOTE, logic.CUT_OUT: texts.CUT_OUT_NOTE}[self.way]
            said = f'{first} {texts.MADE_ANEW if limit is None else texts.MADE_TO_FIT.format(size=words.size(limit))}'
        self.note.setText(said)
        set_role(self.note, 'warning' if nowhere or nothing_left or (limit is False and not lossless) else 'dim')
        self.note.setVisible(self.outcome is None)          # the result takes its place

    def _show_result(self):
        outcome = self.outcome
        problems = outcome.problems if outcome and outcome.way == logic.SEPARATE else []
        saved = outcome.saved if outcome else []
        said = [texts.PROBLEM.format(number=number, reason=error) for number, error in problems[:2]]
        notes = list(dict.fromkeys(note for one in saved for note in one.notes))
        if outcome is not None:
            self.result.say('\n'.join([logic.summary(outcome), *said, *notes[:2]]), [one.path for one in saved],
                            sign='warning' if outcome.problems else None)
        elif self._waits:
            self.result.say(self._waits, role='dim')
        else:
            self.result.say(texts.MARK_FIRST if self.clip is not None and not len(self.parts) else '', role='dim')

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def has_unsaved(self) -> bool:
        return self.unsaved()

    def can_close(self) -> bool:
        """Asked before the app closes. Parts being saved right now are asked about by the window, as every job is."""
        return self.saving() or not self.unsaved() or confirm(self, texts.CLOSE_TITLE, texts.OTHER_QUESTION, yes=texts.CLOSE_YES,
                                                              no=texts.CLOSE_NO)

    def shutdown(self):
        self._look.cancel()
        self.strip.release()
        self.player.close()

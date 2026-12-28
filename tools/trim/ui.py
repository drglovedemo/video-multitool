"""The Trim page: the picture between two narrow columns, and the strip of the whole video under it."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core import media, moves, safety, theme, words
from core.errors import Cancelled, MultitoolError
from core.onevideo import OneVideoPage
from core.playback import Picture, Player
from core.proc import CancelToken
from core.result import ResultRow
from core.widgets import Segmented, add_shortcut, button, confirm, label, set_action, set_icon, set_role

from . import logic, texts
from .cutstrip import CutStrip

LEFT, RIGHT, BETWEEN = 196, 190, 20         # px: the two columns and the space beside the picture
LONG = 3600                                 # s: from here on the clock shows tenths, to fit its column


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    keyframes = Signal(object, object)      # the clip, its key frames (a list)
    moved = Signal(int, float, object)


class TrimPage(OneVideoPage):
    texts = texts

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.parts = logic.Parts(0.0)
        self.keyframes: list[float] | None = None       # None: still looking
        self.outcome = None
        self._look = CancelToken()                      # stops looking for key frames
        self._saved_parts: list = []                    # the parts as they were last saved
        self.told = _Told(self)
        self.told.keyframes.connect(self._found_keyframes)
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
        self.start = button(texts.START_HERE, self.start_here, 'line')
        self.end = button(texts.END_HERE, self.end_here, 'line')
        for item, space in ((self.name, 4), (self.facts, 2), (self.rate, 8), (self.another, 0), (None, 0), (self.clock, 8),
                            (keys, 14), (self.start, 6), (self.end, 0)):
            if item is None:
                column.addStretch(1)
            elif item is keys:
                column.addLayout(keys)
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
        saved = self.ctx.settings.section('trim', logic.DEFAULTS).get('how')
        self.how = Segmented(list(texts.HOWS.items()), saved if saved in texts.HOWS else logic.EXACT, big=True)
        self.how.on_change(self._how_changed)
        self.note = label('', 'dim', wrap=True)
        self.result = ResultRow(self.ctx.bus, 'trim')
        self.save = button(texts.SAVE_NONE, self.press, 'main')
        column.addWidget(label(texts.HOW, 'dim'))
        column.addSpacing(8)
        column.addWidget(self.how, 0, Qt.AlignmentFlag.AlignLeft)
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
                ('Delete', self.remove_here, texts.REMOVE_HERE, None)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)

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
        self._saved_parts = []
        video = clip.video
        self.name.setText(clip.path.name)
        self.name.setToolTip(clip.path.name)
        self.facts.setText(f'{video.width}×{video.height}  {words.clock(clip.seconds)}')
        self.rate.setText(texts.RATE.format(rate=f'{float(video.fps):.4g}') if video.fps else '')
        self.strip.set_clip(clip)
        self.player.open(clip)
        self._player_moved(0.0)
        self.stack.setCurrentIndex(1)
        self._look_for_keyframes()
        self._refresh()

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
            except RuntimeError:                        # the window is gone
                pass
        threading.Thread(target=look, name='frames-key', daemon=True).start()

    def _found_keyframes(self, clip, found):
        if clip is self.clip:
            self.keyframes = found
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
            self._changed()

    def _changed(self):
        self.outcome = None
        self._refresh()

    def _how_changed(self, how: str):
        self.ctx.settings.update_section('trim', how=how)
        self._changed()

    # ----- saving -----
    def press(self):
        if self.saving():
            self.job.cancel()
            self._refresh()
        elif len(self.parts):
            self._save()

    def _save(self):
        self.player.pause()
        clip, parts, how = self.clip, list(self.parts), self.how.value()
        keyframes, root, told, made = self.keyframes, safety.output_folder(), self.told, []
        self.outcome = None
        self.job = self.ctx.jobs.submit(
            texts.JOB.format(count=len(parts)), texts.TITLE,
            lambda job: logic.save(job, clip, parts, how, keyframes, self.ctx.guard(root), 'Trimmed', told.moved.emit, made),
            on_done=lambda outcome: self._saved(outcome or (logic.Outcome(tuple(made)) if made else None), parts))
        self._refresh()

    def _saving(self, number: int, percent: float, left):
        if self.saving():
            self.strip.show_working((number, percent))
            self.ctx.bus.status.emit('trim', logic.line(number, len(self.parts), left))

    def _saved(self, outcome, wanted: list):
        """``outcome``: also after a Stop, when some parts were saved before it."""
        self.ctx.bus.status.emit('trim', '')
        self.outcome = outcome
        if outcome is not None and len(outcome.saved) == len(wanted):
            self._saved_parts = wanted
        self._refresh()

    # ----- the look of it all -----
    def _gliding(self) -> list:
        """Where a change is seen as a movement. The strip only while nothing plays: its line must not stand still."""
        return [self.save.parentWidget(), *([] if self.player.playing else [(self.strip, ())])]

    @moves.gliding(_gliding)
    def _refresh(self):
        saving, count = self.saving(), len(self.parts)
        lossless = self.how.value() == logic.LOSSLESS
        looking = lossless and self.clip is not None and self.keyframes is None
        nowhere = lossless and self.keyframes == []
        self.note.setText(texts.EXACT_NOTE if not lossless else texts.LOSSLESS_NOTE if not (looking or nowhere) else
                          texts.LOSSLESS_LOOKING if looking else texts.LOSSLESS_NONE)
        set_role(self.note, 'warning' if nowhere else 'dim')
        if self.clip is not None:
            starts = [logic.real_start(self.clip, part, self.keyframes) if lossless else None for part in self.parts]
            self.strip.set_parts(self.parts, [start if start is not None and abs(start - part.start) > logic.SAME else None
                                              for part, start in zip(self.parts, starts)])
        if not saving:
            self.strip.show_working(None)
        stopping = saving and self.job.token.cancelled
        set_action(self.save, saving)
        self.save.setText(texts.STOPPING if stopping else texts.STOP if saving else
                          texts.SAVE.format(count=count) if count else texts.SAVE_NONE)
        self.save.setEnabled(not stopping if saving else bool(count) and not looking and not nowhere)
        self.save.setToolTip('' if count or saving else texts.MARK_FIRST)
        for item in (self.start, self.end, self.how, self.another):
            item.setEnabled(not saving)
        self._show_result()

    def _show_result(self):
        outcome = self.outcome
        problems = outcome.problems if outcome else []
        saved = outcome.saved if outcome else []
        said = [texts.PROBLEM.format(number=number, reason=error) for number, error in problems[:2]]
        notes = list(dict.fromkeys(note for one in saved for note in one.notes))
        if outcome is not None:
            self.result.say('\n'.join([logic.summary(outcome), *said, *notes[:2]]), [one.path for one in saved],
                            sign='warning' if problems else None)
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

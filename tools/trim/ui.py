"""The Trim page: the picture between two narrow columns, and the strip of the whole video under it."""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import media, motion, moves, safety, theme, words
from core.bus import busy_note
from core.errors import Cancelled, MediaError, MultitoolError
from core.playback import Picture, Player
from core.proc import CancelToken
from core.widgets import Segmented, add_shortcut, button, confirm, label, page, set_icon, set_role, show_file

from . import logic, texts
from .cutstrip import CutStrip

LEFT, RIGHT, BETWEEN = 196, 190, 20         # px: the two columns and the space beside the picture
LONG = 3600                                 # s: from here on the clock shows tenths, to fit its column


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    keyframes = Signal(object, object)      # the clip, its key frames (a list)
    moved = Signal(int, float, object)


class TrimPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.clip = None
        self.parts = logic.Parts(0.0)
        self.keyframes: list[float] | None = None       # None: still looking
        self.job = self.opening = self.outcome = None
        self._look = CancelToken()                      # stops looking for key frames
        self._saved_parts: list = []                    # the parts as they were last saved
        self.told = _Told(self)
        self.told.keyframes.connect(self._found_keyframes)
        self.told.moved.connect(self._saving)
        self.player = Player(self)
        self.player.moved.connect(self._player_moved)
        self.player.state_changed.connect(self._show_playing)
        self.player.failed.connect(lambda text: self.ctx.bus.message.emit(text))
        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty())
        self.stack.addWidget(self._work())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)
        self._shortcuts()
        self._refresh()

    # ----- the parts of the page -----
    def _empty(self) -> QWidget:
        outer = QWidget()
        around = QVBoxLayout(outer)
        around.setContentsMargins(*(theme.SIDE,) * 4)
        area = QFrame()
        area.setProperty('role', 'drop')
        inside = QVBoxLayout(area)
        inside.setContentsMargins(28, 26, 28, 0)
        line = QHBoxLayout()
        line.setSpacing(24)
        self.empty_words = label(texts.DROP_HERE, 'big_title')
        line.addWidget(self.empty_words)
        self.choose = button(texts.CHOOSE_FILE, self.choose_file, 'line')
        line.addWidget(self.choose)
        line.addStretch(1)
        self.empty_problem = label('', 'warning', wrap=True)
        self.empty_problem.setVisible(False)
        inside.addLayout(line)
        inside.addSpacing(12)
        inside.addWidget(self.empty_problem)
        inside.addStretch(1)
        around.addWidget(area)
        return outer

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
        self.result = label('', wrap=True)
        self.show_files = button('', self._show_saved)
        self.save = button(texts.SAVE_NONE, self.press, 'main')
        column.addWidget(label(texts.HOW, 'dim'))
        column.addSpacing(8)
        column.addWidget(self.how, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(10)
        column.addWidget(self.note)
        column.addStretch(1)
        column.addWidget(self.result)
        column.addSpacing(6)
        column.addWidget(self.show_files, 0, Qt.AlignmentFlag.AlignLeft)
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
    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        where = str(self.clip.path.parent) if self.clip else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    def saving(self) -> bool:
        return self.job is not None and self.job.active

    def unsaved(self) -> bool:
        return self.clip is not None and len(self.parts) > 0 and self.parts.all != self._saved_parts

    def accept_files(self, paths) -> str | None:
        """Open the first video of these files and folders."""
        if self.saving():
            return busy_note(texts.TITLE)
        if self.unsaved() and not confirm(self, texts.OTHER_TITLE, texts.OTHER_QUESTION, yes=texts.OTHER_YES):
            return texts.OTHER_KEPT
        if self.opening is not None and self.opening.active:
            self.opening.cancel()

        def read(job):
            found, _skipped = media.collect(paths)
            if not found:
                raise MediaError(texts_nothing())
            clip = media.read(found[0], cancel=job.token)
            if clip.video is None:
                raise MediaError(texts.SOUND_ONLY.format(name=clip.path.name))
            if not clip.seconds:
                raise MediaError(texts.LENGTH_UNKNOWN.format(name=clip.path.name))
            return clip, len(found)
        with moves.change(self.stack):
            self.empty_words.setText(texts.OPENING if self.clip is None else texts.DROP_HERE)
            self.empty_problem.setVisible(False)            # about the file tried before
        self.opening = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False,
                                                  on_done=lambda result: self._opened(job, result))
        return None

    @moves.gliding(lambda self: [(self.stack, ())], duration=motion.NORMAL)
    def _opened(self, job, result):
        if job is not self.opening:
            return                                      # another one was opened meanwhile
        self.empty_words.setText(texts.DROP_HERE)
        if result is None:
            if job.error:
                self.empty_problem.setText(job.error)
                self.empty_problem.setVisible(True)
                if self.clip is not None:               # the one that is open stays
                    self.ctx.bus.message.emit(job.error)
            return
        self.empty_problem.setVisible(False)
        clip, found = result
        self._show_clip(clip)
        if found > 1:
            self.ctx.bus.message.emit(texts.ONE_AT_A_TIME)

    def _show_clip(self, clip):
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

    def _show_saved(self):
        if self.outcome is not None and self.outcome.saved:
            show_file(Path(self.outcome.saved[0].path), self)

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
        set_role(self.save, 'line' if saving else 'main')
        self.save.setFont(theme.font(theme.STRONG, 600))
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
        set_role(self.result, 'warning' if problems else None if outcome else 'dim')
        nothing = outcome is None and self.clip is not None and not len(self.parts)
        self.result.setText(texts.MARK_FIRST if nothing else
                            '\n'.join([*([logic.summary(outcome)] if outcome else []), *said, *notes[:2]]))
        self.result.setVisible(nothing or outcome is not None)
        self.show_files.setText(texts.SHOW_FILES.format(count=len(saved)))
        self.show_files.setVisible(bool(saved))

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


def texts_nothing() -> str:
    from core import texts as core_texts
    return core_texts.NOTHING_FOUND

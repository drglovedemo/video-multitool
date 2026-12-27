"""The GIFs & frames page: the picture between two narrow columns, and the strip of the whole video under it."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import fonts, media, motion, moves, safety, theme, words
from core import texts as core_texts
from core.bus import busy_note
from core.errors import Cancelled, MediaError, MultitoolError
from core.jobs import CANCELLED
from core.playback import Picture, Player
from core.widgets import add_shortcut, button, label, page, set_icon, set_role, show_file

from . import animate, logic, stills, texts
from .options import Options
from .partstrip import PartStrip

LEFT, RIGHT, BETWEEN = 196, 240, 20         # px: the two columns and the space beside the picture
LONG = 3600                                 # s: from here on the clock shows tenths, to fit its column


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    webp = Signal(bool)
    moved = Signal(float, str)          # percent, words for the bottom bar


@dataclass(frozen=True)
class Outcome:
    said: str
    notes: tuple[str, ...] = ()
    paths: tuple = ()
    wrong: bool = False


class GifsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.clip = None
        self.marked: logic.Part | None = None
        self.job = self.opening = None
        self.outcome: Outcome | None = None
        self.webp = True                        # until ffmpeg says otherwise
        self.choice = logic.usable(ctx.settings.section('gifs', logic.DEFAULTS))
        self.told = _Told(self)
        self.told.webp.connect(self._found_webp)
        self.told.moved.connect(self._moved)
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
        self.start = button(texts.START_HERE, self.start_here, 'line')
        self.end = button(texts.END_HERE, self.end_here, 'line')
        self.clear_mark = button(texts.CLEAR_MARK, self.clear, 'words')
        for item, space in ((self.name, 4), (self.facts, 2), (self.rate, 8), (self.another, 0), (None, 0), (self.clock, 6),
                            (keys, 10), (self.start, 6), (self.end, 6), (self.clear_mark, 0)):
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
        self.options = Options(self.choice)
        self.options.changed.connect(self._chosen)
        self.note = label('', 'dim', wrap=True)
        self.result = label('', wrap=True)
        self.show_files = button(texts.SHOW_FILE, self._show_saved)
        self.make = button(texts.MAKE_GIF, self.press, 'main')
        column.addWidget(self.options)
        column.addStretch(1)
        column.addWidget(self.note)
        column.addWidget(self.result)
        column.addSpacing(4)
        column.addWidget(self.show_files, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(8)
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
                ('I', self.start_here, texts.START_HERE, self.start), ('O', self.end_here, texts.END_HERE, self.end)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)

    # ----- opening -----
    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        where = str(self.clip.path.parent) if self.clip else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    def working(self) -> bool:
        return self.job is not None and self.job.active

    def accept_files(self, paths) -> str | None:
        """Open the first video of these files and folders."""
        if self.working():
            return busy_note(texts.TITLE)
        if self.opening is not None and self.opening.active:
            self.opening.cancel()

        def read(job):
            found, _skipped = media.collect(paths)
            if not found:
                raise MediaError(core_texts.NOTHING_FOUND)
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
        self.clip, self.marked, self.outcome = clip, None, None
        video = clip.video
        self.name.setText(self.name.fontMetrics().elidedText(clip.path.name, Qt.TextElideMode.ElideMiddle, LEFT - 4))
        self.name.setToolTip(clip.path.name)
        self.facts.setText(texts.FACTS.format(width=video.width, height=video.height, length=words.clock(clip.seconds)))
        self.rate.setText(texts.RATE.format(rate=f'{float(video.fps):.4g}') if video.fps else '')
        self.strip.set_clip(clip, logic.length(clip))
        self.player.open(clip)
        self._player_moved(0.0)
        self.stack.setCurrentIndex(1)
        self._look_for_webp()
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
        self._changed()

    # ----- the choices -----
    def _chosen(self, key: str, value):
        if self.choice.get(key) == value:
            return
        self.choice[key] = value
        if key != 'limit' or logic.read_limit(value) is not False:
            self.ctx.settings.update_section('gifs', **{key: value})
        self._changed()

    def _changed(self):
        self.outcome = None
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
        elif self.clip is not None and not self._plan()[1]:
            self._make()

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
        self.job = job = self.ctx.jobs.submit(title, texts.TITLE, work, on_done=lambda result: self._done(job, mode, result))
        self._refresh()

    def _moved(self, percent: float, said: str):
        if self.working():
            self.strip.show_working(percent)
            self.ctx.bus.status.emit('gifs', said)

    def _done(self, job, mode: str, result):
        if job is not self.job:
            return
        self.ctx.bus.status.emit('gifs', '')
        if result is not None:
            self.outcome = self._said(mode, result)
        elif job.state == CANCELLED:
            self.outcome = Outcome(texts.STOPPED)
        elif job.error:
            said = job.error
            name = self.clip.path.name
            said = said.replace(name, self.result.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, RIGHT - 24))
            self.outcome = Outcome(said, wrong=True)
        self._refresh()

    def _said(self, mode: str, result) -> Outcome:
        if mode == logic.ANIMATION:
            said = texts.DONE_ANIMATION.format(size=words.size(result.size), width=result.width, height=result.height,
                                               length=words.clock(result.seconds, 1))
            return Outcome(said, result.notes, (result.path,))
        if mode == logic.SHEET:
            return Outcome(texts.DONE_SHEET.format(size=words.size(Path(result).stat().st_size)), paths=(result,))
        return Outcome(texts.DONE_STILLS.format(count=len(result)), paths=tuple(result))

    def _show_saved(self):
        if self.outcome is not None and self.outcome.paths:
            first = Path(self.outcome.paths[0])
            show_file(first if len(self.outcome.paths) == 1 else first.parent, self)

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
        self.note.setText(wrong or note)
        set_role(self.note, 'warning' if wrong else 'dim')
        self.note.setVisible(outcome is None and bool(wrong or note))
        said = '\n'.join([outcome.said, *outcome.notes]) if outcome else ''
        self.result.setText(said)
        set_role(self.result, 'warning' if outcome and outcome.wrong else None)
        self.result.setVisible(outcome is not None)
        paths = outcome.paths if outcome else ()
        self.show_files.setText(texts.SHOW_FILES if len(paths) > 1 else texts.SHOW_FILE)
        self.show_files.setVisible(bool(paths))
        if self.clip is not None:
            self.strip.show_part(self._part(), marks)
        if not working:
            self.strip.show_working(None)
        stopping = working and self.job.token.cancelled
        set_role(self.make, 'line' if working else 'main')
        self.make.setFont(theme.font(theme.STRONG, 600))
        self.make.setText(texts.STOPPING if stopping else texts.STOP if working else self._action_words())
        self.make.setEnabled(not stopping if working else self.clip is not None and not wrong)
        self.make.setToolTip(wrong if wrong and not working else '')
        for item in (self.start, self.end, self.options, self.another, self.clear_mark):
            item.setEnabled(not working)
        self.clear_mark.setVisible(self.marked is not None)

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def shutdown(self):
        self.strip.release()
        self.player.close()

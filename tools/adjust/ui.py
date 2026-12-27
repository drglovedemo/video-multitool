"""The Adjust page: the file at the left, the live picture of the result in the middle with the whole video under both, and
the choices at the right."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import media, motion, moves, safety, theme, words
from core.bus import busy_note
from core.errors import MediaError
from core.playback import Player
from core.widgets import add_shortcut, button, confirm, label, page, set_icon, set_role, show_file

from . import logic, save, texts
from .options import Name, Options
from .timeline import Timeline
from .view import View

LEFT, RIGHT, BETWEEN = 176, 264, 18         # px: the two columns and the space beside the picture
_DRIFT = 0.3                                # s the new sound may be beside the picture before it is moved


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    moved = Signal(float, object)


class AdjustPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.clip = None
        self.choices = logic.Choices()
        self.shape = 'off'
        self.job = self.opening = self.sound_job = self.outcome = None
        self.problem = ''
        self._saved_choices = logic.Choices()
        self.told = _Told(self)
        self.told.moved.connect(self._saving)
        self.player = Player(self)
        self.player.moved.connect(self._player_moved)
        self.player.state_changed.connect(self._show_playing)
        self.player.failed.connect(lambda text: self.ctx.bus.message.emit(text))
        self.other = Player(self)                       # plays a replacing sound beside the picture
        self.other.opened.connect(self._follow)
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
        layout = QHBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        seen = QVBoxLayout()                    # the file and the picture, over the whole video
        seen.setSpacing(0)
        top = QHBoxLayout()
        top.setContentsMargins(theme.SIDE, 12, theme.SIDE, 8)
        top.setSpacing(BETWEEN)
        self.view = View(self.player)
        self.view.cropped.connect(self._cropped)
        top.addWidget(self._left())
        top.addWidget(self.view, 1)
        seen.addLayout(top, 1)
        self.timeline = Timeline()
        self.timeline.went.connect(self._go)
        seen.addWidget(self.timeline)
        seen.addSpacing(8)
        layout.addLayout(seen, 1)
        layout.addWidget(self._right())         # its full height: the choices need it in a small window
        return outer

    def _left(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(LEFT)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.name = Name()
        self.facts, self.rate = label('', 'data'), label('', 'data')
        self.another = button(texts.OPEN_ANOTHER, self.choose_file, 'words')
        self.place = label('', 'dim', wrap=True)
        self.clock = label('', 'clock')
        self.clock.setAccessibleName(texts.NOW)
        keys = QHBoxLayout()
        keys.setSpacing(4)
        self.keys = {}
        for name, icon, slot in ((texts.TO_START, 'skip-back', lambda: self._go(0.0)),
                                 (texts.FRAME_BACK, 'caret-left', lambda: self.step(-1)),
                                 (texts.PLAY, 'play', self.toggle), (texts.FRAME_ON, 'caret-right', lambda: self.step(1)),
                                 (texts.TO_END, 'skip-forward', lambda: self._go(self.player.seconds))):
            key = button('', slot, 'icon', name)
            key.setAccessibleName(name)
            set_icon(key, icon, theme.ICON)
            key.setIconSize(QSize(theme.ICON, theme.ICON))
            key.setFixedWidth(30)
            keys.addWidget(key)
            self.keys[icon] = key
        keys.addStretch(1)
        column.addWidget(self.name)
        column.addSpacing(4)
        column.addWidget(self.facts)
        column.addSpacing(2)
        column.addWidget(self.rate)
        column.addSpacing(8)
        column.addWidget(self.another, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(10)
        column.addWidget(self.place)
        column.addStretch(1)
        column.addWidget(self.clock)
        column.addSpacing(8)
        column.addLayout(keys)
        return side

    def _right(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(RIGHT + theme.SIDE)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 12, theme.SIDE, 16)
        column.setSpacing(0)
        self.options = Options()
        self.options.changed.connect(self._chose)
        self.result = label('', wrap=True)
        self.show_file_button = button(texts.SHOW_FILE, self._show_saved)
        self.save = button(texts.SAVE, self.press, 'main')
        column.addWidget(self.options)
        column.addStretch(1)
        column.addSpacing(8)
        column.addWidget(self.result)
        column.addSpacing(6)
        column.addWidget(self.show_file_button, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(8)
        column.addWidget(self.save)
        return side

    def _shortcuts(self):
        for keys, slot, what, shown_on in (
                ('Space', self.toggle, texts.PLAY, self.keys['play']),
                ('Left', lambda: self.step(-1), texts.FRAME_BACK, self.keys['caret-left']),
                ('Right', lambda: self.step(1), texts.FRAME_ON, self.keys['caret-right']),
                ('Shift+Left', lambda: self._go(self.player.position - 1), texts.SECOND_BACK, None),
                ('Shift+Right', lambda: self._go(self.player.position + 1), texts.SECOND_ON, None),
                ('Home', lambda: self._go(0.0), texts.TO_START, self.keys['skip-back']),
                ('End', lambda: self._go(self.player.seconds), texts.TO_END, self.keys['skip-forward'])):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)

    # ----- opening -----
    def choose_file(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('video',))))
        where = str(self.clip.path.parent) if self.clip else ''
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_TITLE, where,
                                                f'{texts.VIDEO_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files([chosen])

    @staticmethod
    def _listen(job, ended):
        """Hear the job's end, also one that comes at once: it starts only after someone is listening."""
        job.finished.connect(ended)
        job.start()

    def saving(self) -> bool:
        return self.job is not None and self.job.active

    def unsaved(self) -> bool:
        return (self.clip is not None and logic.anything_to_do(self.clip, self.choices)
                and self.choices != self._saved_choices)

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
                from core import texts as core_texts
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
                                                  start=False)
        self._listen(job, lambda result: self._opened(job, result))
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
        self.clip, self.outcome, self.problem = clip, None, ''
        self.choices = self._saved_choices = logic.Choices()
        self.shape = 'off'
        self.sound_job = None                           # one still being read belongs to the video before
        self.other.close()
        self.player.set_rate(1.0)
        video = clip.video
        self.name.show_name(clip.path.name)
        self.facts.setText(f'{video.width}×{video.height}  {words.clock(clip.seconds)}')
        self.rate.setText(texts.RATE.format(rate=f'{float(video.fps):.4g}') if video.fps else '')
        self.view.show_clip(clip)
        self.timeline.set_clip(clip)
        self.player.open(clip)
        self._hear()
        self.stack.setCurrentIndex(1)
        self._player_moved(0.0)
        self._refresh()

    # ----- choices -----
    def _chose(self, key: str, value):
        if self.clip is None or self.saving():
            return
        choices = self.choices
        if key == 'turn':
            self._turn(value)
        elif key == 'shape':
            self._choose_shape(value)
        elif key == 'size':
            self.choices = replace(choices, short_side=value)
        elif key == 'speed':
            self.choices = replace(choices, speed=value)
            self.player.set_rate(value)
        elif key == 'sound':
            self.choices = replace(choices, sound=value)
            self._open_new_sound()
        elif key == 'volume':
            self.choices = replace(choices, volume=value)
        elif key == 'choose_sound':
            self.choose_sound()
            return
        self._hear()
        self._changed()

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _turn(self, turn: int):
        choices = self.choices
        step = (turn - choices.turn) % 360
        crop = choices.crop and logic.turn_crop(choices.crop, logic.turned_size(self.clip, choices.turn), step)
        if step in (90, 270):
            self.shape = logic.turned_shape(self.shape)
        self.choices = replace(choices, turn=turn, crop=crop)

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _choose_shape(self, key: str):
        self.shape = key
        size = logic.turned_size(self.clip, self.choices.turn)
        if key == 'off':
            crop = None
        elif key == 'free' and self.choices.crop is not None:
            crop = self.choices.crop
        else:
            crop = logic.shaped_crop(size, logic.SHAPES[key])
        self.choices = replace(self.choices, crop=crop)
        if crop is not None:
            self.player.pause()

    def _cropped(self, crop: logic.Crop):
        if not self.saving() and self.shape != 'off':
            self.choices = replace(self.choices, crop=crop)
            self._changed()

    def choose_sound(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('audio', 'video'))))
        where = str((self.choices.new_sound or self.clip.path).parent)
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_SOUND_TITLE, where,
                                                f'{texts.SOUND_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.use_sound(Path(chosen))

    def use_sound(self, path: Path):
        """Read the file (in the background) and take its sound, if it has some."""
        def read(job):
            found = media.read(path, cancel=job.token)
            if found.sound is None:
                raise MediaError(texts.NO_SOUND_IN.format(name=path.name))
            return found
        self.sound_job = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False,
                                                    start=False)
        self._listen(job, lambda found: self._sound_read(job, path, found))

    def _sound_read(self, job, path: Path, found):
        if job is not self.sound_job:
            return
        if found is None:
            if job.error:
                self.problem = job.error
                self._refresh()
            return
        self.problem = ''
        if self.choices.sound != 'replace':             # something else was chosen while it was being read
            self.choices = replace(self.choices, new_sound=path)
            return
        self.choices = replace(self.choices, new_sound=path)
        self.other.open(found)
        self._hear()
        self._changed()

    def _open_new_sound(self):
        if self.choices.sound != 'replace':
            self.other.close()
        elif self.choices.new_sound is not None and self.other.clip is None:
            self.use_sound(self.choices.new_sound)

    def _changed(self):
        self.outcome, self.problem = None, ''
        self._refresh()

    # ----- what is heard -----
    def _hear(self):
        choices = self.choices
        self.player.set_muted(choices.sound in ('mute', 'replace'))
        self.player.set_volume(min(1.0, choices.volume / 100) if choices.sound == 'volume' else 1.0)

    def _follow(self, *_):
        """Keep the replacing sound beside the picture: it plays at its own speed, along the result's time."""
        if self.other.clip is None:
            return
        wanted = self.player.position / self.choices.speed
        if not self.player.playing:
            self.other.pause()
            if not self.other.playing:
                self.other.seek(min(wanted, self.other.seconds))
        elif wanted < self.other.seconds:
            if not self.other.playing:
                self.other.seek(wanted)
                self.other.play()
            elif abs(self.other.position - wanted) > _DRIFT:
                self.other.seek(wanted)

    # ----- moving about -----
    def toggle(self):
        if self.clip is not None:
            self.player.toggle()

    def step(self, frames: int):
        if self.clip is not None:
            self.player.pause()
            self.player.step(frames)

    def _go(self, seconds: float):
        if self.clip is not None:
            self.player.seek(min(self.clip.seconds, max(0.0, seconds)))

    def _player_moved(self, seconds: float):
        if self.clip is None:
            return
        self.timeline.set_now(seconds)
        speed = self.choices.speed
        self.clock.setText(words.clock(seconds / speed, 2))
        self._follow()

    def _show_playing(self, playing: bool):
        key = self.keys['play']
        set_icon(key, 'pause' if playing else 'play', theme.ICON)
        key.setAccessibleName(texts.PAUSE if playing else texts.PLAY)
        self._follow()
        self.view.update()

    # ----- saving -----
    def press(self):
        if self.saving():
            self.job.cancel()
            self._refresh()
        elif self.clip is not None and logic.anything_to_do(self.clip, self.choices):
            self._save()

    def _save(self):
        self.player.pause()
        clip, choices, root, told = self.clip, self.choices, safety.output_folder(), self.told
        self.outcome, self.problem = None, ''

        def work(job):
            def progress(percent, left):
                job.report(percent)
                told.moved.emit(percent, left)
            return save.save(clip, choices, self.ctx.guard(root), clip.path.stem, progress=progress, cancel=job.token,
                             log=job.log)
        self.job = job = self.ctx.jobs.submit(texts.JOB, texts.TITLE, work, start=False)
        self._listen(job, lambda made: self._saved(job, choices, made))
        self.ctx.bus.status.emit('adjust', texts.STATUS)
        self._refresh()

    def _saving(self, percent: float, left):
        if self.saving():
            self.timeline.show_progress(percent)
            self.ctx.bus.status.emit('adjust', f'{texts.STATUS} {words.about_left(left)}'.rstrip())

    def _saved(self, job, choices, made):
        if job is not self.job:
            return
        self.ctx.bus.status.emit('adjust', '')
        self.outcome = made
        if made is not None:
            self._saved_choices = choices
        elif job.error:
            self.problem = job.error
        self._refresh()

    def _show_saved(self):
        if self.outcome is not None:
            show_file(Path(self.outcome.path), self)

    # ----- the look of it all -----
    @moves.gliding(lambda self: [self.name.parentWidget(), self.save.parentWidget()])
    def _refresh(self):
        saving, clip, choices = self.saving(), self.clip, self.choices
        ready = clip is not None and logic.anything_to_do(clip, choices)
        if clip is not None:
            self.options.show_choices(choices, self.shape, logic.smaller_sizes(clip, choices), bool(clip.audio))
            shape = None if self.shape == 'off' else logic.SHAPES[self.shape]
            self.view.show_choices(choices, self.shape != 'off', shape)
            crop = logic.real_crop(clip, choices)
            self.place.setText('' if crop is None else texts.CROP_PLACE.format(width=crop.width, height=crop.height,
                                                                            x=crop.x, y=crop.y))
            self.place.setVisible(crop is not None)
            self.clock.setText(words.clock(self.player.position / choices.speed, 2))
        stopping = saving and self.job.token.cancelled
        if not saving:
            self.timeline.show_progress(None)
        set_role(self.save, 'line' if saving else 'main')
        self.save.setFont(theme.font(theme.STRONG, 600))
        self.save.setText(texts.STOPPING if stopping else texts.STOP if saving else texts.SAVE)
        self.save.setEnabled(not stopping if saving else ready)
        waits = choices.sound == 'replace' and choices.new_sound is None
        self.save.setToolTip('' if ready or saving else texts.CHOOSE_SOUND_FIRST if waits else texts.NOTHING_YET)
        for item in (self.options, self.another):
            item.setEnabled(not saving)
        self._show_result()

    def _show_result(self):
        clip, choices = self.clip, self.choices
        lines = []
        role = 'dim'
        if clip is not None and self.problem:
            lines, role = [self.problem], 'warning'
        elif self.outcome is not None:
            lines, role = [texts.SAVED.format(name=Path(self.outcome.path).name), *self.outcome.notes[:2]], None
        elif clip is not None and choices.sound == 'replace' and choices.new_sound is None:
            lines = [texts.CHOOSE_SOUND_FIRST]
        elif clip is not None and not logic.anything_to_do(clip, choices):
            lines = [texts.NOTHING_YET]
        elif clip is not None:
            width, height = logic.result_size(clip, choices)
            lines = [texts.RESULT.format(width=width, height=height, length=words.clock(logic.result_seconds(clip.seconds,
                                                                                                            choices)))]
            if not logic.picture_changed(clip, choices):
                lines.append(texts.COPIED)
            role = None
        set_role(self.result, role)
        self.result.setText('\n'.join(lines))
        self.result.setVisible(bool(lines))
        self.result.setToolTip(self.result.text())
        self.show_file_button.setVisible(self.outcome is not None)

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def has_unsaved(self) -> bool:
        return self.unsaved()

    def can_close(self) -> bool:
        """Asked before the app closes. A video being saved is asked about by the window, as every job is."""
        return self.saving() or not self.unsaved() or confirm(self, texts.CLOSE_TITLE, texts.OTHER_QUESTION,
                                                              yes=texts.CLOSE_YES, no=texts.CLOSE_NO)

    def shutdown(self):
        self.view.close_view()
        self.timeline.release()
        self.other.close()
        self.player.close()

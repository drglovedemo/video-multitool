"""The Adjust page: the file at the left, the live picture of the result in the middle with the whole video under both, and
the choices at the right."""
from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QVBoxLayout, QWidget

from core import media, moves, page_texts, running, safety, theme, words
from core.bus import busy_note
from core.errors import Cancelled, MediaError, MultitoolError
from core.history import History
from core.onevideo import OneVideoPage
from core.playback import Player
from core.result import ResultRow
from core.volume import PageVolume
from core.widgets import add_shortcut, add_undo_keys, button, confirm, label, set_action, set_icon

from . import logic, save, texts
from .options import Name, Options
from .timeline import Timeline
from .view import View

LEFT, RIGHT, BETWEEN = 176, 264, 18         # px: the two columns and the space beside the picture
KEYS_WIDE = 166                             # px: all the keys beside "play"
_DRIFT = 0.3                                # s the new sound may be beside the picture before it is moved
_LOW = 640                                  # px: in a page lower than this the choices stand closer together
_SETTLED = 900                              # ms without a change of the volume or the music: the next one is a step of its own for Undo


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    moved = Signal(float, object)


def _let_go(listened):
    if listened is not None and listened[3] is not None:
        _delete(listened[3])


def _delete(copies: tempfile.TemporaryDirectory, tries: int = 50):
    """Windows does not delete a file that the player was just opening: then again in a moment. (If the app closes in that moment,
    ``safety.sweep_local`` finds it at a later start.)"""
    copies.cleanup()
    if tries and Path(copies.name).exists():
        QTimer.singleShot(100, lambda: _delete(copies, tries - 1))


def _listen(clip, song, job):
    """(the balance, how loud what the page plays is, that file, the folder it is in when it is a louder copy)"""
    balance = save.listen(clip, song, job.token)
    gain = logic.played_gain(balance, song.sound.channels)
    if gain is None:
        return balance, balance.music, song, None
    folder = tempfile.TemporaryDirectory(prefix=safety.LOCAL_PREFIX, ignore_cleanup_errors=True)
    running.uses(folder.name)
    try:
        longest = logic.result_seconds(clip.seconds, logic.Choices(speed=min(logic.SPEEDS)))
        copy, loud = save.louder_copy(song, gain, longest, Path(folder.name), job.token)
        return balance, loud, copy, folder
    except Cancelled:
        folder.cleanup()
        raise
    except MultitoolError as error:                     # no room for it, say: the song itself is played, a little too quietly
        folder.cleanup()
        job.log(str(error))
        return balance, balance.music, song, None


class AdjustPage(OneVideoPage):
    texts = texts

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.choices = logic.Choices()
        self.shape = 'off'
        self._new_frame = False                         # a crop frame nobody has moved yet: the page says how
        self.sound_job = self.outcome = None
        self.problem = self._waits = ''
        self._saved_choices = logic.Choices()
        self.history = History((self.choices, self.shape))
        self._settled = QTimer(self, interval=_SETTLED, singleShot=True, timeout=self.history.settle)
        self._own = None                                # logic.Balance of this video and the chosen song
        self._played: float | None = None               # LUFS of what ``other`` plays: the song or its louder copy
        self._copies: tempfile.TemporaryDirectory | None = None     # where that copy is
        self._heard: Path | None = None                 # the file ``other`` plays
        self.told = _Told(self)
        self.told.moved.connect(self._saving)
        self.player = Player(self)
        self.player.moved.connect(self._player_moved)
        self.player.state_changed.connect(self._show_playing)
        self.player.failed.connect(lambda text: self.ctx.bus.message.emit(text))
        self.other = Player(self)                       # plays the chosen sound file beside the picture
        self.other.opened.connect(self._follow)
        self.lay_out(self._work())
        self._shortcuts()
        self._refresh()

    # ----- the parts of the page -----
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
        self.view.let_go.connect(self.history.settle)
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
        self.back, self.again = button(page_texts.UNDO, self.undo, 'words'), button(page_texts.REDO, self.redo, 'words')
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
        self.volume = PageVolume(self.ctx, self.player, self.other, wide=KEYS_WIDE - 34)
        column.addWidget(self.name)
        column.addSpacing(4)
        column.addWidget(self.facts)
        column.addSpacing(2)
        column.addWidget(self.rate)
        column.addSpacing(8)
        column.addWidget(self.another, 0, Qt.AlignmentFlag.AlignLeft)
        steps = QHBoxLayout()
        steps.setSpacing(6)
        steps.addWidget(self.back)
        steps.addWidget(self.again)
        steps.addStretch(1)
        column.addLayout(steps)
        column.addSpacing(10)
        column.addWidget(self.place)
        column.addStretch(1)
        column.addWidget(self.clock)
        column.addSpacing(8)
        column.addLayout(keys)
        column.addWidget(self.volume)
        return side

    def _right(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(RIGHT + theme.SIDE)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 12, theme.SIDE, 16)
        column.setSpacing(0)
        self.options = Options()
        self.options.changed.connect(self._chose)
        self.result = ResultRow(self.ctx.bus, 'adjust')
        self.save = button(texts.SAVE, self.press, 'main')
        self.anew = button(texts.MAKE_ANEW, self._make_anew, 'words', texts.MAKE_ANEW_TIP)
        column.addWidget(self.options)
        column.addStretch(1)
        column.addSpacing(8)
        column.addWidget(self.result)
        column.addWidget(self.anew, 0, Qt.AlignmentFlag.AlignLeft)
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
        add_shortcut(self, 'Ctrl+O', self._open_key, shown_on=self.another, what=texts.CHOOSE_TITLE)
        add_shortcut(self, 'Ctrl+S', self._save_key, shown_on=self.save)
        self._save_tip = self.save.toolTip()
        self.volume.add_keys(self, up_down=True)
        add_undo_keys(self, self.undo, self.redo, self.back, self.again)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.options.be_close(self.height() < _LOW)

    # ----- opening -----
    def saving(self) -> bool:
        return self.working()

    def unsaved(self) -> bool:
        return (self.clip is not None and logic.anything_to_do(self.clip, self.choices)
                and self.choices != self._saved_choices)

    def _open_key(self):
        if not self.saving():
            self.choose_file()

    def show_clip(self, clip):
        """The file could be read. Only now, when there is something to open, are unsaved changes asked about."""
        if self.unsaved() or self.saving():
            QTimer.singleShot(0, self, lambda: self._show_instead(clip))
        else:
            self._show(clip)

    def _show_instead(self, clip):
        if self.saving():                               # begun while the file was being read
            self.ctx.bus.message.emit(busy_note(texts.TITLE))
        elif not self.unsaved() or confirm(self, texts.OTHER_TITLE, texts.OTHER_QUESTION, yes=texts.OTHER_YES):
            self._show(clip)
        else:
            self.ctx.bus.message.emit(texts.OTHER_KEPT)

    def _show(self, clip):
        self.clip, self.outcome, self.problem = clip, None, ''
        self.choices = self._saved_choices = logic.Choices()
        self.shape = 'off'
        self.history.start((self.choices, self.shape))
        self.sound_job = self._own = None               # one still being read belongs to the video before
        self._close_sound()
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
        elif key == 'mirror':
            self._mirror(value)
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
        elif key == 'music':
            self.choices = replace(choices, music=value)
        elif key == 'choose_sound':
            self.choose_sound()
            return
        self._hear()
        together = key in ('volume', 'music')
        self._changed(key if together else None)
        if together:
            self._settled.start()

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _turn(self, turn: int):
        choices = self.choices
        step = (turn - choices.turn) * (-1 if choices.mirror else 1) % 360      # a mirrored picture is seen turning the other way
        crop = choices.crop and logic.turn_crop(choices.crop, logic.turned_size(self.clip, choices.turn), step)
        if step in (90, 270):
            self.shape = logic.turned_shape(self.shape)
        self.choices = replace(choices, turn=turn, crop=crop)

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _mirror(self, on: bool):
        choices = self.choices
        if on != choices.mirror:
            crop = choices.crop and logic.mirror_crop(choices.crop, logic.turned_size(self.clip, choices.turn))
            self.choices = replace(choices, mirror=on, crop=crop)

    def _make_anew(self):
        """For players that do not follow the mark; and back."""
        if self.clip is not None and not self.saving():
            self.choices = replace(self.choices, anew=not self.choices.anew)
            self._changed()

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _choose_shape(self, key: str):
        self.shape, self._new_frame = key, key != 'off'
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
            self._new_frame = False
            self.choices = replace(self.choices, crop=crop)
            self._changed('crop')

    # ----- undo -----
    def undo(self):
        if not self.saving():
            self._go_back(self.history.undo())

    def redo(self):
        if not self.saving():
            self._go_back(self.history.redo())

    @moves.gliding(lambda self: [] if self.player.playing else [(self.view, ())])
    def _go_back(self, state):
        if state is None or self.clip is None:
            return
        self.choices, self.shape = state
        self.player.set_rate(self.choices.speed)
        self._open_new_sound()
        self._hear()
        self.outcome, self.problem = None, ''
        self._refresh()

    # ----- another sound file -----
    def choose_sound(self):
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(media.suffixes_of(('audio', 'video'))))
        where = str((self.choices.new_sound or self.clip.path).parent)
        chosen, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_SONG_TITLE if self.choices.sound == 'music' else texts.CHOOSE_SOUND_TITLE, where,
                                                f'{texts.SOUND_FILES} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.use_sound(Path(chosen))

    def use_sound(self, path: Path):
        """Read the file (in the background) and take its sound, if it has some. For music, listen how loud the two sounds are."""
        clip, music = self.clip, self.choices.sound == 'music'

        def read(job):
            found = media.read(path, cancel=job.token)
            if found.sound is None:
                raise MediaError(texts.NO_SOUND_IN.format(name=path.name))
            return found, _listen(clip, found, job) if music else None
        self.sound_job = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False,
                                                    start=False)
        self.listen(job, lambda result: self._sound_read(job, path, result))
        self._refresh()

    def _sound_read(self, job, path: Path, result):
        found, listened = result or (None, None)
        if job is not self.sound_job:
            _let_go(listened)
            return
        if result is None:
            if job.error:
                self.problem = job.error
            self._refresh()
            return
        self.problem = ''
        self.choices = replace(self.choices, new_sound=path)
        if self.choices.sound not in logic.WITH_FILE:       # something else was chosen while it was being read
            _let_go(listened)
            return
        if listened is not None and self.choices.sound != 'music':
            _let_go(listened)
            listened = None
        balance, loud, plays, copies = listened or (None, None, found, None)
        self._own, self._played, self._heard = balance, loud, path
        self.other.open(plays)
        self._keep_copies(copies)
        self._open_new_sound()                              # music now, and not yet when it was read: listened to once more
        self._hear()
        self._changed()

    def _close_sound(self):
        self.other.close()
        self._heard = None
        self._keep_copies(None)

    def _keep_copies(self, copies: tempfile.TemporaryDirectory | None):
        if self._copies is not None:
            _delete(self._copies)
        self._copies = copies

    def _open_new_sound(self):
        wanted = self.choices.new_sound if self.choices.sound in logic.WITH_FILE else None
        if wanted is None:
            self._close_sound()
        elif wanted != self._heard or (self.choices.sound == 'music') != (self._own is not None):     # music may play from a louder copy
            self.use_sound(wanted)

    def _changed(self, joins: str | None = None):
        self.history.change((self.choices, self.shape), joins)
        self.outcome, self.problem = None, ''
        self._refresh()

    # ----- what is heard -----
    def _hear(self):
        choices = self.choices
        self.player.set_muted(choices.sound in ('mute', 'replace'))
        own = choices.volume / 100 if choices.sound == 'volume' else 1.0       # (louder than it was: as far as the app's volume leaves room)
        if choices.sound == 'music' and self._own is not None:
            track = self.clip.sound
            own, music = logic.played_volumes(self._own, self._played, track and track.channels, choices.music)
            length = logic.result_seconds(self.clip.seconds, choices)
            self.other.set_volume(music * logic.faded(self.player.position / choices.speed, length))
        else:
            self.other.set_volume(1.0)
        self.player.set_volume(own)
        self.volume.set_possible(self.other.clip is not None or self.clip is not None and bool(self.clip.audio)
                                 and choices.sound not in ('mute', 'replace'))

    def _follow(self, *_):
        """Keep the chosen sound beside the picture: it plays at its own speed, along the result's time; music begins again."""
        if self.other.clip is None:
            return
        wanted = self.player.position / self.choices.speed
        if self.choices.sound == 'music' and self.other.seconds:
            wanted %= self.other.seconds
            self._hear()                                # the fade at the end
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

    def _save_key(self):
        """Ctrl+S starts; it never stops what is at work."""
        if not self.saving():
            self.press()

    def _save(self):
        self.player.pause()
        clip, choices, root, told, balance = self.clip, self.choices, safety.output_folder(), self.told, None
        if self._heard == choices.new_sound:            # else a file is still being read: the job listens itself
            balance = self._own
        self.outcome, self.problem = None, ''

        def work(job):
            def progress(percent, left):
                job.report(percent)
                told.moved.emit(percent, left)
            return save.save(clip, choices, self.ctx.guard(root), clip.path.stem, balance=balance, progress=progress,
                             cancel=job.token, log=job.log, before_anew=lambda: queue(job))

        def queue(job):
            """The picture could not be copied. Making it anew is much work, so now it does wait for its turn."""
            job.line = line
            line.join(job)
            line.wait(job)
            job.changed.emit()
        self._waits = ''
        self.job = job = self.ctx.jobs.submit(texts.JOB, texts.TITLE, work, heavy=True, start=False)
        line = job.line
        if logic.copied(clip, choices):
            job.line = None                             # done in seconds: no reason to wait for a long conversion
        job.changed.connect(self._turn_came)
        self.listen(job, lambda made: self._saved(job, choices, made))
        self.ctx.bus.status.emit('adjust', texts.STATUS)
        self._refresh()

    def _turn_came(self):
        """Another video is being made: this one waits until that is over, and says so."""
        waits = self.job.message if self.saving() and self.job.waiting else ''
        if waits != self._waits:
            self._waits = waits
            self.ctx.bus.status.emit('adjust', waits or (texts.STATUS if self.saving() else ''))
            self._refresh()

    def _saving(self, percent: float, left):
        if self.saving() and not self._waits:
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
            hint = texts.CROP_DRAG if self._new_frame and self.shape != 'off' and not saving and self.outcome is None else ''
            where = '' if crop is None else texts.CROP_PLACE.format(width=crop.width, height=crop.height, x=crop.x, y=crop.y)
            self.place.setText('\n'.join(filter(None, (hint, where))))
            self.place.setVisible(bool(hint or where))
            self.clock.setText(words.clock(self.player.position / choices.speed, 2))
        stopping = saving and self.job.token.cancelled
        if not saving:
            self.timeline.show_progress(None)
        set_action(self.save, saving)
        self.save.setText(texts.STOPPING if stopping else texts.STOP if saving else texts.SAVE)
        self.save.setEnabled(not stopping if saving else ready)
        self.save.setToolTip('' if saving else self._save_tip if ready else self._choose_first() if logic.waits_for_file(choices) else texts.NOTHING_YET)
        self.back.setEnabled(not saving and self.history.can_undo)
        self.again.setEnabled(not saving and self.history.can_redo)
        self.anew.setVisible(clip is not None and not saving and self.outcome is None and not self.problem and logic.can_be_marked(clip, choices))
        self.anew.setText(texts.COPY_INSTEAD if choices.anew else texts.MAKE_ANEW)
        self.anew.setToolTip(texts.MAKE_ANEW_TIP)
        for item in (self.options, self.another):
            item.setEnabled(not saving)
        self._show_result()

    def _choose_first(self) -> str:
        return texts.CHOOSE_SONG_FIRST if self.choices.sound == 'music' else texts.CHOOSE_SOUND_FIRST

    def _show_result(self):
        clip, choices = self.clip, self.choices
        lines, role, made, sign, tip = [], 'dim', [], None, ''
        if self._waits and self.saving():
            lines = [self._waits]
        elif clip is not None and self.problem:
            lines, role, sign = [self.problem], None, 'warning'
        elif self.outcome is not None:
            # Beside a chosen sound file and its loudness there is room for one note in a low window: all are in the tooltip.
            few = 1 if choices.sound in logic.WITH_FILE and self.height() < _LOW else 2
            lines, role = [texts.SAVED.format(name=Path(self.outcome.path).name), *self.outcome.notes[:few]], None
            tip = '\n'.join(self.outcome.notes)
            made = [self.outcome.path]
        elif clip is not None and self.sound_job is not None and self.sound_job.active:
            lines = [texts.LISTENING if choices.sound == 'music' else texts.OPENING]
        elif clip is not None and logic.waits_for_file(choices):
            lines = [self._choose_first()]
        elif clip is not None and not logic.anything_to_do(clip, choices):
            lines = [texts.NOTHING_YET]
        elif clip is not None:
            width, height = logic.result_size(clip, choices)
            lines = [texts.RESULT.format(width=width, height=height, length=words.clock(logic.result_seconds(clip.seconds,
                                                                                                            choices)))]
            if not logic.picture_changed(clip, choices):
                lines.append(texts.COPIED_TURNED if choices.turn else texts.COPIED)
            elif clip.video.hdr:
                lines.append(texts.HDR_STAYS if logic.keeps_hdr(clip, choices) else texts.HDR_LOST)
            role = None
        self.result.say('\n'.join(lines), made, sign=sign, role=role, tip=tip)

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
        self._close_sound()
        self.player.close()

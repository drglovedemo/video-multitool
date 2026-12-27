"""The Song to video page: a command line, the picture as it will be saved beside the list of songs, and the open song's strip."""
from __future__ import annotations

from PySide6.QtCore import QObject, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QColorDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea, QStackedWidget, QVBoxLayout,
                               QWidget)

from core import encode, media, motion, moves, parallel, safety, sendto, theme, words
from core.bus import busy_note
from core.encode import limits
from core.errors import Cancelled, MultitoolError, any_file_problem
from core.jobs import FAILED
from core.playback import Player
from core.shortlabel import ShortLabel
from core.widgets import Segmented, add_shortcut, button, label, page, set_icon, set_role, show_file

from . import logic, maker, pictures, rows, sound, texts
from .controls import Pick
from .drawer import Drawer
from .preview import LARGEST_SHARE, Preview
from .songstrip import SongStrip

AT_ONCE = 2                 # songs listened through at the same time
OTHER = 'other'
FOLDER = 'Song videos'


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    found = Signal(list, list)              # songs, pictures
    read = Signal(object, object)           # path, Song or an error
    began = Signal(int)
    moved = Signal(int, float, str)
    ended = Signal(int, object)


class _Teller:
    """maker.make_all's ``tell``: plain calls turned into signals."""

    def __init__(self, told: _Told):
        self.began, self.moved, self.ended = told.began.emit, told.moved.emit, told.ended.emit


class SongVideoPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.choice = logic.usable(ctx.settings.section('song_video', logic.DEFAULTS))
        self.rows: dict[int, rows.Row] = {}
        self.row: rows.Row | None = None            # the open one
        self._next_key = 1
        self.job = None
        self._heard = 0.0                           # where the player was a moment ago
        self._shown = 0                             # which of the open song's pictures is seen
        self.told = _Told(self)
        self.told.found.connect(self._found)
        self.told.read.connect(self._read)
        self.told.began.connect(self._began)
        self.told.moved.connect(self._moved)
        self.told.ended.connect(self._ended)
        self.drawer = Drawer(self)
        self.drawer.drawn.connect(self._show_pictures)
        self.drawer.broken.connect(self._picture_broken)
        self.player = Player(self)
        self.player.moved.connect(self._player_moved)
        self.player.state_changed.connect(self._show_playing)
        self.player.ended.connect(lambda: self._go(self.row.song.start) if self.row else None)
        self.player.failed.connect(lambda text: self.ctx.bus.message.emit(text))
        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty())
        self.stack.addWidget(self._work())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command_line())
        layout.addWidget(self.stack, 1)
        self._shortcuts()
        self._refresh()

    # ----- the parts of the page -----
    @property
    def look(self) -> logic.Look:
        return logic.Look(self.choice['shape'], self.choice['fit'], self.choice['colour'])

    def _command_line(self) -> QWidget:
        outer = QWidget()
        line = QHBoxLayout(outer)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.shape = Segmented([(key, key) for key in logic.SHAPES], self.choice['shape'], big=True)
        for key, item in self.shape.buttons.items():
            item.setToolTip(texts.SHAPE_TIPS[key])
        self.shape.on_change(lambda key: self._choose('shape', key))
        self.fit = Pick(texts.FITS, texts.FIT, self.choice['fit'], texts.FIT_TIPS)
        self.fit.picked.connect(lambda key: self._choose('fit', key))
        self.colour = Pick({**texts.COLOURS, OTHER: texts.OTHER_COLOUR}, texts.COLOUR, logic.COLOURS[0])
        self.colour.picked.connect(self._pick_colour)
        self.swatch = QLabel()
        self.main = button('', self.press, 'main')
        line.addWidget(self.shape)
        line.addSpacing(18)
        line.addWidget(self.fit)
        line.addSpacing(14)
        line.addWidget(self.swatch)
        line.addSpacing(8)
        line.addWidget(self.colour)
        line.addStretch(1)
        line.addWidget(self.main)
        self._show_colour()
        theme.bind(self.swatch, self._draw_colour)          # drawn again in another look
        return outer

    def _empty(self) -> QWidget:
        outer = QWidget()
        around = QVBoxLayout(outer)
        around.setContentsMargins(theme.SIDE, 8, theme.SIDE, theme.SIDE)
        area = QFrame()
        area.setProperty('role', 'drop')
        inside = QVBoxLayout(area)
        inside.setContentsMargins(28, 26, 28, 26)
        line = QHBoxLayout()
        line.setSpacing(24)
        line.addWidget(label(texts.DROP_HERE, 'big_title'))
        line.addWidget(button(texts.CHOOSE_FILES, self.choose_files, 'line'))
        line.addStretch(1)
        inside.addLayout(line)
        inside.addSpacing(12)
        inside.addWidget(label(texts.DROP_NOTE, 'dim', wrap=True))
        inside.addStretch(1)
        around.addWidget(area)
        return outer

    def _work(self) -> QWidget:
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        middle = QHBoxLayout()
        middle.setContentsMargins(theme.SIDE, 8, theme.SIDE, 10)
        middle.setSpacing(20)
        self.preview = Preview()
        self.preview.resized.connect(self._fit_preview)
        middle.addWidget(self.preview)
        middle.addWidget(self._songs(), 1)
        layout.addLayout(middle, 1)
        layout.addWidget(self._playing_line())
        self.strip = SongStrip()
        self.strip.went.connect(lambda seconds, _dragging: self._go(seconds))
        self.strip.moved.connect(self._edge_moved)
        layout.addWidget(self.strip)
        layout.addSpacing(8)
        return outer

    def _songs(self) -> QWidget:
        """The list, and what belongs to the open song."""
        side = QWidget()
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        top = QHBoxLayout()
        top.setSpacing(0)
        self.count = label('', 'dim')
        self.add_songs = button(texts.ADD_SONGS, self.choose_songs)
        self.clear = button(texts.CLEAR, self.clear_list, tip=texts.CLEAR_TIP)
        top.addWidget(self.count)
        top.addStretch(1)
        top.addWidget(self.add_songs)
        top.addWidget(self.clear)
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

        self.picture_words = ShortLabel()
        self.add_pictures = button(texts.ADD_PICTURES, self.choose_pictures, 'outlined')
        self.earlier = self._key('caret-left', texts.EARLIER, lambda: self._shift_picture(-1))
        self.later = self._key('caret-right', texts.LATER, lambda: self._shift_picture(1))
        self.remove = self._key('close', texts.REMOVE_PICTURE, self._remove_picture)
        shown = QHBoxLayout()
        shown.setSpacing(4)
        shown.addWidget(self.picture_words, 1)
        for item in (self.earlier, self.later, self.remove, self.add_pictures):
            shown.addWidget(item)
        lengths = {seconds: texts.FADE_SECONDS.format(seconds=seconds) if seconds else texts.NO_FADE for seconds in logic.FADES}
        self.fades = {}
        faded = QHBoxLayout()
        faded.setSpacing(8)
        for key, name, tip in (('fade_in', texts.FADE_IN, texts.FADE_IN_TIP), ('fade_out', texts.FADE_OUT, texts.FADE_OUT_TIP)):
            pick = Pick(lengths, name, self.choice[key])
            pick.setToolTip(tip)
            pick.picked.connect(lambda seconds, key=key: self._fade(key, seconds))
            faded.addWidget(label(name, 'dim'))
            faded.addWidget(pick)
            faded.addSpacing(10)
            self.fades[key] = pick
        faded.addStretch(1)
        self.note = label('', 'dim', wrap=True)
        self.note.setMinimumHeight(36)
        self.note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        column.addLayout(top)
        column.addSpacing(2)
        column.addWidget(self.scroll, 1)
        column.addSpacing(8)
        column.addLayout(shown)
        column.addSpacing(8)
        column.addLayout(faded)
        column.addSpacing(8)
        column.addWidget(self.note)
        return side

    def _key(self, icon: str, name: str, slot):
        key = button('', slot, 'icon', name)
        key.setAccessibleName(name)
        set_icon(key, icon, theme.ICON)
        key.setIconSize(QSize(theme.ICON, theme.ICON))
        key.setFixedWidth(30)
        return key

    def _playing_line(self) -> QWidget:
        outer = QWidget()
        line = QHBoxLayout(outer)
        line.setContentsMargins(theme.SIDE - 6, 0, theme.SIDE, 8)
        line.setSpacing(6)
        self.back = self._key('skip-back', texts.TO_START, self.to_start)
        self.play = self._key('play', texts.PLAY, self.toggle)
        self.clock = label('', 'clock')
        self.clock.setAccessibleName(texts.NOW)
        self.start = button(texts.START_HERE, self.start_here, 'outlined')
        self.end = button(texts.END_HERE, self.end_here, 'outlined')
        self.length = label('', 'data')
        self.whole = button(texts.WHOLE_SONG, self.whole_song)
        for item in (self.back, self.play):
            line.addWidget(item)
        line.addSpacing(6)
        line.addWidget(self.clock)
        line.addSpacing(14)
        line.addWidget(self.start)
        line.addWidget(self.end)
        line.addSpacing(10)
        line.addWidget(self.length)
        line.addWidget(self.whole)
        line.addStretch(1)
        return outer

    def _shortcuts(self):
        for keys, slot, what, shown_on in (
                ('Space', self.toggle, texts.PLAY, self.play), ('Home', self.to_start, texts.TO_START, self.back),
                ('Left', lambda: self._go(self.player.position - 1), texts.SECOND_BACK, None),
                ('Right', lambda: self._go(self.player.position + 1), texts.SECOND_ON, None),
                ('I', self.start_here, texts.START_HERE, self.start), ('O', self.end_here, texts.END_HERE, self.end),
                ('Up', lambda: self._step_song(-1), texts.SONG_BEFORE, None),
                ('Down', lambda: self._step_song(1), texts.SONG_AFTER, None)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)

    # ----- choices for all songs -----
    def _choose(self, key: str, value):
        self.choice[key] = value
        self.ctx.settings.update_section('song_video', **self.choice)
        self._changed()

    def _pick_colour(self, key: str):
        if key == OTHER:
            chosen = QColorDialog.getColor(QColor(self.choice['colour']), self, texts.COLOUR)
            named = {QColor(name).name(): name for name in logic.COLOURS}
            key = named.get(chosen.name(), chosen.name()) if chosen.isValid() else self.choice['colour']
        self._choose('colour', key)
        self._show_colour()

    def _show_colour(self):
        """The chosen colour: its name (another one than black or white: its number), and a small square of it."""
        colour = self.choice['colour']
        self.colour.set_value(colour if colour in texts.COLOURS else OTHER)
        self.colour.setText(texts.COLOURS.get(colour, colour))
        self.colour.setAccessibleName(f'{texts.COLOUR}: {self.colour.text()}')
        self._draw_colour()

    def _draw_colour(self):
        colour = self.choice['colour']
        square = QPixmap(18, 18)
        square.fill(Qt.GlobalColor.transparent)
        painter = QPainter(square)
        corner = min(4, theme.look().corner)
        theme.fill(painter, QRect(0, 0, 18, 18), theme.PALETTE['edge'], corner)
        theme.fill(painter, QRect(1, 1, 16, 16), colour, corner and corner - 1)
        painter.end()
        self.swatch.setPixmap(square)

    # ----- adding -----
    def _ask_files(self, title: str, kinds: list[tuple[str, frozenset]]) -> list[str]:
        filters = [f'{name} ({" ".join(f"*{suffix}" for suffix in sorted(suffixes))})' for name, suffixes in kinds]
        where = str(self.row.song.path.parent) if self.row else ''
        return QFileDialog.getOpenFileNames(self, title, where, ';;'.join([*filters, f'{texts.ALL_FILES} (*)']))[0]

    def choose_files(self):
        self._take(self._ask_files(texts.CHOOSE_TITLE, [(texts.SONGS_AND_PICTURES, media.AUDIO | pictures.KINDS)]))

    def choose_songs(self):
        self._take(self._ask_files(texts.CHOOSE_TITLE, [(texts.SONGS, media.AUDIO)]))

    def choose_pictures(self):
        self._take(self._ask_files(texts.CHOOSE_PICTURES_TITLE, [(texts.PICTURES, pictures.KINDS)]))

    def _take(self, chosen):
        if chosen and (reason := self.accept_files(chosen)):
            self.ctx.bus.message.emit(reason)

    def working(self) -> bool:
        return self.job is not None and self.job.active

    def accept_files(self, paths) -> str | None:
        """Songs join the list, pictures go to the open song (songs that come along: to the first of them)."""
        if self.working():
            return busy_note(texts.TITLE)
        if not self.rows and all(media.kind_of(path) == 'image' for path in paths):
            return texts.SONG_FIRST
        mine = []

        def read(job):
            found, _skipped = media.collect(paths, ('audio', 'image'))
            songs = [path for path in found if media.kind_of(path) != 'image']
            mine.extend(songs)
            self.told.found.emit(songs, [path for path in found if media.kind_of(path) == 'image'])

            def one(_number, path):
                job.token.check()
                try:
                    self.told.read.emit(path, sound.read_song(path, job.token))
                except Cancelled:
                    raise
                except MultitoolError as error:
                    self.told.read.emit(path, error)
                except OSError as error:
                    self.told.read.emit(path, any_file_problem(error))
            parallel.run_all(one, songs, workers=AT_ONCE, cancel=job.token)
            return True
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=lambda done: self._all_read(done, mine), ask_before_close=False)
        return None

    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def _found(self, songs: list, images: list):
        listed = {row.song.path for row in self.rows.values()}
        fresh = [path for path in songs if path not in listed]
        first = None
        for path in fresh:
            row = rows.Row(self._next_key, logic.Song(path, fade_in=self.choice['fade_in'], fade_out=self.choice['fade_out']))
            row.opened.connect(self.open_row)
            row.action.connect(lambda row: show_file(row.made.path, self))
            row.off.connect(self.take_off)
            row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            row.customContextMenuRequested.connect(lambda spot, row=row: self._menu(row, spot))
            self.rows[self._next_key] = row
            self._next_key += 1
            self.column.insertWidget(self.column.count() - 1, row)
            first = first or row
        if first is not None:
            self.open_row(first)
        usable = [path for path in images if path.suffix.lower() in pictures.KINDS]
        if self.row is not None and usable:
            self._add_pictures(usable)
        odd = [path for path in images if path not in usable]
        if odd:
            self.ctx.bus.message.emit(texts.PICTURE_KIND.format(name=odd[0].name))
        elif songs and not fresh and not images:
            self.ctx.bus.message.emit(texts.ALREADY.format(count=len(songs)))
        elif not songs and not images:
            self.ctx.bus.message.emit(texts.NOTHING_FOUND)
        elif usable and self.row is None:
            self.ctx.bus.message.emit(texts.SONG_FIRST)
        self._refresh()

    def _read(self, path, outcome):
        for row in self.rows.values():
            if row.song.path == path and row.state == rows.READING:
                if isinstance(outcome, Exception):
                    row.set_state(rows.FAILED, error=outcome)
                else:                               # what was given to it while it was read stays
                    outcome.pictures, outcome.fade_in, outcome.fade_out = row.song.pictures, row.song.fade_in, row.song.fade_out
                    row.song = outcome
                    row.set_state(rows.READY)
                if row is self.row:
                    self._open_song()
        self._refresh()

    def _all_read(self, done, paths):
        if done is None:                            # stopped before their turn: off the list, so they can be added again
            for row in [row for row in self.rows.values() if row.state == rows.READING and row.song.path in paths]:
                self.take_off(row)

    # ----- the list -----
    def open_row(self, row):
        if row is self.row or row.key not in self.rows:
            return
        self.row = row
        for other in self.rows.values():
            other.set_open(other is row)
        QTimer.singleShot(0, row, lambda: moves.scroll_into_view(self.scroll, row))
        self._open_song()
        self._refresh()

    def _open_song(self):
        self.player.close()
        song = self.row.song
        self._heard = song.start
        if song.clip is not None:
            self.player.open(song.clip)
            self._go(song.start)
        for key, pick in self.fades.items():
            pick.set_value(getattr(song, key))

    def _step_song(self, way: int):
        listed = list(self.rows.values())
        if self.row in listed:
            self.open_row(listed[min(len(listed) - 1, max(0, listed.index(self.row) + way))])

    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def take_off(self, row):
        if self.working() or row.key not in self.rows:
            return
        listed = list(self.rows.values())
        at = listed.index(row)
        del self.rows[row.key]
        self.column.removeWidget(row)
        row.hide()
        row.deleteLater()
        listed.remove(row)
        if row is self.row:
            self.row = None
            self.player.close()
            if listed:
                self.open_row(listed[min(at, len(listed) - 1)])
        self.drawer.forget({source for other in listed for source in other.song.used})
        self._refresh()

    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def clear_list(self):
        self.row = None
        self.player.close()
        for row in list(self.rows.values()):
            self.take_off(row)

    def _menu(self, row, spot):
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        if row.state == rows.DONE:
            menu.addAction(texts.SHOW_FILE, lambda: show_file(row.made.path, self))
            sendto.add_send_menu(menu, self.ctx.bus, 'song_video', lambda target: self._send(target, row.made.path))
        menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(row.song.path, self))
        menu.addSeparator()
        menu.addAction(texts.TAKE_OFF, lambda: self.take_off(row)).setEnabled(not self.working())
        menu.popup(row.mapToGlobal(spot))
        return menu

    def _send(self, target, path):
        self.ctx.bus.message.emit(sendto.send_files(self.ctx.bus, target, [path]))

    # ----- the pictures of the open song -----
    def _number(self) -> int:
        """Which of its pictures is seen now."""
        return self.row.song.picture_at(self.player.position) if self.row else 0

    def _add_pictures(self, paths):
        song = self.row.song
        had = len(song.pictures)
        song.pictures += [logic.Source(path) for path in paths if logic.Source(path) not in song.pictures]
        self._changed()
        if had:                                     # show the first new one
            self._go_to_picture(had)

    def _go_to_picture(self, number: int):
        song = self.row.song
        if song.clip is not None and song.pictures:
            self._go(song.start + (number + 0.5) * (song.end - song.start) / len(song.pictures))

    def _shift_picture(self, way: int):
        if self.row is None or self.working():
            return
        listed, number = self.row.song.pictures, self._number()
        if 0 <= number + way < len(listed):
            listed[number], listed[number + way] = listed[number + way], listed[number]
            self._go_to_picture(number + way)
            self._changed()

    def _remove_picture(self):
        if self.row is not None and self.row.song.pictures and not self.working():
            del self.row.song.pictures[self._number()]
            self._changed()

    def _picture_broken(self, source, reason: str):
        """It is taken out everywhere, and the bottom bar says why."""
        for row in self.rows.values():
            song = row.song
            song.pictures = [picture for picture in song.pictures if picture != source]
            if song.cover == source:
                song.cover = None
                song.notes = (*song.notes, reason)
        if source.cover is None:
            self.ctx.bus.message.emit(reason)
        self._changed()

    def _show_pictures(self):
        song = self.row.song if self.row else None
        used, look = song.used if song else [], self.look
        self._shown = number = min(self._number(), max(0, len(used) - 1))
        self.drawer.want(used, look, number)
        small = [self.drawer.small.get((source, look)) for source in used]
        self.strip.set_song(song, small, look.shape)
        large = (self.drawer.large.get((used[number], look)) or small[number]) if used else None
        asking = song is not None and song.clip is not None and not used
        if self.preview.shows(large, asking):
            return
        with moves.change(self.preview, duration=motion.QUICK):
            self.preview.show_picture(large, asking=asking)

    # ----- listening, and the part -----
    def toggle(self):
        if self.row is not None and self.row.song.clip is not None:
            self.player.toggle()

    def to_start(self):
        if self.row is not None:
            self._go(self.row.song.start)

    def _go(self, seconds: float):
        if self.row is not None and self.row.song.clip is not None:
            self._heard = min(self.row.song.seconds, max(0.0, seconds))
            self.player.seek(self._heard)

    def _player_moved(self, seconds: float):
        song = self.row.song if self.row else None
        if song is None or song.clip is None:
            return
        before, self._heard = self._heard, seconds
        self.player.set_volume(song.loudness_at(seconds))
        if self.player.playing and before < song.end <= seconds:        # it went over the end of the part
            self.player.pause()
            self._go(song.start)
            return
        self.strip.set_now(seconds)
        self.clock.setText(words.clock(seconds, 1))
        if song.picture_at(seconds) != self._shown:
            self._show_picture_line()
            self._show_pictures()

    def _show_playing(self, playing: bool):
        set_icon(self.play, 'pause' if playing else 'play', theme.ICON)
        self.play.setAccessibleName(texts.PAUSE if playing else texts.PLAY)

    def _can_mark(self) -> bool:
        return self.row is not None and self.row.song.clip is not None and not self.working()

    def start_here(self):
        if self._can_mark():
            self.row.song.mark(start=self.player.position)
            self._changed()

    def end_here(self):
        if self._can_mark():
            self.row.song.mark(end=self.player.position)
            self._changed()

    def whole_song(self):
        if self._can_mark():
            self.row.song.mark_whole()
            self._changed()

    def _edge_moved(self, side: str, seconds: float, _dragging: bool):
        if self._can_mark():
            song = self.row.song
            song.push(side, seconds)
            self._go(song.start if side == 'start' else song.end)
            self._changed()

    def _fade(self, key: str, seconds: int):
        self.choice[key] = seconds                  # the next songs start with it
        self.ctx.settings.update_section('song_video', **self.choice)
        if self.row is not None:
            setattr(self.row.song, key, seconds)
        self._changed()

    # ----- making -----
    def _todo(self) -> list:
        """What can be made and is not there yet as it is asked for now; when all of it is there, all of it again."""
        able = [row for row in self.rows.values() if row.song.clip is not None and row.song.used and row.state != rows.READING]
        return [row for row in able if row.state != rows.DONE] or able

    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        elif self.main.isEnabled() and (chosen := self._todo()):
            self._make(chosen)

    def _make(self, chosen: list):
        self.player.pause()
        orders = {row.key: row.song.order(self.look) for row in chosen}
        for row in chosen:
            row.made_from = orders[row.key]
            row.set_state(rows.WAITING)
        tell, root = _Teller(self.told), safety.output_folder()
        self.job = self.ctx.jobs.submit(texts.JOB_MAKE.format(count=len(orders)), texts.TITLE,
                                        lambda job: maker.make_all(job, orders, self.ctx.guard(root), FOLDER, tell),
                                        on_done=lambda _made: self._over())
        self._refresh()

    def _began(self, key: int):
        if (row := self.rows.get(key)) is not None and self.working():
            row.set_state(rows.WORKING)
            self._refresh()

    def _moved(self, key: int, percent: float, line: str):
        row = self.rows.get(key)
        if row is not None and row.state == rows.WORKING:
            row.moved(percent)
            if row is self.row:
                self.strip.show_working(percent, True)
            self.ctx.bus.status.emit('song_video', line)

    def _ended(self, key: int, outcome):
        if (row := self.rows.get(key)) is None:
            return
        if isinstance(outcome, encode.Made):
            row.set_state(rows.DONE, made=outcome)
        else:
            row.set_state(rows.FAILED, error=outcome)
        self._refresh()

    def _over(self):
        """The job ended: done, stopped, or failed as a whole."""
        self.ctx.bus.status.emit('song_video', '')
        failed = self.job.state == FAILED
        for row in self.rows.values():
            if row.state in (rows.WAITING, rows.WORKING):
                if failed:
                    row.set_state(rows.FAILED, error=self.job.problem or MultitoolError(self.job.error))
                else:
                    row.set_state(rows.STOPPED)
        self._refresh()

    # ----- the look of it all -----
    def _changed(self):
        """Something about a video is different now: one made before is no longer what is asked for."""
        for row in self.rows.values():
            if row.state in (rows.DONE, rows.STOPPED) or row.state == rows.FAILED and row.song.clip is not None:
                if row.made_from != row.song.order(self.look):
                    row.set_state(rows.READY)
        self._refresh()

    def _gliding(self) -> list:
        """Where a change is seen as a movement: around the strip, whose line goes on while the song plays."""
        return [part.parentWidget() for part in (self.main, self.count, self.length)]

    @moves.gliding(_gliding)
    def _refresh(self):
        working, song = self.working(), self.row.song if self.row else None
        readable = song is not None and song.clip is not None
        self.stack.setCurrentIndex(1 if self.rows else 0)
        for item in (self.swatch, self.colour):
            item.setVisible(self.choice['fit'] == logic.PLAIN)
        self.count.setText(texts.COUNT.format(count=len(self.rows)))
        for row in self.rows.values():
            row.show_state()
        for item in (self.shape, self.fit, self.colour, self.add_songs, self.clear, self.add_pictures):
            item.setEnabled(not working)
        for item in (*self.fades.values(), self.start, self.end, self.whole):
            item.setEnabled(readable and not working)
        for item in (self.play, self.back):
            item.setEnabled(readable)
        self.length.setVisible(readable)
        self.whole.setVisible(readable and not song.whole)
        if readable:
            length = texts.FADE_SECONDS.format(seconds=f'{song.end - song.start:.1f}') if song.end - song.start < 60 else \
                words.clock(song.end - song.start)
            self.length.setText(texts.WHOLE_LENGTH.format(length=length) if song.whole else texts.PART_LENGTH.format(
                start=words.clock(song.start, 1), end=words.clock(song.end, 1), length=length))
        else:
            self.clock.setText(words.clock(0, 1))
        busy = self.row is not None and self.row.state == rows.WORKING
        self.strip.show_working(self.row.percent if busy else None, working)
        self._fit_preview()
        self._show_picture_line()
        self._show_pictures()
        self._show_note()
        self._show_main()

    def _fit_preview(self):
        self.preview.fit(self.choice['shape'], self.width() * LARGEST_SHARE - theme.SIDE)

    def _show_picture_line(self):
        song, working = self.row.song if self.row else None, self.working()
        own = song.pictures if song else []
        number = self._number()
        if own:
            number = min(number, len(own) - 1)
            name = own[number].path.name
            said = (texts.ONE_PICTURE.format(name=name) if len(own) == 1 else
                    texts.PICTURE_OF.format(number=number + 1, count=len(own), name=name))
        else:
            said = texts.THE_COVER if song and song.cover else texts.NONE_YET
        if said != self.picture_words.text():
            self.picture_words.set_words(said)
        for key, possible in ((self.earlier, number > 0), (self.later, number + 1 < len(own)), (self.remove, bool(own))):
            key.setVisible(len(own) > 1 or key is self.remove and bool(own))
            key.setEnabled(possible and not working)

    def _show_note(self):
        """What there is to say about the open song: a problem, else a warning, else where a video this long does well."""
        row, song = self.row, self.row.song if self.row else None
        amber, said, tip = False, '', ''
        if row is None or row.state == rows.READING:
            pass
        elif row.state == rows.FAILED:
            amber, said = True, str(row.error or '')
        elif song.notes or not song.used:
            amber, said = True, ' '.join([*song.notes, *([] if song.used else [texts.NO_PICTURE_NOTE])])
        else:
            said = logic.hint(song.end - song.start, self.choice['shape'])
            tip = texts.HINT_TIP.format(date=limits.LOOKED_UP)
        set_role(self.note, 'warning' if amber else 'dim')
        self.note.setText(said)
        self.note.setToolTip(tip)

    def _show_main(self):
        working = self.working()
        stopping = working and self.job.token.cancelled
        todo = self._todo()
        reading = any(row.state == rows.READING for row in self.rows.values())
        set_role(self.main, 'line' if working else 'main')
        self.main.setFont(theme.font(theme.STRONG, 600))
        self.main.setText(texts.STOPPING if stopping else texts.STOP if working else texts.MAKE.format(count=max(1, len(todo))))
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(not stopping if working else bool(todo) and not reading)
        self.main.setToolTip('' if self.main.isEnabled() or working else texts.STILL_READING if reading else
                             texts.PICTURE_FIRST if any(row.lacks_picture() for row in self.rows.values()) else texts.NOTHING_TO_MAKE)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._fit_preview()

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def shutdown(self):
        self.drawer.stop()
        self.player.close()

"""The Song to video page: a command line, the picture as it will be saved beside the list of songs, and the open song's strip."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QObject, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QColorDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from core import encode, intake, media, motion, moves, parallel, safety, theme, timefield, words
from core.bus import busy_note
from core.encode import limits
from core.details import add_details_action, add_details_key
from core.emptypage import EmptyPage
from core.errors import Cancelled, MultitoolError, any_file_problem
from core.ingroups import InGroups
from core.jobs import FAILED
from core.playback import Player
from core.result import ResultRow, add_result_actions
from core.shortlabel import ShortLabel
from core.timefield import TimeMark
from core.volume import PageVolume
from core.widgets import Pick, Segmented, add_shortcut, add_undo_keys, button, label, page, set_action, set_icon, show_file

from . import leftover, logic, maker, pictures, rows, sound, steps, texts
from .drawer import Drawer
from .preview import LARGEST_SHARE, Preview
from .songstrip import SongStrip
from .undoing import Undoing

AT_ONCE = 2                 # songs listened through at the same time
MANY = 20                   # songs: from here on what is read one by one is shown for several together
APART = 6                   # px between the parts of the line under the picture
OTHER = 'other'
FOLDER = 'Song videos'


class _Told(QObject):
    """Brings news from the working threads to the window's thread."""
    found = Signal(list, list, str)         # songs, pictures, words about the rest
    read = Signal(object, object)           # path, Song or an error
    began = Signal(int)
    moved = Signal(int, float, str)
    ended = Signal(int, object)


class _Teller:
    """maker.make_all's ``tell``: plain calls turned into signals. What is over is also crossed off the ``notes``."""

    def __init__(self, told: _Told, orders: dict, notes):
        self.began, self.moved, self._told, self._orders, self._notes = told.began.emit, told.moved.emit, told, orders, notes

    def ended(self, key: int, outcome):
        self._notes.done(self._orders[key].clip.path)
        self._told.ended.emit(key, outcome)


class SongVideoPage(Undoing, QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        self.choice = logic.usable(ctx.settings.section('song_video', logic.DEFAULTS))
        self.rows: dict[int, rows.Row] = {}
        self.row: rows.Row | None = None            # the open one
        self._next_key = 1
        self.notes = None                           # what the job at work still has to do (core/unfinished.py)
        self.before = leftover.found()              # what a crash left undone, until it is answered
        self._again: dict = {}                      # path -> how the song stood in the list before the crash
        self._coming = InGroups(self, self._put_in, self._came_all)      # steps.Kept: songs that have no line yet
        self._start_history()
        self._making: tuple = ()                    # the keys of the videos that are made now
        self._batch: tuple | None = None            # (made, failed) keys of the last batch, while the line below shows it
        self._soon = QTimer(self)                   # many are read at once: the page is brought up to date for several together
        self._soon.setSingleShot(True)
        self._soon.setInterval(40)
        self._soon.timeout.connect(lambda: self._show(every_row=False))
        self.job, self._waits = None, ''            # ``_waits``: what is said while another page's video is being made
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
        self.stack.addWidget(EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILES, self.choose_files)], texts.DROP_NOTE,
                                       under_keys=True))
        self.work = self._work()
        self.stack.addWidget(self.work)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command_line())
        layout.addWidget(self._offer())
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
        self.shape = Segmented([(key, texts.SHAPES[key]) for key in logic.SHAPES], self.choice['shape'], big=True)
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
        theme.bind(self.swatch, self._draw_colour)          # drawn again in light and dark
        return outer

    def _offer(self) -> QWidget:
        """After a crash: what was not finished then. It is only offered; nothing starts by itself."""
        self.offer = QWidget()
        line = QHBoxLayout(self.offer)
        line.setContentsMargins(theme.SIDE, 4, theme.SIDE - 9, 8)
        line.setSpacing(8)
        count, total = (len(self.before.songs), self.before.total) if self.before else (0, 0)
        self.offer_words = label((texts.LEFT_SOME if count < total else texts.LEFT_ALL).format(count=count, total=total))
        line.addWidget(self.offer_words)
        line.addSpacing(8)
        self.put_back = button(texts.PUT_BACK.format(count=count), lambda: self._answer(True), 'outlined', texts.PUT_BACK_TIP)
        self.forget = button(texts.FORGET, lambda: self._answer(False))
        line.addWidget(self.put_back)
        line.addWidget(self.forget)
        line.addStretch(1)
        return self.offer

    def _answer(self, wanted: bool):
        """To the offer. The question does not come again, whatever the answer is."""
        before, self.before = self.before, None
        before.forget()
        with moves.change(self):
            self._refresh()
        if wanted:
            for key in ('shape', 'fit', 'colour'):
                self._choose(key, before.choice[key])
            self.shape.set_value(self.choice['shape'])
            self.fit.set_value(self.choice['fit'])
            self._show_colour()
            self._again.update(before.songs)
            self._take([str(path) for path in before.songs])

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
        self.note = ResultRow(self.ctx.bus, 'song_video', room=theme.KEY)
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
        self.gaps: list[tuple] = []                 # between its groups: (the gap, px)
        line.setContentsMargins(theme.SIDE - 6, 0, theme.SIDE, 8)
        line.setSpacing(APART)
        self.back = self._key('skip-back', texts.TO_START, self.to_start)
        self.play = self._key('play', texts.PLAY, self.toggle)
        self.clock = label('', 'clock')
        self.clock.setAccessibleName(texts.NOW)
        self.start = button(texts.START_HERE, self.start_here, 'outlined')
        self.end = button(texts.END_HERE, self.end_here, 'outlined')
        self.begins = TimeMark(texts.BEGINS, outer, digits=1)       # a click makes a field of it: 12:30
        self.begins.typed.connect(lambda seconds: self._time_typed('start', seconds))
        self.ends = TimeMark(texts.ENDS, outer, digits=1)
        self.ends.typed.connect(lambda seconds: self._time_typed('end', seconds))
        self.between = label(texts.PART_BETWEEN, 'data')
        self.length = label('', 'data')
        self.whole = button(texts.WHOLE_SONG, self.whole_song)
        for item in (self.back, self.play):
            line.addWidget(item)
        self._gap(line, 6)
        line.addWidget(self.clock)
        self._gap(line, 14)
        line.addWidget(self.start)
        line.addWidget(self.end)
        self._gap(line, 10)
        for item in (self.begins, self.between, self.ends):
            line.addWidget(item)
        self._gap(line, 6)
        line.addWidget(self.length)
        line.addWidget(self.whole)
        line.addStretch(1)
        self.volume = PageVolume(self.ctx, self.player)
        line.addWidget(self.volume)
        self.playing_line = outer
        return outer

    def _gap(self, line: QHBoxLayout, wide: int):
        line.addSpacing(wide)
        self.gaps.append((line.itemAt(line.count() - 1).spacerItem(), wide))

    def _space(self, share: float):
        """The gaps in the line under the picture: this much of what they are with room."""
        line = self.playing_line.layout()
        for gap, wide in self.gaps:
            gap.changeSize(round(wide * share), 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        line.setSpacing(round(APART * share))
        line.invalidate()

    def _shortcuts(self):
        add_details_key(self, self._details_of_open)
        for keys, slot, what, shown_on in (
                ('Ctrl+O', self.choose_files, texts.CHOOSE_TITLE, None), ('Ctrl+S', self._start_key, texts.MAKE.format(count=1), None),
                ('Space', self.toggle, texts.PLAY, self.play), ('Home', self.to_start, texts.TO_START, self.back),
                ('Left', lambda: self._go(self.player.position - 1), texts.SECOND_BACK, None),
                ('Right', lambda: self._go(self.player.position + 1), texts.SECOND_ON, None),
                ('I', self.start_here, texts.START_HERE, self.start), ('O', self.end_here, texts.END_HERE, self.end),
                ('Up', lambda: self._step_song(-1), texts.SONG_BEFORE, None),
                ('Down', lambda: self._step_song(1), texts.SONG_AFTER, None)):
            add_shortcut(self, keys, slot, shown_on=shown_on, what=what)
        self.volume.add_keys(self, up_down=False)
        add_undo_keys(self, self.undo, self.redo)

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
        theme.fill(painter, QRect(0, 0, 18, 18), theme.PALETTE['edge'], 4)
        theme.fill(painter, QRect(1, 1, 16, 16), colour, 3)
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
            self.ctx.bus.show_tool.emit('song_video')       # (sent from another page: the song is added here)
            return texts.SONG_FIRST
        mine = []

        def read(job):
            taken = intake.take(paths, ('audio', 'image'))
            songs = [path for path in taken.files if media.kind_of(path) != 'image']
            mine.extend(songs)
            self.told.found.emit(songs, [path for path in taken.files if media.kind_of(path) == 'image'],
                                 taken.note() if taken.files else taken.nothing())
            return self._listen(job, songs)
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, read, on_done=lambda done: self._all_read(done, mine), ask_before_close=False)
        return None

    def _listen(self, job, songs: list) -> bool:
        """In a job: each song is read from start to end."""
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

    def _read_again(self, paths: list):
        """Songs that came back to the list, and whose reading had been stopped."""
        self.ctx.jobs.submit(texts.JOB_ADD, texts.TITLE, lambda job: self._listen(job, paths),
                             on_done=lambda done: self._all_read(done, paths), ask_before_close=False)

    @moves.gliding(lambda self: [self], duration=motion.NORMAL)
    def _found(self, songs: list, images: list, note: str):
        listed = {row.song.path for row in self.rows.values()} | {one.song.path for one in self._coming.left}
        fresh = [path for path in songs if path not in listed]
        before = self._next_key
        if fresh:
            new = [self._new(path) for path in fresh]
            self.history.change(steps.Songs(True, tuple(one.key for one in new)))
            self._batch = None
            self._coming.add(new)                   # the first ones at once, the others in groups below them
        if before in self.rows:
            self.open_row(self.rows[before])
        usable = [path for path in images if path.suffix.lower() in pictures.KINDS]
        if self.row is not None and usable:
            self._add_pictures(usable)
        odd = [path for path in images if path not in usable]
        if odd:
            self.ctx.bus.message.emit(texts.PICTURE_KIND.format(name=odd[0].name))
        elif songs and not fresh and not images:
            self.ctx.bus.message.emit(' '.join(filter(None, (texts.ALREADY.format(count=len(songs)), note))))
        elif usable and self.row is None:
            self.ctx.bus.message.emit(texts.SONG_FIRST)
        elif note:
            self.ctx.bus.message.emit(note)
        self._refresh()

    def _new(self, path) -> steps.Kept:
        song = logic.Song(path, fade_in=self.choice['fade_in'], fade_out=self.choice['fade_out'])
        if (again := self._again.get(path)) is not None:
            song.pictures = [logic.Source(one) for one in again.pictures]       # (one that is gone is taken out, and it is said)
            song.fade_in, song.fade_out = again.fade_in, again.fade_out
        self._next_key += 1
        return steps.Kept(self._next_key - 1, song, rows.READING)

    def _put_in(self, kept: steps.Kept):
        """Its line, at its place: a new song at the end, one that comes back where it was."""
        row = rows.Row(kept.key, kept.song)
        state = kept.state
        if state in (rows.DONE, rows.STOPPED, rows.FAILED) and kept.song.clip is not None and kept.made_from != kept.song.order(self.look):
            state = rows.READY                      # the choices were changed while it was off the list
        row.set_state(state, made=kept.made, error=kept.error)
        row.made_from = kept.made_from
        row.opened.connect(self._clicked)
        row.action.connect(lambda row: show_file(row.made.path, self))
        row.off.connect(self.take_off)
        row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        row.customContextMenuRequested.connect(lambda spot, row=row: self._menu(row, spot))
        place = sum(1 for key in self.rows if key < kept.key)
        later = place < len(self.rows)
        self.rows[kept.key] = row
        if later:
            self.rows = dict(sorted(self.rows.items()))
        self.column.insertWidget(place, row)
        if kept.key == self._reopen:
            self._reopen = None
            self.open_row(row)

    def _read(self, path, outcome):
        waiting = [row for row in self.rows.values() if row.song.path == path and row.state == rows.READING]
        unseen = [one for one in (*self._coming.left, *self._away.values()) if one.song.path == path and one.state == rows.READING]
        for one in (*waiting, *unseen):
            self._was_read(one, outcome)
            self._away.pop(one.key, None)
        if self.row in waiting:
            self._open_song()
        if self.row in waiting or len(self.rows) < MANY:
            self._refresh()
        elif not self._soon.isActive():
            self._soon.start()

    def _was_read(self, one, outcome):
        """``one``: a line, or a song that has none at the moment."""
        again = self._again.pop(one.song.path, None)
        if isinstance(outcome, Exception):
            one.set_state(rows.FAILED, error=outcome)
        else:                                       # what was given to it while it was read stays
            song = replace(outcome, pictures=one.song.pictures, fade_in=one.song.fade_in, fade_out=one.song.fade_out)
            if again is not None:
                again.onto(song)
            one.song = song
            one.set_state(rows.READY)

    def _all_read(self, done, paths):
        if done is None:                            # stopped before their turn: off the list, so they can be added again
            for one in self._away.values():
                one.unread = one.unread or one.song.path in paths
            self._coming.drop(lambda one: one.state == rows.READING and one.song.path in paths)
            self._take_out({row.key for row in self.rows.values() if row.state == rows.READING and row.song.path in paths})

    # ----- the list -----
    def _clicked(self, row):
        self._reopen = None                         # the person chose: nothing else is opened by itself
        self.open_row(row)

    def open_row(self, row):
        if row is self.row or row.key not in self.rows:
            return
        with moves.change(self.work, duration=motion.QUICK, pressed=True):      # all of it is about another song now
            self.row = row
            self._batch = None
            for other in self.rows.values():
                other.set_open(other is row)
            self._open_song()
            self._refresh()
        QTimer.singleShot(0, row, lambda: moves.scroll_into_view(self.scroll, row))

    def _open_song(self):
        for item in (self.begins, self.ends):
            item.close_field()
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
            self._clicked(listed[min(len(listed) - 1, max(0, listed.index(self.row) + way))])

    def _details_of_open(self):
        if self.row is not None and self.row.state == rows.FAILED:
            self.row.show_details()

    def _menu(self, row, spot):
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        if row.state == rows.DONE:
            add_result_actions(menu, self.ctx.bus, 'song_video', [row.made.path], self)
            menu.addSeparator()
        if row.state == rows.FAILED:
            add_details_action(menu, row.show_details)
        menu.addAction(texts.SHOW_ORIGINAL, lambda: show_file(row.song.path, self))
        menu.addSeparator()
        menu.addAction(texts.TAKE_OFF, lambda: self.take_off(row)).setEnabled(not self.working())
        menu.popup(row.mapToGlobal(spot))
        return menu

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
            step = steps.Swapped(self.row.key, listed[number], listed[number + way])
            step.apply(listed)
            self.history.change(step)
            self._go_to_picture(number + way)
            self._changed()

    def _remove_picture(self):
        if self.row is not None and self.row.song.pictures and not self.working():
            listed, number = self.row.song.pictures, self._number()
            self.history.change(steps.Taken(self.row.key, listed[number], number))
            del listed[number]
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

    def _time_typed(self, side: str, seconds: float):
        if self._can_mark():
            song = self.row.song
            song.mark(**{side: seconds})
            self._go(song.start if side == 'start' else song.end)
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

    def _start_key(self):
        """Ctrl+S starts, with a time that is still being typed; it never stops what is at work."""
        if not self.working():
            self.press()

    def press(self):
        if self.working():
            self.job.cancel()
            self._refresh()
        elif problem := timefield.unsettled(self):
            self.ctx.bus.message.emit(problem)
        elif self.main.isEnabled() and (chosen := self._todo()):
            self._make(chosen)

    def _make(self, chosen: list):
        self.player.pause()
        orders = {row.key: row.song.order(self.look) for row in chosen}
        for row in chosen:
            row.made_from = orders[row.key]
            row.set_state(rows.WAITING)
        self._making, self._batch = tuple(orders), None
        self.notes = leftover.begin(orders.values(), self.look)
        tell, root = _Teller(self.told, orders, self.notes), safety.output_folder()
        self.job = self.ctx.jobs.submit(texts.JOB_MAKE.format(count=len(orders)), texts.TITLE,
                                        lambda job: maker.make_all(job, orders, self.ctx.guard(root), FOLDER, tell),
                                        on_done=lambda _made: self._over(), heavy=True, start=False)
        self._waits = ''
        self.job.changed.connect(self._turn)
        self.job.start()
        self._refresh()

    def _turn(self):
        """Another video is being made: these wait until that is over, and say so."""
        waits = self.job.message if self.working() and self.job.waiting else ''
        if waits != self._waits:
            self._waits = waits
            self.ctx.bus.status.emit('song_video', waits)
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
        if self.notes is not None:
            self.notes.end()
        self.ctx.bus.status.emit('song_video', '')
        failed = self.job.state == FAILED
        for row in self.rows.values():
            if row.state in (rows.WAITING, rows.WORKING):
                if failed:
                    row.set_state(rows.FAILED, error=self.job.problem or MultitoolError(self.job.error))
                else:
                    row.set_state(rows.STOPPED)
        self._sum_up(self._making)
        self._refresh()

    def _sum_up(self, keys):
        """After a batch that made more than one video, the line below offers all of them."""
        made, failed = (tuple(key for key in keys if key in self.rows and self.rows[key].state == state)
                        for state in (rows.DONE, rows.FAILED))
        self._batch = (made, failed) if len(made) > 1 else None

    def _batch_videos(self) -> list:
        """The videos of the last batch, while its lines still say what they said then; else none."""
        if self._batch is None or self.working():
            return []
        for keys, state in zip(self._batch, (rows.DONE, rows.FAILED)):
            if any(key not in self.rows or self.rows[key].state != state for key in keys):
                self._batch = None
                return []
        return [self.rows[key].made.path for key in self._batch[0]]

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
        self._show()

    def _show(self, every_row: bool = True):
        working, song = self.working(), self.row.song if self.row else None
        readable = song is not None and song.clip is not None
        across, unseen = self.work.sizePolicy().horizontalPolicy(), QSizePolicy.Policy.Ignored
        self.work.setSizePolicy(across, QSizePolicy.Policy.Preferred if self.rows else unseen)      # (takes no height while empty)
        self.stack.setCurrentIndex(1 if self.rows else 0)       # (after it: Qt does not look at the size of a hidden page again)
        self.offer.setVisible(self.before is not None and not working)
        for item in (self.swatch, self.colour):
            item.setVisible(self.choice['fit'] == logic.PLAIN)
        self.count.setText(texts.COUNT.format(count=len(self.rows)))
        for row in self.rows.values() if every_row else ():
            row.show_state()
        for item in (self.shape, self.fit, self.colour, self.add_songs, self.clear, self.add_pictures):
            item.setEnabled(not working)
        for item in (*self.fades.values(), self.start, self.end, self.begins, self.ends, self.whole):
            item.setEnabled(readable and not working)
        for item in (self.play, self.back):
            item.setEnabled(readable)
        for item in (self.begins, self.between, self.ends, self.length):
            item.setVisible(readable)
        self.whole.setVisible(readable and not song.whole)
        if readable:
            length = texts.FADE_SECONDS.format(seconds=f'{song.end - song.start:.1f}') if song.end - song.start < 60 else \
                words.clock(song.end - song.start)
            self.length.setText(texts.WHOLE_LENGTH.format(length=length) if song.whole else length)
            for mark, seconds in ((self.begins, song.start), (self.ends, song.end)):
                mark.set_seconds(seconds, most=song.seconds)
        else:
            self.clock.setText(words.clock(0, 1))
        self.volume.set_possible(readable)
        self._fit_volume()
        busy = self.row is not None and self.row.state == rows.WORKING
        self.strip.show_working(self.row.percent if busy else None, working)
        self._fit_preview()
        self._show_picture_line()
        self._show_pictures()
        self._show_note()
        self._show_main()

    def _fit_volume(self):
        """Beside the long times of a song of an hour, in a narrow window, only the speaker has room, and the line stands closer together."""
        line, song, clock, volume = self.playing_line.layout(), self.row.song if self.row else None, self.clock, self.volume
        self._space(1)
        longest = clock.fontMetrics().horizontalAdvance('0' * len(words.clock(song.seconds if song and song.clip else 0, 1)))
        wide = line.minimumSize().width() - clock.sizeHint().width() + longest + (volume.freed if volume.small else 0)
        volume.be_small(wide > self.width(), self)
        if volume.small:
            self._space(1 / 3)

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
        if self._waits and self.working():
            self.note.say(self._waits, role='dim')
        elif videos := self._batch_videos():
            self._say_batch(videos, said if amber else '')
        elif row is not None and row.state == rows.DONE:
            self.note.say(row.made.path.name, [row.made.path])
        else:
            self.note.say(said, sign='warning' if amber else '', role=None if amber else 'dim', tip=tip)

    def _say_batch(self, videos: list, warning: str):
        """``warning``: what there is to say against the open song; it is not lost behind the news of all."""
        made, failed = len(videos), len(self._batch[1])
        if self.row is not None and self.row.state == rows.FAILED:
            words_ = [texts.SUMMARY.format(count=made), texts.THIS_FAILED.format(reason=warning)]
        else:
            words_ = [texts.SUMMARY_FAILED.format(done=made, failed=failed) if failed else texts.SUMMARY.format(count=made), warning]
        self.note.say(' '.join(filter(None, words_)), videos, sign='warning' if failed or warning else None, newest=videos[-1], means='all')

    def _show_main(self):
        working = self.working()
        stopping = working and self.job.token.cancelled
        todo = self._todo()
        reading = bool(self._coming.left) or any(row.state == rows.READING for row in self.rows.values())
        set_action(self.main, working)
        self.main.setText(texts.STOPPING if stopping else texts.STOP if working else texts.MAKE.format(count=max(1, len(todo))))
        self.main.setAccessibleName(self.main.text())
        self.main.setEnabled(not stopping if working else bool(todo) and not reading)
        self.main.setToolTip('' if self.main.isEnabled() or working else texts.STILL_READING if reading else
                             texts.PICTURE_FIRST if any(row.lacks_picture() for row in self.rows.values()) else
                             texts.NONE_READABLE if self.rows else texts.NOTHING_TO_MAKE)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._fit_preview()
        self._fit_volume()

    # ----- what the window calls -----
    def hidden(self):
        self.player.pause()

    def shutdown(self):
        if self.notes is not None:
            self.notes.end()                        # closed by hand: nothing to offer
        self._coming.stop()
        self._soon.stop()
        self.drawer.stop()
        self.player.close()

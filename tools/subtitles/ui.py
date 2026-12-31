"""The Subtitles page: the picture at the chosen line beside the list of subtitles, the video that plays, and all their lines under them."""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from core import frames, intake, media, motion, moves, running, safety, theme, words
from core.bus import busy_note
from core.encode.progress import Meter
from core.emptypage import EmptyPage
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.flow import FlowRow
from core.playback.errands import Errands
from core.result import ResultRow
from core.shortlabel import ShortLabel
from core.subtitles import cues, files, texts as file_texts
from core.subtitles.cues import Words
from core.widgets import Pick, Segmented, add_shortcut, add_undo_keys, button, confirm, keep_until_closed, label, page, set_action, set_role

from . import drawn, edit, engine, entries, fonts, lines, maker, recovery, speech, texts
from .correcting import Correcting
from .offer import Offer
from .speech_window import SpeechWindow, track_names
from .stage import Stage
from .table import LineTable
from .transport import Transport

STILL = 1280, 1280                      # the largest picture that is drawn for the page
SHARE, ALONE = 0.46, 0.56               # of the page's width, at most; and while there are no subtitles at all
REFUSED_MS = 6000                       # so long it says that files were not taken, before it tells of its work again
KEEP_MS = 700                           # after the last change the lines are written down, for the case of a crash
ENDLESS = 360_000.0                     # s; for a video that does not say how long it is


class _Told(QObject):
    """Brings news from the working thread to the window's thread."""
    moved = Signal(float, object)
    doing = Signal(str)


def _added(words_, cue):
    new, at = edit.add(words_, replace(cue, text=edit.tidy(cue.text)))
    return new, [at]


class SubtitlesPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        page(self)
        self.ctx = ctx
        saved = ctx.settings.section('subtitles', drawn.DEFAULTS)
        allowed = {'how': texts.HOWS, 'look': texts.LOOKS, 'size': texts.SIZES, 'place': texts.PLACES}
        self.choice = {key: saved.get(key) if saved.get(key) in names else drawn.DEFAULTS[key] for key, names in allowed.items()}
        self.own_look = True                        # an ASS file is burned in as it says, until something else is chosen
        self.clip = self.entry = self.job = self.opening = None
        self.entries: list[entries.Entry] = []
        self.outcome = None                         # Path, or a MultitoolError
        self.notes: tuple[str, ...] = ()
        self._percent, self._stopped = 0.0, False
        self._doing = self._line = ''               # what the running job says of itself
        self._waits = ''                            # what is said while another video is being made
        self._refused = ''                          # what files were told that came while it works; shown while ``_calm`` runs
        self.stops = None                           # s; where half a download ends
        self._letters = None, ''                    # (Taken, its letters without a font), looked up once
        self._frame = None                          # (seconds, frames.Picture) without words
        self._temp: tempfile.TemporaryDirectory | None = None
        self.errands = Errands()
        self.kept = recovery.Kept()
        self._state: tuple = ()                     # what is written down, or about to be
        self._given_up = False                      # the person said that the lines may go
        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.setInterval(KEEP_MS)
        self._later.timeout.connect(self._write_down)
        self._calm = QTimer(self)
        self._calm.setSingleShot(True)
        self._calm.setInterval(REFUSED_MS)
        self._calm.timeout.connect(self._tell_status)
        self.told = _Told(self)
        self.told.moved.connect(self._moved)
        self.told.doing.connect(self._now_doing)
        self.stack = QStackedWidget()
        self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILE, self.choose_files)], texts.DROP_MORE,
                               under_keys=True)
        self.empty_words, self.empty_problem = self.empty.words, self.empty.trouble
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self._work())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command_line())
        self.offer = Offer(self)
        self.offer.wanted.connect(self._bring_back)
        layout.addWidget(self.offer)
        layout.addWidget(self.stack, 1)
        add_shortcut(self, 'Ctrl+O', self._open_key, shown_on=self.another)
        add_shortcut(self, 'Ctrl+S', self._save_key, what=texts.SAVE)
        self._refresh()

    # ----- the parts of the page -----
    def _command_line(self) -> QWidget:
        outer = QWidget()
        line = QHBoxLayout(outer)
        line.setContentsMargins(theme.SIDE, 16, theme.SIDE, 8)
        line.setSpacing(0)
        self.how = Segmented(list(texts.HOWS.items()), self.choice['how'], big=True)
        for key, item in self.how.buttons.items():
            item.setToolTip(texts.HOW_NOTES[key])
        self.how.on_change(lambda key: self._choose('how', key))
        self.language = Pick({'': texts.NOT_STATED, **texts.LANGUAGES}, texts.LANGUAGE, '')
        self.language.picked.connect(self._pick_language)
        self.look = Pick({drawn.OWN: texts.LOOK_OWN, **texts.LOOKS}, texts.LOOK, self.choice['look'])
        self.look.picked.connect(self._pick_look)
        self.size = Pick(texts.SIZES, texts.SIZE, self.choice['size'])
        self.size.picked.connect(lambda key: self._choose('size', key))
        self.place = Pick(texts.PLACES, texts.PLACE, self.choice['place'])
        self.place.picked.connect(lambda key: self._choose('place', key))
        self.kind = Pick(texts.KINDS, texts.KIND, 'srt')
        self.kind.picked.connect(lambda _key: self._changed())
        self.main = button('', self.press, 'main')
        line.addWidget(self.how)
        line.addSpacing(18)
        options = QHBoxLayout()             # (its spacing goes with the hidden ones)
        options.setSpacing(8)
        for item in (self.language, self.look, self.size, self.place, self.kind):
            options.addWidget(item)
        line.addLayout(options)
        line.addStretch(1)
        line.addWidget(self.main)
        return outer

    def _work(self) -> QWidget:
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(theme.SIDE, 8, theme.SIDE, 10)
        layout.setSpacing(12)
        middle = QHBoxLayout()
        middle.setSpacing(20)
        self.table = LineTable()
        self.lines = self.table.lines
        self.still = Stage()
        self.still.failed.connect(self.ctx.bus.message)
        middle.addWidget(self.still)
        middle.addWidget(self._side(), 1)
        layout.addLayout(middle, 5)
        self.transport = Transport(self.ctx, self.still, self.table)
        self.transport.still_wanted.connect(self._draw)
        self.transport.add_keys(self)
        layout.addWidget(self.transport)
        self.table.said.connect(self._say)
        self.table.timed.connect(self._time)
        self.table.wrote.connect(self._wrote)
        self.table.dropped.connect(lambda: self._put_lines(self.chosen()))
        self.table.picked.connect(self._show_correcting)
        layout.addWidget(self.table, 4)
        self.correcting = Correcting()
        self.correcting.moved.connect(self._shift)
        self.correcting.added.connect(self._add_line)
        self.correcting.split.connect(self._split)
        self.correcting.deleted.connect(self._delete)
        self.correcting.undone.connect(self._undo)
        add_shortcut(self, 'N', self._add_line, self.correcting.add)
        add_shortcut(self, 'Del', self._delete, self.correcting.delete)
        add_undo_keys(self, self._undo, self._redo, self.correcting.undo)
        layout.addWidget(self.correcting)
        self.body = outer
        return outer

    def _side(self) -> QWidget:
        side = QWidget()
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        top = QHBoxLayout()
        top.setSpacing(0)
        self.name = ShortLabel()
        self.name.setProperty('kind', 'strong')
        self.facts = label('', 'data')
        self.another = button(texts.OPEN_ANOTHER, self.choose_files)
        self.add = button(texts.ADD_FILE, self.choose_words, 'outlined')
        self.speech = button(texts.SPEECH, self.ask_speech, 'outlined')
        self.by_hand = button(texts.BY_HAND_KEY, self._write_by_hand, 'outlined', texts.BY_HAND_TIP)
        top.addWidget(self.name, 1)
        top.addSpacing(10)
        top.addWidget(self.facts)
        top.addSpacing(6)
        top.addWidget(self.another)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(entries.HEIGHT)            # in a low window one file is seen, and what was saved is whole
        inside = QWidget()
        self.column = QVBoxLayout(inside)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.none = label(texts.NO_TRACKS, 'dim', wrap=True)
        self.none.setContentsMargins(8, 8, 8, 8)
        self.column.addWidget(self.none)
        self.column.addStretch(1)
        self.scroll.setWidget(inside)
        self.read_as = label(texts.READ_AS, 'dim')
        self.encoding = Pick({**texts.ENCODINGS, 'utf-16': texts.OTHER_ENCODING}, texts.READ_AS, 'utf-8')
        self.encoding.picked.connect(self._pick_encoding)
        self.encoding.setProperty('low', True)
        below = FlowRow(spacing=8)
        for item in (self.add, self.speech, self.by_hand):
            below.addWidget(item)
        self.stored = QWidget()
        stored = QHBoxLayout(self.stored)
        stored.setContentsMargins(0, 6, 0, 0)
        stored.setSpacing(8)
        stored.addWidget(self.read_as)
        stored.addWidget(self.encoding)
        stored.addStretch(1)
        self.note = ResultRow(self.ctx.bus, 'subtitles')
        column.addLayout(top)
        column.addSpacing(4)
        column.addWidget(self.scroll, 1)
        column.addSpacing(4)
        column.addLayout(below)
        column.addWidget(self.stored)
        column.addSpacing(6)
        column.addWidget(self.note)
        return side

    # ----- opening -----
    def choose_files(self):
        self._ask(texts.CHOOSE_TITLE, texts.ALL_KINDS, media.suffixes_of(('video',)) | set(cues.KINDS))

    def _open_key(self):
        if not self.working():
            self.choose_files()

    def choose_words(self):
        self._ask(texts.CHOOSE_WORDS_TITLE, texts.SUBTITLE_FILES, set(cues.KINDS))

    def _ask(self, title: str, name: str, suffixes):
        where = str(self.clip.path.parent) if self.clip else ''
        kinds = ' '.join(f'*{suffix}' for suffix in sorted(suffixes))
        chosen, _ = QFileDialog.getOpenFileNames(self, title, where, f'{name} ({kinds});;{texts.ALL_FILES} (*)')
        if chosen:
            self.accept_files(chosen)

    def working(self) -> bool:
        return self.job is not None and self.job.active

    def accept_files(self, paths) -> str | None:
        """The first video of these files and folders, and all subtitle files for it."""
        if self.working():
            return self._refuse()
        own = [Path(path) for path in paths if Path(path).suffix.lower() in cues.KINDS]
        others = [path for path in paths if Path(path).suffix.lower() not in cues.KINDS]
        if not others:
            if self.clip is None and not (self.opening and self.opening.active):
                return texts.VIDEO_FIRST
            if self.clip is not None:
                self._add_files(own)
                return None
        if not self._may_lose(self.entries):
            return None
        self._open(others, own)
        return None

    def _refuse(self) -> str:
        """Said at once, here and in the bottom bar: there the words about the work stand before every message."""
        self._refused = busy_note(texts.TITLE)
        self._calm.start()
        self._tell_status()
        return self._refused

    def _tell_status(self):
        if self.working():
            self.ctx.bus.status.emit('subtitles', self._refusal() or self._waits or self._line)
            self._show_note()

    def _refusal(self) -> str:
        return self._refused if self._calm.isActive() else ''

    def _open(self, paths, own=(), before=None):
        """``before``: lines that come back with the video (``recovery.Before``)."""
        if self.opening is not None and self.opening.active:
            self.opening.cancel()

        def read(job):
            taken = intake.take(paths, ('video', 'subtitles'))
            films = [path for path in taken.files if intake.kind_of(path) != 'subtitles']
            if not films:
                strange = [path for path in taken.files if path.suffix.lower() not in cues.KINDS]
                raise MediaError(file_texts.NOT_SUBTITLES.format(name=strange[0].name) if strange else
                                 texts.NOTHING_FOUND if taken.files else taken.nothing())
            clip = media.read(films[0], cancel=job.token)
            if clip.video is None:
                raise MediaError(texts.SOUND_ONLY.format(name=clip.path.name))
            return clip, texts.ONE_AT_A_TIME if len(films) > 1 else taken.note(), files.beside(clip.path)
        with moves.change(self.stack):
            self.empty.say(texts.OPENING if self.clip is None else '')
            self.empty.problem()                            # about the file tried before
        self.opening = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False, start=False)
        job.finished.connect(lambda result: self._opened(job, result, own, before))
        job.start()                                 # only now: one that ends at once would end unheard

    @moves.gliding(lambda self: [(self, ())], duration=motion.NORMAL)
    def _opened(self, job, result, own, before):
        if job is not self.opening:
            return
        self.empty.say()
        if result is None:
            self.empty.problem(job.error)
            if job.error and self.clip is not None:
                self.ctx.bus.message.emit(job.error)
            return
        clip, note, beside = result
        beside = [path for path in beside if path not in own]
        self._show_clip(clip, beside)
        self._add_files(own)
        if before is not None:
            self._restore(before)
        elif note or beside:
            self.ctx.bus.message.emit(note or texts.FOUND_BESIDE.format(count=len(beside), name=beside[0].name))

    def _show_clip(self, clip, beside=()):
        self._forget()
        self.clip, self.outcome, self.notes = clip, None, ()
        self._temp = tempfile.TemporaryDirectory(prefix=safety.LOCAL_PREFIX, ignore_cleanup_errors=True)
        running.uses(self._temp.name)
        self.name.set_words(clip.path.name)
        self._show_facts()
        self.errands.send('end', lambda cancel: (clip, maker.ends(clip, cancel)), self._found_end)
        for number, track in enumerate(clip.subtitles, 1):
            self._append(entries.Entry(number, track=track))
        for path in beside:                         # read when they are chosen
            self._append(entries.Entry(0, path=path))
        self.still.set_clip(clip)
        self.transport.show_clip(clip)
        self.stack.setCurrentIndex(1)
        self.open_entry(next((entry for entry in self.entries if not entry.lasting), self.entries[0] if self.entries else None))

    def _show_facts(self):
        time = words.clock(self.length)
        self.facts.setText(f'{self.clip.video.width}×{self.clip.video.height}  {time if self.stops is None else texts.STOPS.format(time=time)}')
        self.facts.setToolTip('' if self.stops is None else texts.STOPS_TIP.format(time=time))
        set_role(self.facts, None if self.stops is None else 'warning')

    def _found_end(self, answer):
        """Half a download names its whole length."""
        if answer is not None and answer[0] is self.clip and answer[1] is not None:
            self.stops = answer[1]
            self._show_facts()

    @property
    def length(self) -> float:
        """s; 0 when the video does not say it."""
        return (self.stops if self.stops is not None else self.clip.seconds) or 0.0

    def _add_files(self, paths):
        there = {entry.path: entry for entry in self.entries if entry.path}
        new = [entries.Entry(0, path=path) for path in dict.fromkeys(paths) if path not in there]
        if paths and not new:                       # on the list already: that one, then
            self.open_entry(there[paths[0]])
        with self._list_moving():
            for entry in new:
                self._append(entry)
                self._read_file(entry)
            if new:
                self.open_entry(next((entry for entry in new if entry.usable), new[0]))

    def _may_lose(self, some) -> bool:
        """Corrections that are in no file yet are given up only with a yes."""
        self.table.finish()
        if not any(entry.unsaved for entry in some):
            return True
        self._given_up = confirm(self, texts.LOSE_TITLE, texts.LOSE_QUESTION, yes=texts.LOSE_YES, no=texts.LOSE_NO)
        return self._given_up

    # ----- for the case of a crash -----
    def _keep(self):
        """What is in no file yet is written down a moment after each change, and forgotten as soon as it is saved or given up."""
        state = tuple((id(entry), id(entry.taken), entry.language) for entry in self.entries if entry.unsaved)
        if state != self._state:
            self._state, self._given_up = state, False
            self._later.start()

    def _drafts(self) -> tuple:
        return tuple(recovery.Draft(entry.title, entry.language, entry.taken.words.cues) for entry in self.entries
                     if entry.unsaved and entry.usable and entry.taken.words.cues)

    def _write_down(self, before=None):
        """``before``: this takes the place of what an earlier start had left."""
        if self.clip is None:
            return
        self._later.stop()
        turn, video, drafts, kept = self.kept.turn(), self.clip.path, self._drafts(), self.kept

        def work(_cancel):
            kept.write(turn, video, drafts)
            if before is not None:
                before.forget()
        self.errands.send('keep', work, self._written_down)

    def _written_down(self, _answer):
        pass

    def _bring_back(self, before):
        if self.working():
            self._refuse()
        elif self.clip is not None and self.clip.path == before.video:
            self._restore(before)
        elif self._may_lose(self.entries):
            self._open([before.video], before=before)

    def _restore(self, before):
        with self._list_moving():
            new = [entries.Entry(0, back=draft) for draft in before.drafts]
            for entry in new:
                entry.unsaved = True
                entry.set_taken(maker.Taken(Words('srt', entry.back.cues)))
                self._append(entry)
            self.offer.answered(before)
            self.open_entry(new[0])
        self._keep()
        self._write_down(before)

    def _append(self, entry):
        entry.opened.connect(self.open_entry)
        entry.off.connect(self.take_off)
        self.entries.append(entry)
        self.column.insertWidget(self.column.count() - 1, entry)

    def _read_file(self, entry):
        try:
            entry.set_taken(maker.Taken(cues.read(entry.path, entry.encoding)))
        except OSError as error:
            entry.set_problem(str(any_file_problem(error)))
        except MultitoolError as error:
            entry.set_problem(str(error))

    def _read_track(self, entry):
        """In the background: the whole video is gone through."""
        clip, place, folder = self.clip, self._temp, Path(self._temp.name)

        def work(cancel):
            try:
                return entry, maker.take(clip, entry.track, folder, cancel=cancel)
            except Cancelled:
                raise
            except MultitoolError as error:
                return entry, error
            finally:
                if self._temp is not place:     # let go meanwhile: ``_forget`` could not delete it while ffmpeg wrote into it
                    shutil.rmtree(folder, ignore_errors=True)
        self.errands.send('track', work, self._track_read)

    def _track_read(self, answer):
        if answer is None or answer[0] not in self.entries:
            return
        entry, found = answer
        if isinstance(found, MultitoolError):
            entry.set_problem(str(found))
        else:
            entry.set_taken(found)
        if entry is self.entry:
            self._show_entry()

    def open_entry(self, entry):
        self.table.finish()
        if self.working():
            return
        for other in self.entries:
            other.set_open(other is entry)
        self.entry, self.own_look = entry, True
        if entry is not None and entry.state == entries.READING:
            self._read_track(entry) if entry.track else self._read_file(entry)
        self._show_entry()

    @moves.gliding(lambda self: [(self.table, ()), self.main.parentWidget(), self.name.parentWidget()])
    def _show_entry(self):
        """The lines of the open one, and what can be done with them."""
        entry = self.entry
        self.outcome, self.notes = None, ()
        taken = entry.taken if entry else None
        self.table.show_cues(taken.words.cues if taken else ())
        self.transport.show_cues()
        self.language.set_value(entry.language if entry and entry.language in texts.LANGUAGES else '')
        if entry is not None:
            own = entry.path is not None and taken is not None
            if own:
                self.encoding.set_value('utf-16' if taken.words.encoding.startswith('utf-16') else taken.words.encoding)
        if taken:
            if self.kind.value == 'ass' and taken.words.kind != 'ass':
                self.kind.set_value('srt')
            self.table.choose([0] if taken.words.cues else [])
        self._refresh()
        self._draw()

    def take_off(self, entry):
        if self.working() or entry not in self.entries or not self._may_lose([entry]):
            return
        with self._list_moving():
            at = self.entries.index(entry)
            self.entries.remove(entry)
            self._put_away(entry)
            if entry is self.entry:
                self.open_entry(self.entries[min(at, len(self.entries) - 1)] if self.entries else None)
            self._refresh()

    def _list_moving(self):
        side = self.name.parentWidget()
        return moves.change(side, lambda: moves.parts(side))

    def _put_away(self, entry):
        self.column.removeWidget(entry)
        entry.hide()                                # (Qt deletes it a little later)
        entry.deleteLater()

    def _forget(self, keep: bool = False):
        """``keep``: what is in no file yet is offered at the next start."""
        self._later.stop()
        if not keep:
            self.kept.end()
        self._state = ()
        place, self._temp = self._temp, None
        self.errands.forget_all()
        self.still.set_clip(None)
        self.table.show_cues(())
        self.transport.show_cues()
        for entry in self.entries:
            self._put_away(entry)
        self.entries, self.entry, self.clip, self._frame, self.stops = [], None, None, None, None
        if place is not None:
            place.cleanup()

    # ----- choosing -----
    @property
    def is_ass(self) -> bool:
        return bool(self.entry and self.entry.taken and self.entry.taken.words.kind == 'ass')

    @property
    def style(self) -> drawn.Style:
        look = drawn.OWN if self.is_ass and self.own_look else self.choice['look']
        return drawn.Style(look, self.choice['size'], self.choice['place'])

    def _choose(self, key: str, value: str):
        self.choice[key] = value
        self.ctx.settings.update_section('subtitles', **{key: value})
        self._changed()

    def _pick_look(self, look: str):
        self.own_look = look == drawn.OWN
        if self.own_look:
            self._changed()
        else:
            self._choose('look', look)

    def _pick_language(self, code: str):
        if self.entry is not None:
            self.entry.language = code
        self._changed()

    def _pick_encoding(self, name: str):
        entry = self.entry
        if entry is None or entry.path is None or entry.before:
            return
        entry.encoding = name
        row = self.table.currentIndex().row()
        self._read_file(entry)
        self._show_entry()
        self.encoding.set_value(name)
        self.table.choose([max(0, min(row, self.lines.rowCount() - 1))] if self.lines.cues else [])

    def _changed(self):
        self.outcome, self.notes = None, ()
        self._refresh()
        self._draw()

    # ----- correcting the lines -----
    def chosen(self) -> list[int]:
        return self.table.chosen()

    def _correct(self, change):
        """``change(words, chosen rows)`` gives the new words, and which lines are chosen then."""
        self.table.finish()
        entry = self.entry
        if self.working() or entry is None or not entry.usable:
            return
        new, rows = change(entry.taken.words, self.chosen())
        if new is not entry.taken.words:
            entry.correct(new)
            self._show_lines(rows)

    def _show_lines(self, rows):
        """After a change: the new lines, at the same place of the list. Those that stay glide to their new places."""
        with moves.change(self.table, lambda: moves.rows_in_sight(self.table, lambda row: id(self.lines.cues[row])), duration=motion.QUICK):
            self._put_lines(rows)

    def _put_lines(self, rows):
        bar, cues_ = self.table.verticalScrollBar(), self.entry.taken.words.cues
        at = bar.value()
        self.outcome, self.notes = None, ()
        self.table.show_cues(cues_)
        self.transport.show_cues()
        self.table.choose({min(row, len(cues_) - 1) for row in rows} if cues_ else ())
        bar.setValue(at)
        if self.kind.value == 'ass' and not self.is_ass:
            self.kind.set_value('srt')
        self._refresh()
        self._draw()

    def _say(self, row: int, text: str):
        if self.entry is not None and self.entry.usable and row < len(self.entry.taken.words.cues):
            self._correct(lambda words_, _rows: (edit.say(words_, row, text), [row]))

    def _time(self, row: int, column: int, text: str):
        """A time that was typed into the list."""
        entry, seconds = self.entry, edit.seconds_of(text)
        if entry is None or not entry.usable or row >= len(entry.taken.words.cues):
            return
        wrong = texts.NO_TIME.format(text=text.strip()[:20]) if seconds is None else ''
        if not wrong and column == lines.START and seconds >= (self.length or ENDLESS):
            wrong = texts.TOO_LATE.format(length=lines.clock(self.length))
        elif not wrong and column == lines.END and edit.end(entry.taken.words, row, seconds) is None:
            wrong = texts.ENDS_TOO_EARLY
        if wrong:
            self.outcome, self._stopped = MediaError(wrong), False
            self._show_note()
        elif column == lines.END:
            self._correct(lambda words_, _rows: (edit.end(words_, row, seconds), [row]))
        else:
            def change(words_, _rows):
                new, at = edit.begin(words_, row, seconds)
                return new, [at]
            self._correct(change)

    def _write_by_hand(self):
        """Subtitles from nothing, or a title: they begin at the start, unless somebody went to another moment."""
        if self.clip is None or self.working():
            return
        entry = next((one for one in self.entries if one.by_hand and one.usable and not one.taken.words.cues), None)
        if entry is None:
            entry = entries.Entry(0)
            entry.set_taken(maker.Taken(Words('srt', ())))
            with self._list_moving():
                self._append(entry)
        at = self.transport.at if self.transport.touched else 0.0
        self.open_entry(entry)
        self._add_line(at)

    def _add_line(self, at: float | None = None):
        self.table.finish()
        entry = self.entry
        if self.working() or entry is None or not entry.usable or self.table.fresh is not None:
            return
        self.outcome = None
        self.still.pause()
        cue = edit.room(entry.taken.words, self.transport.at if at is None else at, self.length or ENDLESS)
        self._show_places(True)
        self.table.write(cue)
        self.transport.show_cues()
        self._show_note()

    def _wrote(self, cue):
        others = self.entry.taken.words.cues if self.entry and self.entry.usable else ()
        self._correct(lambda words_, _rows: _added(words_, cue))
        if any(other.start < cue.end and cue.start < other.end for other in others):
            self.ctx.bus.message.emit(texts.OVERLAPS)

    def _shift(self, seconds: float, whose: str):
        def change(words_, rows):
            if whose == 'chosen' or not rows:
                return edit.shift(words_, seconds, None if whose == 'all' else rows)
            moved = edit.shift(words_, seconds, None if whose == 'all' else range(rows[0], len(words_.cues)))
            return moved[0], rows if whose == 'all' else moved[1][:1]
        self._correct(change)

    def _split(self):
        self._correct(lambda words_, rows: (edit.split(words_, rows[0]) if len(rows) == 1 else words_, rows))

    def _delete(self):
        self._correct(lambda words_, rows: (edit.drop(words_, rows), rows[:1]))

    def _undo(self):
        self.table.finish()
        if self.entry is not None and self.entry.before and not self.working():
            rows = self.chosen()
            self.entry.undo()
            self._show_lines(rows)

    def _redo(self):
        self.table.finish()
        if self.entry is not None and self.entry.after and not self.working():
            rows = self.chosen()
            self.entry.redo()
            self._show_lines(rows)

    def _show_correcting(self):
        entry, rows = self.entry, self.chosen()
        taken = entry.taken if entry else None
        lines_ = taken.words.cues if taken else ()
        one = len(rows) == 1 and rows[0] < len(lines_)
        self.correcting.show_state(len(lines_), len(rows), one and edit.can_split(taken.words, rows[0]), bool(entry and entry.before), self.working())
        self.transport.show_state(self.clip is not None, bool(rows))

    # ----- from speech -----
    def ask_speech(self):
        self.table.finish()
        if self.clip is None or self.working():
            return
        if not self.clip.audio:
            self.outcome, self._stopped = MediaError(texts.NO_SOUND), False
            self._show_note()
            return
        window = SpeechWindow(self.ctx, self, tracks=track_names(self.clip), track=self.still.sound)
        window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        window.go.connect(self._write_speech)
        keep_until_closed(window).open()

    def _write_speech(self, model: str, language: str, only: bool, track: int = 0):
        """Fetches what is missing (the person has just agreed to it), then listens."""
        clip, needs = self.clip, bool(engine.missing(model))
        if clip is None or self.working():
            return
        self.still.pause()
        self.still.sound = track                    # what was written down is what one wants to hear

        def work(job):
            def tell(doing):
                def report(percent, left=None):
                    job.report(percent)
                    self.told.doing.emit(doing)
                    self.told.moved.emit(percent, left)
                return report
            if needs:
                engine.fetch(model, progress=Meter(tell(texts.FETCHING)).step(0), cancel=job.token, log=job.log)
            with safety.local_workspace() as folder:                # the sound never leaves this computer
                return speech.write(clip, model, folder, language=language, detector=only, track=track,
                                    progress=tell(texts.LISTENING), cancel=job.token, log=job.log)
        self._run(texts.SPEECH_JOB, texts.FETCHING if needs else texts.LISTENING, work, self._heard, heavy=True)

    def _heard(self, result):
        words_, language = result
        entry = entries.Entry(0, heard=language)
        entry.unsaved = True
        entry.set_taken(maker.Taken(words_))
        self._append(entry)
        self.open_entry(entry)

    # ----- the picture -----
    def moment(self) -> float:
        return self.transport.at

    def _draw(self):
        clip, taken, style, moment, frame = self.clip, self.entry and self.entry.taken, self.style, self.moment(), self._frame
        if clip is None or self.still.playing:
            return
        if taken is not None and self.choice['how'] == 'burn' and self._lacking():
            taken = None                            # they cannot be burned in, so they are not shown burned in

        def work(cancel):
            plain = frame[1] if frame and frame[0] == moment else frames.still(clip, moment, max_width=STILL[0], max_height=STILL[1], cancel=cancel)
            shown = plain
            if taken is not None:
                shown = maker.still(plain, (clip.video.width, clip.video.height), taken, style, moment, cancel=cancel)
            return clip, moment, plain, shown
        self.errands.send('still', work, self._drawn)

    def _drawn(self, answer):
        if answer is None or answer[0] is not self.clip:
            if answer is None:
                self.still.show_picture(None)
            return
        _, moment, plain, shown = answer
        self._frame = moment, plain
        with moves.change(self.still, duration=motion.QUICK):
            self.still.show_picture(shown)

    def _fit_still(self):
        if self.clip is not None:
            self.still.fit((self.clip.video.width, self.clip.video.height), self.width() * (SHARE if self.entries else ALONE))

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.layout().activate()
        self._fit_still()

    # ----- working -----
    def press(self):
        self.table.finish()
        if self.working():
            self.job.cancel()
            self.main.setText(texts.STOPPING)
            self.main.setEnabled(False)
        elif self._ready():
            self._start()

    def _save_key(self):
        """Ctrl+S starts; it never stops what is at work."""
        if not self.working():
            self.press()

    def _ready(self) -> bool:
        return (self.clip is not None and self.entry is not None and self.entry.usable and bool(self.entry.taken.words.cues)
                and not (self.choice['how'] == 'burn' and self._lacking()))

    def _lacking(self) -> str:
        """The letters no font of the app has. Looked up once for the same lines: a film has thousands."""
        taken = self.entry.taken
        if self._letters[0] is not taken:
            self._letters = taken, fonts.lacking(drawn.spoken(taken.words), taken.carried)
        return self._letters[1]

    def _start(self):
        clip, taken, how, style = self.clip, self.entry.taken, self.choice['how'], self.style
        language, kind, guard = self.entry.language, self.kind.value, self.ctx.guard()
        folder, entry = 'Subtitles', self.entry

        def work(job):
            def progress(percent, left=None):
                job.report(percent)
                self.told.moved.emit(percent, left)
            how_ = {'progress': progress, 'cancel': job.token, 'log': job.log}
            if how == 'take':
                path, notes = maker.save(clip, taken.words, kind, language, guard, folder), ()
            else:
                made = (maker.put(clip, taken.words, language, guard, folder, **how_) if how == 'put' else
                        maker.burn(clip, taken, style, guard, folder, **how_))
                path, notes = made.path, made.notes
            job.report(100, texts.DONE.format(name=path.name))
            return path, notes

        def saved(result):
            self.outcome, self.notes = result
            entry.unsaved = False
        self.still.pause()
        self._run(texts.JOB[how], texts.STATUS[how], work, saved, heavy=how == 'burn')

    def _run(self, name: str, doing: str, work, done, *, heavy: bool = False):
        """A job of this page. ``done(result)`` when it went well. ``heavy``: it waits while another video is being made."""
        self.outcome, self.notes, self._percent, self._doing, self._waits = None, (), 0.0, doing, ''
        self._line, self._refused = doing, ''
        self.job = job = self.ctx.jobs.submit(name, texts.TITLE, work, start=False, heavy=heavy)
        job.changed.connect(self._show_turn)
        job.finished.connect(lambda result: self._finished(job, result, done))
        self.ctx.bus.status.emit('subtitles', doing)
        job.start()                                 # only now: one that ends at once would end unheard
        self._refresh()

    def _show_turn(self):
        """What it waits for, as long as it does."""
        waits = self.job.message if self.job is not None and self.job.waiting else ''
        if waits != self._waits and self.working():
            self._waits = waits
            self.ctx.bus.status.emit('subtitles', waits or self._doing)
            with moves.change(self.note, duration=motion.QUICK):
                self._show_note()

    def _now_doing(self, doing: str):
        self._doing = doing

    def _moved(self, percent: float, left):
        if self.working():
            self._percent = percent
            self._line = f'{self._doing} {words.about_left(left)}'.strip()
            self._tell_status()

    def _finished(self, job, result, done):
        if job is not self.job:
            return
        self.ctx.bus.status.emit('subtitles', '')
        self.job = None
        self._stopped = result is None and not job.error
        self._calm.stop()
        if self._stopped and self._refused:         # else the bottom bar would say now that the page is busy
            self.ctx.bus.message.emit(texts.STOPPED)
        if result is not None:
            done(result)
        else:
            self.outcome = MultitoolError(job.error or texts.STOPPED)
        self._refresh()

    # ----- showing where things stand -----
    @moves.gliding(lambda self: [self.main.parentWidget(), self.name.parentWidget(), (self.correcting, ())])
    def _refresh(self):
        busy, how, entry = self.working(), self.choice['how'], self.entry
        for item in (self.how, self.language, self.look, self.size, self.place, self.kind, self.add, self.another, self.speech, self.by_hand):
            item.setEnabled(not busy)
        self.encoding.setEnabled(not busy and not (entry and entry.before))      # (reading the file again would undo the corrections)
        self.lines.locked = busy
        for other in self.entries:
            other.cross.setEnabled(not busy)
        self.language.setVisible(how != 'burn')
        for item in (self.look, self.size, self.place):
            item.setVisible(how == 'burn')
        self.kind.setVisible(how == 'take')
        self.look.actions_[drawn.OWN].setVisible(self.is_ass)
        self.look.set_value(self.style.look)
        for item in (self.size, self.place):
            item.setEnabled(not busy and self.style.look != drawn.OWN)
        self.kind.actions_['ass'].setVisible(self.is_ass)
        own = entry is not None and entry.path is not None
        self.stored.setVisible(own)
        self.none.setVisible(not self.entries)
        self.main.setText(texts.STOP if busy else texts.DO[how])
        set_action(self.main, busy)
        self.main.setEnabled(busy or self._ready())
        self.main.setToolTip('' if busy or self._ready() else texts.OPEN_FIRST if self.clip is None else
                             '' if self.entry and self.entry.usable else texts.PICK_FIRST)
        self.offer.lock(busy)
        self._show_places()
        self._show_correcting()
        self._show_note()
        self._fit_still()
        self._keep()

    def _show_places(self, writing: bool = False):
        """The list and what corrects it are there once there is something to list: before that the picture has their place."""
        entry = self.entry
        listed = entry is not None and (entry.state == entries.READING or entry.usable and (writing or bool(self.lines.cues)))
        kept = entry is not None and entry.state != entries.FAILED
        if (self.table.isHidden(), self.correcting.isHidden()) == (not listed, not kept):
            return
        with moves.change(self.body, lambda: moves.parts(self.body)):
            self.table.setVisible(listed)
            self.correcting.setVisible(kept)
            self.body.layout().activate()
            self._fit_still()

    def _show_note(self):
        """One line of words under the list: what goes wrong, what was made, or what the choice means."""
        entry, warn = self.entry, False
        if self.working():
            said, warn = self._refusal() or self._waits or f'{self._doing} {int(self._percent)} %', bool(self._refusal())
        elif isinstance(self.outcome, Path):
            said = ' '.join([texts.DONE.format(name=self.outcome.name), *self.notes])
        elif self.outcome is not None:
            said, warn = str(self.outcome), not self._stopped
        elif entry is not None and entry.state == entries.FAILED:
            said, warn = entry.problem, True
        elif entry is not None and entry.state == entries.READING:
            said = texts.READING_TRACK
        else:
            said, warn = self._about(entry)
        if isinstance(self.outcome, Path) and not self.working():
            self.note.say(said, [self.outcome])
        else:
            self.note.say(said, sign='warning' if warn else '', role=None if warn else 'dim')

    def _about(self, entry) -> tuple[str, bool]:
        how = self.choice['how']
        if entry is None:
            return texts.HOW_NOTES[how], False
        taken = entry.taken
        if self.table.fresh is not None:
            return texts.TYPE_IT, False
        if not taken.words.cues:
            return texts.ALL_DELETED if entry.before else texts.WRITE_FIRST, False
        if how == 'burn':
            if missing := self._lacking():
                return texts.NO_LETTERS.format(letters=' '.join(missing[:12])), True
        said = []
        if entry.heard and not entry.before:
            return texts.CHECK_IT, True
        if entry.before:
            was_ass = entry.before[0][0].words.kind == 'ass'
            return texts.ASS_CHANGED if was_ass else texts.CHANGED if entry.unsaved else texts.HOW_NOTES[how], False
        if entry.back and entry.unsaved:
            return texts.CHANGED, False
        if taken.words.guessed and entry.encoding is None:
            return texts.GUESSED, True
        if taken.words.left_out:
            said.append(texts.LEFT_OUT.format(count=taken.words.left_out))
        said.append(texts.HOW_NOTES[how])
        if how == 'burn' and self.clip.video.hdr:
            said.append(texts.HDR_NOTE)
        return ' '.join(said), False

    # ----- what the window calls -----
    def has_unsaved(self) -> bool:
        return any(entry.unsaved for entry in self.entries)

    def can_close(self) -> bool:
        """Also asked while the page works: the window's own question is about the job and says nothing of lines that are in no file yet."""
        return self._may_lose(self.entries)

    def hidden(self):
        self.still.pause()
        self.errands.forget('still')

    def shutdown(self):
        if self.opening is not None:
            self.opening.cancel()
            self.opening = None                 # its answer may be on its way already
        keep = bool(self._drafts()) and not self._given_up          # the app ends without having asked
        if keep:
            self.kept.write(self.kept.turn(), self.clip.path, self._drafts())
        self._forget(keep)

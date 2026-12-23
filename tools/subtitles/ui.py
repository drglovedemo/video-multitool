"""The Subtitles page: the picture at the chosen line beside the list of subtitles, and all their lines under them."""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QScrollArea, QStackedWidget,
                               QTableView, QVBoxLayout, QWidget)

from core import frames, media, theme, words
from core.bus import busy_note
from core.errors import Cancelled, MediaError, MultitoolError, any_file_problem
from core.identity import PREFIX
from core.playback.errands import Errands
from core.shortlabel import ShortLabel
from core.widgets import Segmented, button, label, page, set_role, show_file, style_table

from . import cues, drawn, entries, fonts, maker, texts
from .controls import Pick
from .lines import Lines, Still

STILL = 1280, 1280                      # the largest picture that is drawn for the page
SHARE = 0.46                            # of the page's width, at most


class _Told(QObject):
    """Brings news from the working thread to the window's thread."""
    moved = Signal(float, object)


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
        self._frame = None                          # (seconds, frames.Picture) without words
        self._temp: tempfile.TemporaryDirectory | None = None
        self.errands = Errands()
        self.told = _Told(self)
        self.told.moved.connect(self._moved)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._empty())
        self.stack.addWidget(self._work())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._command_line())
        layout.addWidget(self.stack, 1)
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
        self.empty_words = label(texts.DROP_HERE, 'big_title')
        line.addWidget(self.empty_words)
        line.addWidget(button(texts.CHOOSE_FILE, self.choose_files, 'line'))
        line.addStretch(1)
        self.empty_problem = label('', 'warning', wrap=True)
        self.empty_problem.setVisible(False)
        inside.addLayout(line)
        inside.addSpacing(12)
        inside.addWidget(label(texts.DROP_MORE, 'dim', wrap=True))
        inside.addSpacing(8)
        inside.addWidget(self.empty_problem)
        inside.addStretch(1)
        around.addWidget(area)
        return outer

    def _work(self) -> QWidget:
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(theme.SIDE, 8, theme.SIDE, 10)
        layout.setSpacing(12)
        middle = QHBoxLayout()
        middle.setSpacing(20)
        self.still = Still()
        middle.addWidget(self.still)
        middle.addWidget(self._side(), 1)
        layout.addLayout(middle, 5)
        self.lines = Lines(self)
        self.table = QTableView()
        self.table.setModel(self.lines)
        style_table(self.table, 28)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAccessibleName(texts.SAID)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.resizeSection(0, 104)
        self.table.selectionModel().currentRowChanged.connect(lambda *_: self._draw())
        layout.addWidget(self.table, 4)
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
        top.addWidget(self.name, 1)
        top.addSpacing(10)
        top.addWidget(self.facts)
        top.addSpacing(6)
        top.addWidget(self.another)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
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
        below = QHBoxLayout()
        below.setSpacing(8)
        below.addWidget(self.add)
        below.addStretch(1)
        below.addWidget(self.read_as)
        below.addWidget(self.encoding)
        self.note = label('', 'dim', wrap=True)
        self.show_files = button(texts.SHOW_FILE, self._show_saved)
        said = QHBoxLayout()
        said.setSpacing(8)
        said.addWidget(self.note, 1)
        said.addWidget(self.show_files, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(top)
        column.addSpacing(4)
        column.addWidget(self.scroll, 1)
        column.addSpacing(4)
        column.addLayout(below)
        column.addSpacing(6)
        column.addLayout(said)
        return side

    # ----- opening -----
    def choose_files(self):
        self._ask(texts.CHOOSE_TITLE, texts.ALL_KINDS, media.suffixes_of(('video',)) | set(cues.KINDS))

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
            return busy_note(texts.TITLE)
        own = [Path(path) for path in paths if Path(path).suffix.lower() in cues.KINDS]
        others = [path for path in paths if Path(path).suffix.lower() not in cues.KINDS]
        if not others:
            if self.clip is None and not (self.opening and self.opening.active):
                return texts.VIDEO_FIRST
            if self.clip is not None:
                self._add_files(own)
                return None
        if self.opening is not None and self.opening.active:
            self.opening.cancel()

        def read(job):
            found, _skipped = media.collect(others)
            if not found:
                raise MediaError(texts.NOTHING_FOUND)
            clip = media.read(found[0], cancel=job.token)
            if clip.video is None:
                raise MediaError(texts.SOUND_ONLY.format(name=clip.path.name))
            return clip, len(found)
        self.empty_words.setText(texts.OPENING if self.clip is None else texts.DROP_HERE)
        self.opening = job = self.ctx.jobs.submit(texts.OPENING.rstrip('…'), texts.TITLE, read, ask_before_close=False, start=False)
        job.finished.connect(lambda result: self._opened(job, result, own))
        job.start()                                 # only now: one that ends at once would end unheard
        return None

    def _opened(self, job, result, own):
        if job is not self.opening:
            return
        self.empty_words.setText(texts.DROP_HERE)
        self.empty_problem.setVisible(bool(result is None and job.error))
        if result is None:
            if job.error:
                self.empty_problem.setText(job.error)
                if self.clip is not None:
                    self.ctx.bus.message.emit(job.error)
            return
        clip, count = result
        self._show_clip(clip)
        self._add_files(own)
        if count > 1:
            self.ctx.bus.message.emit(texts.ONE_AT_A_TIME)

    def _show_clip(self, clip):
        self._forget()
        self.clip, self.outcome, self.notes = clip, None, ()
        self._temp = tempfile.TemporaryDirectory(prefix=PREFIX, ignore_cleanup_errors=True)
        self.name.set_words(clip.path.name)
        self.facts.setText(f'{clip.video.width}×{clip.video.height}  {words.clock(clip.seconds or 0)}')
        for number, track in enumerate(clip.subtitles, 1):
            self._append(entries.Entry(number, track=track))
        self.stack.setCurrentIndex(1)
        self.open_entry(next((entry for entry in self.entries if not entry.lasting), self.entries[0] if self.entries else None))

    def _add_files(self, paths):
        there = {entry.path for entry in self.entries}
        new = [entries.Entry(0, path=path) for path in dict.fromkeys(paths) if path not in there]
        for entry in new:
            self._append(entry)
            self._read_file(entry)
        if new:
            self.open_entry(next((entry for entry in new if entry.usable), new[0]))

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
        clip, folder = self.clip, Path(self._temp.name)

        def work(cancel):
            try:
                return entry, maker.take(clip, entry.track, folder, cancel=cancel)
            except Cancelled:
                raise
            except MultitoolError as error:
                return entry, error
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
        if self.working():
            return
        for other in self.entries:
            other.set_open(other is entry)
        self.entry, self.own_look = entry, True
        if entry is not None and entry.state == entries.READING:
            self._read_track(entry)
        self._show_entry()

    def _show_entry(self):
        """The lines of the open one, and what can be done with them."""
        entry = self.entry
        self.outcome, self.notes = None, ()
        taken = entry.taken if entry else None
        self.lines.show_cues(taken.words.cues if taken else ())
        self.language.set_value(entry.language if entry and entry.language in texts.LANGUAGES else '')
        if entry is not None:
            own = entry.track is None and taken is not None
            if own:
                self.encoding.set_value('utf-16' if taken.words.encoding.startswith('utf-16') else taken.words.encoding)
        if taken:
            if self.kind.value == 'ass' and taken.words.kind != 'ass':
                self.kind.set_value('srt')
            self.table.selectRow(0)
        self._refresh()
        self._draw()

    def take_off(self, entry):
        if self.working() or entry not in self.entries:
            return
        at = self.entries.index(entry)
        self.entries.remove(entry)
        self.column.removeWidget(entry)
        entry.deleteLater()
        if entry is self.entry:
            self.open_entry(self.entries[min(at, len(self.entries) - 1)] if self.entries else None)
        self._refresh()

    def _forget(self):
        self.errands.forget_all()
        for entry in self.entries:
            self.column.removeWidget(entry)
            entry.deleteLater()
        self.entries, self.entry, self.clip, self._frame = [], None, None, None
        if self._temp is not None:
            self._temp.cleanup()
            self._temp = None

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
        if entry is None or entry.track is not None:
            return
        entry.encoding = name
        row = self.table.currentIndex().row()
        self._read_file(entry)
        self._show_entry()
        self.encoding.set_value(name)
        self.table.selectRow(max(0, min(row, self.lines.rowCount() - 1)))

    def _changed(self):
        self.outcome, self.notes = None, ()
        self._refresh()
        self._draw()

    # ----- the picture -----
    def moment(self) -> float:
        """A little after the chosen line begins, so that it is up."""
        row = self.table.currentIndex().row()
        if not 0 <= row < len(self.lines.cues):         # the first picture is often black
            return (self.clip.seconds or 0.0) / 3 if self.clip else 0.0
        cue = self.lines.cues[row]
        return cue.start + min(0.2, (cue.end - cue.start) / 2)

    def _draw(self):
        clip, taken, style, moment, frame = self.clip, self.entry and self.entry.taken, self.style, self.moment(), self._frame
        if clip is None:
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
        self.still.show_picture(shown)

    def _fit_still(self):
        if self.clip is not None:
            self.still.fit((self.clip.video.width, self.clip.video.height), self.width() * SHARE)

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.layout().activate()
        self._fit_still()

    # ----- working -----
    def press(self):
        if self.working():
            self.job.cancel()
            self.main.setText(texts.STOPPING)
            self.main.setEnabled(False)
        elif self._ready():
            self._start()

    def _ready(self) -> bool:
        return (self.clip is not None and self.entry is not None and self.entry.usable
                and not (self.choice['how'] == 'burn' and self._lacking()))

    def _lacking(self) -> str:
        taken = self.entry.taken
        return fonts.lacking(drawn.spoken(taken.words), taken.carried)

    def _start(self):
        clip, taken, how, style = self.clip, self.entry.taken, self.choice['how'], self.style
        language, kind, guard = self.entry.language, self.kind.value, self.ctx.guard()
        folder = 'Subtitles'
        self.outcome, self.notes, self._percent = None, (), 0.0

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
        self.job = job = self.ctx.jobs.submit(texts.JOB[how].format(name=clip.path.name), texts.TITLE, work, start=False)
        job.finished.connect(lambda result: self._finished(job, result))
        self.ctx.bus.status.emit('subtitles', texts.STATUS[how])
        job.start()                                 # only now: one that ends at once would end unheard
        self._refresh()

    def _moved(self, percent: float, left):
        if self.working():
            self._percent = percent
            self.ctx.bus.status.emit('subtitles', f"{texts.STATUS[self.choice['how']]} {words.about_left(left)}".strip())
            self._show_note()

    def _finished(self, job, result):
        if job is not self.job:
            return
        self.ctx.bus.status.emit('subtitles', '')
        if result is not None:
            self.outcome, self.notes = result
        else:
            self.outcome = MultitoolError(job.error or texts.STOPPED)
        self.job = None
        self._stopped = result is None and not job.error
        self._refresh()

    def _show_saved(self):
        if isinstance(self.outcome, Path):
            show_file(self.outcome, self)

    # ----- showing where things stand -----
    def _refresh(self):
        busy, how, entry = self.working(), self.choice['how'], self.entry
        for item in (self.how, self.language, self.look, self.size, self.place, self.kind, self.add, self.another, self.encoding):
            item.setEnabled(not busy)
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
        own = entry is not None and entry.track is None
        self.read_as.setVisible(own)
        self.encoding.setVisible(own)
        self.none.setVisible(not self.entries)
        self.main.setText(texts.STOP if busy else texts.DO[how])
        set_role(self.main, 'line' if busy else 'main')
        self.main.setFont(theme.font(theme.STRONG, 600))
        self.main.setEnabled(busy or self._ready())
        self.main.setToolTip('' if busy or self._ready() else texts.OPEN_FIRST if self.clip is None else
                             '' if self.entry and self.entry.usable else texts.PICK_FIRST)
        self._show_note()
        self._fit_still()

    def _show_note(self):
        """One line of words under the list: what goes wrong, what was made, or what the choice means."""
        entry, warn = self.entry, False
        if self.working():
            said = f"{texts.STATUS[self.choice['how']]} {int(self._percent)} %"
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
        set_role(self.note, 'warning' if warn else 'dim')
        self.note.setText(said)
        self.show_files.setVisible(isinstance(self.outcome, Path))

    def _about(self, entry) -> tuple[str, bool]:
        how = self.choice['how']
        if entry is None:
            return texts.HOW_NOTES[how], False
        taken = entry.taken
        if how == 'burn':
            if missing := self._lacking():
                return texts.NO_LETTERS.format(letters=' '.join(missing[:12])), True
        said = []
        if taken.words.guessed and entry.encoding is None:
            return texts.GUESSED, True
        if taken.words.left_out:
            said.append(texts.LEFT_OUT.format(count=taken.words.left_out))
        said.append(texts.HOW_NOTES[how])
        if how == 'burn' and self.clip.video.hdr:
            said.append(texts.HDR_NOTE)
        return ' '.join(said), False

    # ----- what the window calls -----
    def hidden(self):
        self.errands.forget('still')

    def shutdown(self):
        if self.opening is not None:
            self.opening.cancel()
        self._forget()

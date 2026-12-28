"""The list of Convert: one row per video, a line of words above a row of its own frames that fills up as it is converted."""
from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core import fonts, icons, motion, moves, strip, theme, words
from core.encode import Damaged, TooShort
from core.details import show_details
from core.errors import MediaError
from core.shortlabel import ShortLabel
from core.widgets import button, label, set_icon, set_role

from . import logic, texts

READING, READY, WAITING, WORKING, DONE, FAILED, STOPPED = STATES = (
    'reading', 'ready', 'waiting', 'working', 'done', 'failed', 'stopped')
STATE_WIDTH = 100       # px: "En espera", "Terminado" with its check mark
CAPTION = 26
BELOW = 16              # px between two videos
NAME = 180             # px that a long name keeps, whatever else its row has to say
BEFORE = (READY, WAITING, STOPPED)     # what it will become is still to come
SIGNS = {DONE: 'check', FAILED: 'warning'}
ON_STRIP = {READING: 'waiting', READY: 'waiting', WAITING: 'waiting', STOPPED: 'waiting', WORKING: 'working', DONE: 'done',
            FAILED: 'failed'}


class StripView(QWidget):
    """The row of frames of one video."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = None
        self.upright = False
        self.done, self.state = 0.0, 'waiting'
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._size()

    def set_clip(self, clip):
        self.release()
        self.upright = clip.video.upright
        self.frames = strip.Frames.of(clip)
        self.frames.ready.connect(self.update)
        self._size()
        self.update()                   # painting is what loads the frames

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_done(self, done: float, state: str):
        if (done, state) != (self.done, self.state):
            self.done, self.state = done, state
            self.update()

    def _size(self):
        _, _, high = strip.layout(max(self.width(), 300) - 2 * theme.SIDE, self.upright, strip.bar_room(self))
        self.setFixedHeight(round(high) + 2 * theme.FRAME)

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self._size()

    def paintEvent(self, _event):       # noqa: N802
        place = QRectF(self.rect()).adjusted(theme.SIDE, theme.FRAME, -theme.SIDE, -theme.FRAME)
        painter = QPainter(self)
        if self.frames is not None:                     # only rows that are on the screen are painted and load their frames
            strip.paint(painter, place, self.frames, done=self.done, state=self.state, gives=strip.bar_room(self))
            return
        count, wide, high = strip.layout(place.width(), False, strip.bar_room(self))      # not read yet, or it cannot be
        for number in range(count):
            painter.fillRect(QRectF(place.x() + number * (wide + theme.GAP), place.y(), wide, high),
                             QColor(theme.PALETTE['raised']))


class Row(QWidget):
    """``action``: the button in the line (what it does depends on the state); ``off``: take it off the list."""
    action = Signal(object)
    off = Signal(object)

    def __init__(self, key: int, path: Path, parent=None):
        super().__init__(parent)
        self.key, self.path = key, Path(path)
        self.clip = self.made = self.error = None
        self.into: tuple[str, ...] = ()         # the folders it came in, for "Keep folders"
        self.foreseen = None                    # logic.Foreseen, before it is converted
        self.made_with = None           # the settings it was last converted with, and whether next to the original
        self.state, self.percent, self.left = READING, 0.0, None
        self.sign = QLabel()
        self.sign.setFixedWidth(21)
        self.how = label('')
        self.how.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.name = ShortLabel()
        self.name.setProperty('kind', 'row')
        self.facts = label('', 'data')
        self.figures = QLabel()                         # "812 MB to 96.4 MB 88% smaller", "19 s left"
        self.figures.setTextFormat(Qt.TextFormat.RichText)
        self.problem = ShortLabel('warning', Qt.TextElideMode.ElideRight)
        self.note = ShortLabel('dim', Qt.TextElideMode.ElideRight)      # the first thing that differs from the original
        self.notes = button('', self.show_details, 'icon')
        set_icon(self.notes, 'info', 16)
        self.notes.setAccessibleName(texts.NOTES)
        self.act = button('', lambda: self.action.emit(self))
        self.cross = button('', lambda: self.off.emit(self), 'icon')
        set_icon(self.cross, 'close', 13)
        for key in (self.notes, self.act, self.cross):
            key.setProperty('low', True)
        state = QWidget()
        state.setFixedWidth(STATE_WIDTH)
        inside = QHBoxLayout(state)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(0)
        inside.addWidget(self.sign)
        inside.addWidget(self.how)
        inside.addStretch(1)
        self.caption = QWidget()
        self.caption.setFixedHeight(CAPTION)
        line = QHBoxLayout(self.caption)
        line.setContentsMargins(theme.SIDE, 0, theme.SIDE - 8, 4)
        line.setSpacing(0)
        line.addWidget(state)
        line.addWidget(self.name, 1)
        line.addSpacing(18)
        for widget in (self.facts, self.figures, self.problem, self.note, self.notes, self.act):
            line.addWidget(widget)
            if widget in (self.facts, self.figures):
                line.addSpacing(12)
        line.addWidget(self.cross)
        self.line = line
        self.strip = StripView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, BELOW - 2 * theme.FRAME)
        layout.setSpacing(0)
        layout.addWidget(self.caption)
        layout.addWidget(self.strip)
        self.name.set_words(self.path.name)
        self.name.setMinimumWidth(min(self.name.sizeHint().width(), NAME))      # what follows it gives way first
        theme.bind(self, self.show_state)

    # ----- what happened -----
    def set_clip(self, clip):
        self.clip = clip
        self.strip.set_clip(clip)
        self.set_state(READY)

    def foresee(self, foreseen):
        """What it will become with the choices made now; None: not known yet."""
        if foreseen != self.foreseen:
            self.foreseen = foreseen
            if self.state in BEFORE:
                self._show_facts()

    def set_state(self, state: str, *, percent: float = 0.0, made=None, error=None):
        with moves.change(self, lambda: moves.parts(self.caption), duration=motion.QUICK):
            self.state, self.percent, self.left = state, percent, None
            self.made, self.error = made, error
            self.show_state()

    def fail(self, error: Exception):
        """Where it broke: the place the engine names, else how far it was."""
        reached, seconds = self.percent / 100, self.clip.seconds if self.clip else None
        at = error.at if isinstance(error, Damaged) else error.made if isinstance(error, TooShort) else None
        if at is not None and seconds:
            reached = min(0.99, at / seconds)
        self.set_state(FAILED, percent=reached * 100, error=error)

    def moved(self, percent: float, left: float | None):
        self.percent, self.left = percent, left
        self.how.setText(texts.ROW_PERCENT.format(percent=int(percent)))
        self.figures.setText(html.escape(words.short_left(left)))
        self.strip.set_done(percent / 100, 'working')
        self._say()

    # ----- how it looks -----
    def show_state(self):
        state, colours = self.state, theme.PALETTE
        working, quiet = state == WORKING, state in (READING, READY, WAITING, STOPPED)
        sign = SIGNS.get(state)
        self.sign.setVisible(sign is not None)
        if sign:
            self.sign.setPixmap(icons.line_icon(sign, colours['warning' if state == FAILED else 'text'], 16))
        self.how.setProperty('kind', 'percent' if working else 'strong')
        set_role(self.how, 'warning' if state == FAILED else 'dim' if quiet else None)
        self.how.setText(texts.ROW_PERCENT.format(percent=int(self.percent)) if working else getattr(texts, state.upper()))
        set_role(self.name, 'dim' if quiet else None)
        self._show_facts()
        notes = self.made.notes if self.made else ()
        self.note.set_words(notes[0] if notes else '')
        self.note.setVisible(bool(notes))
        self.notes.setVisible(bool(notes))
        self.notes.setToolTip('\n'.join([texts.NOTES + ':', *notes]) if notes else '')
        rescued = self.rescued_at()
        self.act.setText({DONE: texts.SHOW_FILE, FAILED: texts.SAVE_UP_TO.format(time=words.clock(rescued)) if rescued else
                          texts.CHOOSE_FILE if self.needs_file() else texts.TRY_AGAIN}.get(state, ''))
        self.act.setVisible(state in (DONE, FAILED))
        self.cross.setToolTip(texts.TAKE_OFF_WORKING if working else texts.TAKE_OFF)
        self.cross.setAccessibleName(self.cross.toolTip())
        self.strip.set_done(1.0 if state == DONE else self.percent / 100 if state in (WORKING, FAILED) else 0.0, ON_STRIP[state])
        self._say()

    def _show_facts(self):
        """The file in figures and what it will be or has become; in place of that, why it cannot be converted."""
        state, coming = self.state, self.foreseen if self.state in BEFORE else None
        problem = str(self.error or '') if state == FAILED else coming.problem if coming else ''
        self.facts.setText(self._facts())
        self.facts.setVisible(self.clip is not None and state != FAILED)
        self.figures.setText(self._figures())
        set_role(self.figures, 'dim' if state in BEFORE else None)
        self.figures.setVisible(state in (WORKING, DONE) or coming is not None and not problem)
        self.problem.setVisible(bool(problem))
        self.problem.set_words(problem)

    def rescued_at(self) -> int | None:
        """The part before the damage can be saved: up to this second."""
        return logic.rescued_at(self.error) if self.state == FAILED and self.clip is not None else None

    def needs_file(self) -> bool:
        """The file itself is the problem: trying again would not help."""
        return self.clip is None or isinstance(self.error, (Damaged, MediaError))

    def _facts(self) -> str:
        if self.clip is None:
            return ''
        return self._size_and_length() + (f'  {words.size(self.clip.size)}' if self.state != DONE else '')

    def _size_and_length(self) -> str:
        video, seconds = self.clip.video, self.clip.seconds
        return f'{video.width}×{video.height}' + (f'  {words.clock(seconds)}' if seconds else '')

    def _figures(self) -> str:
        if self.state in BEFORE:
            coming = self.foreseen
            return '' if coming is None else html.escape(texts.COPIED if coming.copied else texts.AFTER.format(size=logic.about(coming.bytes)))
        if self.state != DONE:
            return html.escape(words.short_left(self.left))
        figure = '<span style="font-family:\'{}\'; font-size:{}px">{}</span>'
        before, after = (figure.format(fonts.MONO, theme.SMALL, words.size(number)) for number in (self.clip.size, self.made.size))
        change = html.escape(words.shorter(self.clip.size, self.made.size))
        return f'{before}&nbsp; {html.escape(texts.TO)}&nbsp; {after}&nbsp; &nbsp;{change}'

    def _say(self):
        self.setAccessibleName(texts.ROW_NAME.format(name=self.path.name, state=self.how.text()))

    def show_details(self):
        """All there is to know about this video, to read and to copy."""
        return show_details(self.window(), texts.DETAILS_TITLE, texts.DETAILS_LINE.format(name=self.path.name, state=self.how.text()),
                            self.details())

    def details(self) -> str:
        parts = []
        if self.error is not None:
            parts += [str(self.error), getattr(self.error, 'details', '')]
        elif self.state in BEFORE and self.foreseen is not None:
            parts.append(self.foreseen.problem or texts.DETAILS_EXPECTED.format(facts=html.unescape(self._figures())))
        if self.made is not None:
            parts += self.made.notes
            parts.append('\n'.join([texts.DETAILS_MADE.format(facts=words.size(self.made.size)), str(self.made.path)]))
        facts = f'{self._size_and_length()}  {words.size(self.clip.size)}' if self.clip is not None else ''
        parts.append('\n'.join([texts.DETAILS_ORIGINAL.format(facts=facts).rstrip(), str(self.path)]))
        return '\n\n'.join(part for part in parts if part)

    def release(self):
        self.strip.release()

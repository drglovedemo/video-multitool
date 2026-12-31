"""One row of Convert's list: a line of words above a row of the video's own frames that fills up as it is converted. A row shows any
``Video``: ``listing.List`` keeps a few of them, for the videos in sight, and gives each another video as the list scrolls."""
from __future__ import annotations

import html

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core import fonts, icons, motion, moves, strip, theme, words
from core.shortlabel import ShortLabel
from core.widgets import button, label, set_icon, set_role

from . import texts
from .videos import BEFORE, DONE, FAILED, READING, READY, STOPPED, WAITING, WORKING, Video

STATE_WIDTH = 100       # px: "En espera", "Terminado" with its check mark
CAPTION = 26
BELOW = 16              # px between two videos
OVER = 4                # px of these that lie over the words: a selected row has a ground, which goes round it
NAME = 180              # px that a long name keeps, whatever else its row has to say
QUIET = (READING, *BEFORE)
SIGNS = {DONE: 'check', FAILED: 'warning'}
ON_STRIP = {READING: 'waiting', READY: 'waiting', WAITING: 'waiting', STOPPED: 'waiting', WORKING: 'working', DONE: 'done',
            FAILED: 'failed'}


def strip_height(width: int, gives: float) -> int:
    """Of the row of frames in a list this wide. ``gives``: as in ``strip.layout``."""
    return round(strip.layout(max(width, 300) - 2 * theme.SIDE, False, gives)[2]) + 2 * theme.FRAME


def height(width: int, gives: float) -> int:
    """Every row is as high as every other one (an upright video gets more frames, not higher ones)."""
    return CAPTION + strip_height(width, gives) + BELOW - 2 * theme.FRAME


class StripView(QWidget):
    """The row of frames of one video."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = None
        self.gives = 0.0                # px it is wider than beside the scroll bar
        self.done, self.state = 0.0, 'waiting'
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_clip(self, clip):
        if clip is None or self.frames is None or self.frames.clip is not clip:
            self.release()
            if clip is not None:
                self.frames = strip.Frames.of(clip)
                self.frames.ready.connect(self.update)
            self.update()               # painting is what loads the frames

    def release(self):
        if self.frames is not None:
            self.frames.ready.disconnect(self.update)
            self.frames.drop()
            self.frames = None

    def set_done(self, done: float, state: str):
        if (done, state) != (self.done, self.state):
            self.done, self.state = done, state
            self.update()

    def paintEvent(self, _event):       # noqa: N802
        place = QRectF(self.rect()).adjusted(theme.SIDE, theme.FRAME, -theme.SIDE, -theme.FRAME)
        painter = QPainter(self)
        if self.frames is not None:
            strip.paint(painter, place, self.frames, done=self.done, state=self.state, gives=self.gives)
            return
        count, wide, high = strip.layout(place.width(), False, self.gives)      # not read yet, or it cannot be
        for number in range(count):
            painter.fillRect(QRectF(place.x() + number * (wide + theme.GAP), place.y(), wide, high),
                             QColor(theme.PALETTE['raised']))


class Row(QWidget):
    """``action``: the button in the line (what it does depends on the state); ``off``: take it off the list; ``details``: all about it."""
    action = Signal(object)
    off = Signal(object)
    details = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.video: Video | None = None
        self.sign = QLabel()
        self.sign.setFixedWidth(21)
        self.how = label('')
        self.name = ShortLabel()
        self.name.setProperty('kind', 'row')
        self.facts = label('', 'data')
        self.figures = QLabel()                         # "812 MB to 96.4 MB 88% smaller", "19 s left"
        self.figures.setTextFormat(Qt.TextFormat.RichText)
        for words_ in (self.how, self.facts, self.figures):
            words_.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)        # a press on them chooses the row
        self.problem = ShortLabel('warning', Qt.TextElideMode.ElideRight)
        self.note = ShortLabel('dim', Qt.TextElideMode.ElideRight)      # the first thing that differs from the original
        self.notes = button('', lambda: self.details.emit(self.video), 'icon')
        set_icon(self.notes, 'info', 16)
        self.notes.setAccessibleName(texts.NOTES)
        self.act = button('', lambda: self.action.emit(self.video))
        self.cross = button('', lambda: self.off.emit(self.video), 'icon')
        set_icon(self.cross, 'close', 13)
        self.buttons = self.notes, self.act, self.cross
        for key in self.buttons:
            key.setProperty('low', True)
        self.set_stops(False)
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
        self.strip = StripView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, OVER, 0, BELOW - 2 * theme.FRAME - OVER)
        layout.setSpacing(0)
        layout.addWidget(self.caption)
        layout.addWidget(self.strip, 1)
        theme.bind(self, self.show_state)

    def set_stops(self, on: bool):
        """Does Tab stop at its buttons? Only in the current row: else the way through a list would have no end."""
        self.stops = on
        for key in self.buttons:
            key.setFocusPolicy(Qt.FocusPolicy.TabFocus if on else Qt.FocusPolicy.NoFocus)

    # ----- which video -----
    def show_video(self, video: Video):
        """Another video, at once: nothing on the row moves."""
        moves.finish(self)
        self.video = video
        self.name.set_words(video.path.name)
        self.name.setMinimumWidth(min(self.name.sizeHint().width(), NAME))      # what follows it gives way first
        self.show_state()

    def release(self):
        self.strip.release()
        self.video = None

    def changed(self, moved: bool = False):
        """The video has something new to say."""
        if moved:
            self._show_progress()
            return
        with moves.change(self, lambda: moves.parts(self.caption), duration=motion.QUICK):
            self.show_state()

    # ----- how it looks -----
    def show_state(self):
        video, colours = self.video, theme.PALETTE
        if video is None:
            return
        state = video.state
        working, quiet, sign = state == WORKING, state in QUIET, SIGNS.get(state)
        self.sign.setVisible(sign is not None)
        if sign:
            self.sign.setPixmap(icons.line_icon(sign, colours['warning' if state == FAILED else 'text'], 16))
        self.how.setProperty('kind', 'percent' if working else 'strong')
        set_role(self.how, 'warning' if state == FAILED else 'dim' if quiet else None)
        self.how.setText(video.how())
        set_role(self.name, 'dim' if quiet else None)
        self.show_facts()
        notes = video.notes()
        self.note.set_words(notes[0] if notes else '')
        self.note.setVisible(bool(notes))
        self.notes.setVisible(bool(notes))
        self.notes.setToolTip('\n'.join([texts.NOTES + ':', *notes]) if notes else '')
        self.act.setText(video.action())
        self.act.setVisible(bool(video.action()))
        self.cross.setToolTip(texts.TAKE_OFF_WORKING if working else texts.TAKE_OFF)
        self.cross.setAccessibleName(self.cross.toolTip())
        self.strip.set_clip(video.clip)
        self.strip.set_done(1.0 if state == DONE else video.percent / 100 if state in (WORKING, FAILED) else 0.0, ON_STRIP[state])
        self.setAccessibleName(video.spoken())

    def show_facts(self):
        """The file in figures and what it will be or has become; in place of that, why it cannot be converted."""
        video, state = self.video, self.video.state
        problem = video.problem()
        self.facts.setText(video.facts())
        self.facts.setVisible(video.clip is not None and state != FAILED)
        self.figures.setText(self._figures())
        set_role(self.figures, 'dim' if state in BEFORE else None)
        self.figures.setVisible(state in (WORKING, DONE) or bool(video.expected()))
        self.problem.setVisible(bool(problem))
        self.problem.set_words(problem)

    def _show_progress(self):
        self.how.setText(self.video.how())
        self.figures.setText(self._figures())
        self.strip.set_done(self.video.percent / 100, 'working')
        self.setAccessibleName(self.video.spoken())

    def _figures(self) -> str:
        video = self.video
        if video.state == DONE:
            return changed_size(video.clip.size, video.made.size)
        return html.escape(words.short_left(video.left) if video.state == WORKING else video.expected())


def changed_size(before: int, after: int) -> str:
    """"812 MB to 96.4 MB 88% smaller", with the sizes in the letters for figures."""
    figure = '<span style="font-family:\'{}\'; font-size:{}px">{}</span>'
    before_, after_ = (figure.format(fonts.MONO, theme.SMALL, words.size(number)) for number in (before, after))
    return f'{before_}&nbsp; {html.escape(texts.TO)}&nbsp; {after_}&nbsp; &nbsp;{html.escape(words.shorter(before, after))}'

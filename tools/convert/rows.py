"""The list of Convert: one row per video, a line of words above a row of its own frames that fills up as it is converted."""
from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QToolTip, QVBoxLayout, QWidget

from core import fonts, icons, strip, theme, words
from core.encode import Damaged, TooShort
from core.errors import MediaError
from core.widgets import button, label, set_icon, set_role

from . import texts

READING, READY, WAITING, WORKING, DONE, FAILED, STOPPED = STATES = (
    'reading', 'ready', 'waiting', 'working', 'done', 'failed', 'stopped')
STATE_WIDTH = 100       # px: "En espera", "Terminado" with its check mark
CAPTION = 26
BELOW = 16              # px between two videos
SIGNS = {DONE: 'check', FAILED: 'warning'}
ON_STRIP = {READING: 'waiting', READY: 'waiting', WAITING: 'waiting', STOPPED: 'waiting', WORKING: 'working', DONE: 'done',
            FAILED: 'failed'}


class ShortLabel(QLabel):
    """Words that give way when the room ends: shortened in the middle (names) or at the end, whole in the tooltip. Only what is
    painted is shortened: a label that changed its text while it is being laid out would start the layout again."""

    def __init__(self, role: str | None = None, where=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self.where = where
        if role:
            self.setProperty('role', role)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def set_words(self, text: str):
        self.setText(' '.join(text.split()))
        self.setAccessibleName(self.text())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), self.where, self.contentsRect().width())

    def is_cut(self) -> bool:
        return self.shown_text() != self.text()

    def sizeHint(self):         # noqa: N802 (Qt's name)
        hint = super().sizeHint()
        hint.setWidth(self.fontMetrics().horizontalAdvance(self.text()) + 4)
        return hint

    def minimumSizeHint(self):  # noqa: N802
        hint = super().minimumSizeHint()
        hint.setWidth(40)
        return hint

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            if self.is_cut():
                QToolTip.showText(event.globalPos(), self.text(), self)
            return True
        return super().event(event)

    def paintEvent(self, _event):       # noqa: N802
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(self.alignment()), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()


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
        _, _, high = strip.layout(max(self.width(), 300) - 2 * theme.SIDE, self.upright)
        self.setFixedHeight(round(high) + 2 * theme.FRAME)

    def resizeEvent(self, event):       # noqa: N802
        super().resizeEvent(event)
        self._size()

    def paintEvent(self, _event):       # noqa: N802
        place = QRectF(self.rect()).adjusted(theme.SIDE, theme.FRAME, -theme.SIDE, -theme.FRAME)
        painter = QPainter(self)
        if self.frames is not None:                     # only rows that are on the screen are painted and load their frames
            strip.paint(painter, place, self.frames, done=self.done, state=self.state)
            return
        count, wide, high = strip.layout(place.width(), False)          # not read yet, or it cannot be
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
        self.notes = button('', self._show_notes, 'icon')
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
        for widget in (self.facts, self.figures, self.problem, self.notes, self.act):
            line.addWidget(widget)
            if widget is self.facts:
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
        theme.bind(self, self.show_state)

    # ----- what happened -----
    def set_clip(self, clip):
        self.clip = clip
        self.strip.set_clip(clip)
        self.set_state(READY)

    def set_state(self, state: str, *, percent: float = 0.0, made=None, error=None):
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
        self.facts.setText(self._facts())
        self.facts.setVisible(self.clip is not None and state != FAILED)
        self.figures.setText(self._figures())
        self.figures.setVisible(state in (WORKING, DONE))
        self.problem.setVisible(state == FAILED)
        self.problem.set_words(str(self.error or ''))
        notes = self.made.notes if self.made else ()
        self.notes.setVisible(bool(notes))
        self.notes.setToolTip('\n'.join([texts.NOTES + ':', *notes]) if notes else '')
        self.act.setText({DONE: texts.SHOW_FILE, FAILED: texts.CHOOSE_FILE if self.needs_file() else texts.TRY_AGAIN}.get(state, ''))
        self.act.setVisible(state in (DONE, FAILED))
        self.cross.setToolTip(texts.TAKE_OFF_WORKING if working else texts.TAKE_OFF)
        self.cross.setAccessibleName(self.cross.toolTip())
        self.strip.set_done(1.0 if state == DONE else self.percent / 100 if state in (WORKING, FAILED) else 0.0, ON_STRIP[state])
        self._say()

    def needs_file(self) -> bool:
        """The file itself is the problem: trying again would not help."""
        return self.clip is None or isinstance(self.error, (Damaged, MediaError))

    def _facts(self) -> str:
        if self.clip is None:
            return ''
        video = self.clip.video
        parts = [f'{video.width}×{video.height}']
        if self.clip.seconds:
            parts.append(words.clock(self.clip.seconds))
        if self.state != DONE:
            parts.append(words.size(self.clip.size))
        return '  '.join(parts)

    def _figures(self) -> str:
        if self.state != DONE:
            return html.escape(words.short_left(self.left))
        figure = '<span style="font-family:\'{}\'; font-size:{}px">{}</span>'
        before, after = (figure.format(fonts.MONO, theme.SMALL, words.size(number)) for number in (self.clip.size, self.made.size))
        change = html.escape(words.shorter(self.clip.size, self.made.size))
        return f'{before}&nbsp; {html.escape(texts.TO)}&nbsp; {after}&nbsp; &nbsp;{change}'

    def _say(self):
        self.setAccessibleName(texts.ROW_NAME.format(name=self.path.name, state=self.how.text()))

    def _show_notes(self):
        from core.widgets import info
        info(self, texts.NOTES, '\n\n'.join(self.made.notes))

    def release(self):
        self.strip.release()

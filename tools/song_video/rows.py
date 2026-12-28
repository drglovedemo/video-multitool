"""The list of songs: one line each. The open one has a lighter ground; its pictures and its part are shown beside and below."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from core import icons, page_texts, theme, words
from core.details import show_problem
from core.shortlabel import ShortLabel
from core.widgets import button, label, set_icon, set_role

from . import logic, texts

READING, READY, WAITING, WORKING, DONE, FAILED, STOPPED = STATES = (
    'reading', 'ready', 'waiting', 'working', 'done', 'failed', 'stopped')
HEIGHT = 34
STATE_WIDTH = 96            # px: "Terminado" with its check mark, "Sin imagen" with its sign


class Row(QWidget):
    """``opened``: it was clicked. ``action``: the button in the line. ``off``: take it off the list."""
    opened = Signal(object)
    action = Signal(object)
    off = Signal(object)

    def __init__(self, key: int, song: logic.Song, parent=None):
        super().__init__(parent)
        self.key, self.song = key, song
        self.state, self.percent = READING, 0.0
        self.made = self.error = self.made_from = None      # encode.Made, the problem, the Order it was made from
        self.open = False
        self.setFixedHeight(HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.sign = QLabel()
        self.sign.setFixedWidth(20)
        self.how = label('')
        self.name = ShortLabel()
        self.name.setProperty('kind', 'strong')
        self.name.set_words(song.path.name)
        self.facts = label('', 'data')
        for words_ in (self.how, self.facts):
            words_.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.act = button(page_texts.SHOW_FILE, lambda: self.action.emit(self))
        self.cross = button('', lambda: self.off.emit(self), 'icon', texts.TAKE_OFF)
        self.cross.setAccessibleName(texts.TAKE_OFF)
        set_icon(self.cross, 'close', 13)
        for key_ in (self.act, self.cross):
            key_.setProperty('low', True)
        state = QWidget()
        state.setFixedWidth(STATE_WIDTH)
        inside = QHBoxLayout(state)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(0)
        inside.addWidget(self.sign)
        inside.addWidget(self.how, 1)
        line = QHBoxLayout(self)
        line.setContentsMargins(8, 0, 2, 0)
        line.setSpacing(0)
        line.addWidget(state)
        line.addWidget(self.name, 1)
        line.addSpacing(12)
        line.addWidget(self.facts)
        line.addSpacing(8)
        line.addWidget(self.act)
        line.addWidget(self.cross)
        theme.bind(self, self.show_state)

    def set_state(self, state: str, *, percent: float = 0.0, made=None, error=None):
        self.state, self.percent, self.made, self.error = state, percent, made, error
        self.show_state()

    def moved(self, percent: float):
        self.percent = percent
        self.how.setText(texts.PERCENT.format(percent=int(percent)))
        self._say()

    def set_open(self, opened: bool):
        self.open = opened
        self.update()

    def lacks_picture(self) -> bool:
        return self.song.clip is not None and not self.song.used

    def show_state(self):
        state = self.state
        lacking = self.lacks_picture() and state in (READY, STOPPED)
        amber = state == FAILED or lacking
        sign = 'warning' if amber else 'check' if state == DONE else None
        self.sign.setVisible(sign is not None)
        if sign:
            self.sign.setPixmap(icons.line_icon(sign, theme.PALETTE['warning' if amber else 'text'], 15))
        self.how.setProperty('kind', 'strong')
        set_role(self.how, 'warning' if amber else None if state in (WORKING, DONE) else 'dim')
        self.how.setText(texts.NO_PICTURE if lacking else texts.PERCENT.format(percent=int(self.percent)) if state == WORKING
                         else getattr(texts, state.upper()))
        song = self.song
        self.facts.setVisible(song.clip is not None)
        if song.clip is not None:
            whole = words.clock(song.seconds)
            self.facts.setText(whole if song.whole else texts.PART_OF.format(part=words.clock(song.end - song.start), whole=whole))
        self.act.setVisible(state == DONE)
        self.cross.setEnabled(state not in (WAITING, WORKING))
        self._say()

    def _say(self):
        self.setAccessibleName(texts.ROW_NAME.format(name=self.song.path.name, state=self.how.text()))

    def show_details(self):
        """All that is known about why this song failed, to read and to copy."""
        return show_problem(self, self.song.path.name, self.how.text(), self.error, self.song.path)

    # ----- the mouse and the keyboard -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self.opened.emit(self)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.opened.emit(self)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        if self.open:
            theme.fill(painter, self.rect(), theme.PALETTE['selection'])
        if self.hasFocus():
            painter.setPen(QPen(QColor(theme.PALETTE['text']), 2))
            theme.box(painter, self.rect().adjusted(1, 1, -1, -1))

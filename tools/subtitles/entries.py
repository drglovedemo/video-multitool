"""The subtitles one can choose from: the tracks in the video, files, and what was written here. One line each."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from core import icons, theme
from core.shortlabel import ShortLabel
from core.widgets import button, label, set_icon, set_role

from . import languages, texts

READING, READY, FAILED = STATES = ('reading', 'ready', 'failed')
HEIGHT = 34
KEPT = 100                      # corrections that can be taken back
KINDS = {'subrip': 'SRT', 'srt': 'SRT', 'mov_text': 'MP4', 'webvtt': 'VTT', 'vtt': 'VTT', 'ass': 'ASS', 'ssa': 'ASS'}


class Entry(QWidget):
    """``opened``: it was clicked. ``off``: take it off the list (files only)."""
    opened = Signal(object)
    off = Signal(object)

    def __init__(self, number: int, track=None, path: Path | None = None, heard: str | None = None, back=None, parent=None):
        """A track, a file, what the computer wrote down (``heard``: the language), what a crash had cut off (``back``: a
        ``recovery.Draft``), or none of these: written by hand."""
        super().__init__(parent)
        self.track, self.path, self.heard, self.back = track, path, heard is not None, back
        self.language = (languages.short(track.language) if track else languages.of_name(path.stem) if path else
                         back.language if back else languages.short(heard or ''))
        self.state, self.taken, self.problem, self.open = READING, None, '', False
        self.before: list = []                      # what was there before each correction, for "Undo"
        self.after: list = []                       # what was undone, for Ctrl+Y
        self.unsaved = False                        # corrected, or written by the computer, and in no file yet
        self.encoding: str | None = None            # the one the user chose
        self.setFixedHeight(HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.where = label(texts.IN_VIDEO if track else texts.FROM_FILE if path else texts.FROM_SPEECH if self.heard else
                           texts.BROUGHT_BACK if back else texts.BY_HAND, 'dim')
        self.where.setFixedWidth(96)
        self.sign = QLabel()
        self.name = ShortLabel()
        self.name.setProperty('kind', 'strong')
        self.title = self._name(number)
        self.name.set_words(self.title)
        self.facts = label('', 'data')
        for item in (self.where, self.facts):
            item.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.cross = button('', lambda: self.off.emit(self), 'icon', texts.TAKE_OFF)
        self.cross.setAccessibleName(texts.TAKE_OFF)
        self.cross.setProperty('low', True)
        set_icon(self.cross, 'close', 13)
        line = QHBoxLayout(self)
        line.setContentsMargins(8, 0, 2 if track is None else 8, 0)
        line.setSpacing(0)
        line.addWidget(self.where)
        line.addWidget(self.sign)
        line.addWidget(self.name, 1)
        line.addSpacing(12)
        line.addWidget(self.facts)
        line.addSpacing(4)
        line.addWidget(self.cross)
        self.cross.setVisible(track is None)        # (only now: before it has a parent it would be a window of its own)
        if track is not None and not track.text:
            self.state, self.problem = FAILED, texts.MADE_OF_PICTURES
        theme.bind(self, self.show_state)

    def _name(self, number: int) -> str:
        if self.path is not None:
            return self.path.name
        if self.heard:
            return texts.BY_COMPUTER
        if self.track is None:
            return self.back.name if self.back else texts.MY_LINES
        said = [texts.LANGUAGES.get(self.language, self.track.language), self.track.title]
        return ', '.join(part for part in said if part) or texts.TRACK.format(number=number)

    @property
    def by_hand(self) -> bool:
        return self.track is None and self.path is None and not self.heard and self.back is None

    @property
    def usable(self) -> bool:
        return self.state == READY

    @property
    def lasting(self) -> bool:
        """Whether its trouble stays: pictures never become text."""
        return self.track is not None and not self.track.text

    def set_taken(self, taken):
        self.state, self.taken, self.problem, self.after = READY, taken, '', []
        self.show_state()

    def correct(self, words):
        """Other lines take the place of these. Nothing happens when they are the same."""
        if words is self.taken.words:
            return
        self.before = [*self.before[-(KEPT - 1):], (self.taken, self.unsaved)]
        self.taken, self.unsaved, self.after = replace(self.taken, words=words), True, []
        self.show_state()

    def undo(self):
        self.after.append((self.taken, self.unsaved))
        self.taken, unsaved = self.before.pop()
        self.unsaved = unsaved or self.unsaved and self.heard
        self.show_state()

    def redo(self):
        self.before.append((self.taken, self.unsaved))
        self.taken, self.unsaved = self.after.pop()
        self.show_state()

    def set_problem(self, problem: str):
        self.state, self.taken, self.problem = FAILED, None, problem
        self.show_state()

    def set_open(self, opened: bool):
        self.open = opened
        self.update()

    def show_state(self):
        failed = self.state == FAILED
        self.sign.setVisible(failed)
        if failed:
            self.sign.setPixmap(icons.line_icon('warning', theme.PALETTE['warning'], 15))
            self.sign.setContentsMargins(0, 0, 6, 0)
        kind = (KINDS.get(self.track.codec, self.track.codec.upper()) if self.track else self.path.suffix[1:].upper() if self.path else
                texts.LANGUAGES.get(self.language, self.language.upper()))
        if self.taken is not None:
            kind = f'{kind}  {texts.LINES.format(count=len(self.taken.words.cues))}'.strip()
        elif self.lasting:
            kind = texts.PICTURES_ONLY
        self.facts.setText(kind)
        set_role(self.name, 'dim' if self.lasting else None)
        self.setAccessibleName(f'{self.name.text()}, {kind}')

    # ----- the mouse and the keyboard -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(self)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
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

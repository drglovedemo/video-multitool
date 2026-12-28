"""A page with nothing in it yet: what to drop there, the buttons that do the same, and what the page is for.

    self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILE, self.choose_file)])
    self.empty.say(texts.OPENING)           # in place of the large words, while a file is read; '' puts them back
    self.empty.problem('...')               # why nothing came of it; '' takes it away

The whole area takes a drop (the window does that). ``EmptyArea`` is the area alone, for a page that has it inside something else.
"""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .widgets import button, label

LEFT, TOP = 28, 26              # px from the area's edge to its words
BESIDE = 16                     # px from the words to the first button
BETWEEN = 8                     # px between two buttons


def _sentence(words: str) -> str:
    return words if not words or words[-1] in '.!?…' else f'{words}.'


class EmptyArea(QFrame):
    """``does``: one plain sentence on what the page makes of the files. ``more``: a second one, where files are not all there is to say."""

    def __init__(self, drop: str, does: str = '', buttons=(), more: str = '', parent=None):
        super().__init__(parent)
        self.setProperty('role', 'drop')
        self._drop = drop
        self.words = label(drop, 'big_title')
        line = QHBoxLayout()
        line.setSpacing(BETWEEN)
        line.addWidget(self.words)
        line.addSpacing(BESIDE - BETWEEN)
        self.buttons = [button(words, slot, 'line') for words, slot in buttons]
        for key in self.buttons:
            line.addWidget(key)
        line.addStretch(1)
        self.does, self.more = label(_sentence(does), 'dim', wrap=True), label(_sentence(more), 'dim', wrap=True)
        self.trouble = label('', 'warning', wrap=True)
        self.trouble.setVisible(False)
        inside = QVBoxLayout(self)
        inside.setContentsMargins(LEFT, TOP, LEFT, TOP)
        inside.setSpacing(0)
        inside.addLayout(line)
        inside.addSpacing(10)
        for words in (self.does, self.more):
            inside.addWidget(words)                     # (shown before it has its place it would be a window for a moment)
            words.setVisible(bool(words.text()))
            inside.addSpacing(4)
        inside.addSpacing(8)
        inside.addWidget(self.trouble)
        inside.addStretch(1)

    def say(self, words: str = ''):
        self.words.setText(words or self._drop)

    def problem(self, words: str = ''):
        self.trouble.setText(words)
        self.trouble.setVisible(bool(words))


class EmptyPage(QWidget):
    """The area with the page's margins round it. ``under_keys``: a command line stands above it."""

    def __init__(self, drop: str, does: str = '', buttons=(), more: str = '', *, under_keys: bool = False, parent=None):
        super().__init__(parent)
        self.area = EmptyArea(drop, does, buttons, more)
        around = QVBoxLayout(self)
        around.setContentsMargins(theme.SIDE, 8 if under_keys else theme.SIDE, theme.SIDE, theme.SIDE)
        around.addWidget(self.area)
        self.words, self.buttons, self.trouble = self.area.words, self.area.buttons, self.area.trouble
        self.say, self.problem = self.area.say, self.area.problem

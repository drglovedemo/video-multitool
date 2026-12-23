"""The line under the list: what happened, with a sign before it, and the button that shows the file."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from core import theme
from core.icons import line_icon
from core.widgets import button, label, set_role

from . import texts

SIGN = 16


class StateLine(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.sign = QLabel()
        self.sign.setFixedWidth(SIGN)
        self.sign.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.words = label('', wrap=True)
        self.words.setTextFormat(Qt.TextFormat.PlainText)
        self.words.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.show_file = button(texts.SHOW_FILE, role='outlined')
        row.addWidget(self.sign)
        row.addWidget(self.words, 1)
        row.addWidget(self.show_file)
        self.setMinimumHeight(theme.KEY)        # a button's height: the list above does not move as words come
        self._icon = ''
        theme.bind(self, self._draw)
        self.say('')

    def say(self, words: str, icon: str = '', role: str | None = None, show_file: bool = False):
        self.words.setText(words)
        set_role(self.words, role)
        self._icon = icon
        self.sign.setVisible(bool(icon))
        self._draw()
        self.show_file.setVisible(show_file)

    def _draw(self):
        if self._icon:
            colour = theme.PALETTE['warning' if self._icon == 'warning' else 'text']
            self.sign.setPixmap(line_icon(self._icon, colour, SIGN))
        else:
            self.sign.clear()

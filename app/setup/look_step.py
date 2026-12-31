"""The setup window's second step: light, dark or the computer's own. It shows the choice and says what was picked (``SetupWindow``
passes it on to Settings, which saves it and puts it on at once)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core.widgets import Segmented, button, label

from . import texts


class LookStep(QWidget):
    appearance_picked = Signal(str)     # 'system', 'light' or 'dark'

    def __init__(self, settings, back, go_on, where: str):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.LOOK_TITLE, 'title'))
        saved = settings.get('appearance')
        self.appearance = Segmented(list(texts.APPEARANCE_CHOICES.items()), saved if saved in texts.APPEARANCE_CHOICES else 'system')
        self.appearance.setAccessibleName(texts.LOOK_TITLE)
        self.appearance.on_change(self.appearance_picked.emit)
        across = QHBoxLayout()
        across.addWidget(self.appearance)
        across.addStretch()
        column.addLayout(across)
        column.addWidget(label(texts.LOOK_LATER, 'small', wrap=True))
        column.addStretch()
        buttons = QHBoxLayout()
        self.back = button(texts.BUTTON_BACK, back, 'outlined')
        buttons.addWidget(self.back)
        buttons.addSpacing(8)
        buttons.addWidget(label(where, 'small'))
        buttons.addStretch()
        self.go_on = button(texts.BUTTON_CONTINUE, go_on, 'primary')
        buttons.addWidget(self.go_on)
        column.addLayout(buttons)

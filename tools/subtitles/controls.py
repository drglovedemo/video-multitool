"""A small control of this page: a button with a list of choices."""
from __future__ import annotations

from PySide6.QtCore import Signal

from core.widgets import MenuButton


class Pick(MenuButton):
    """Shows the chosen one of its ``names`` ({key: words})."""
    picked = Signal(object)

    def __init__(self, names: dict, name: str, value, tips: dict | None = None):
        super().__init__('', role='menu')
        self.setProperty('words', 'true')
        self.names, self.name = names, name
        self.actions_ = {}
        for key, words in names.items():
            action = self.add_action(words, lambda _checked=False, key=key: self._pick(key), (tips or {}).get(key, ''))
            action.setCheckable(True)
            self.actions_[key] = action
        self.setToolTip(name)
        self.set_value(value)

    def _pick(self, key):
        self.set_value(key)
        self.picked.emit(key)

    def set_value(self, key):
        self.value = key
        self.setText(self.names[key])
        self.setAccessibleName(f'{self.name}: {self.names[key]}')
        for other, action in self.actions_.items():
            action.setChecked(other == key)

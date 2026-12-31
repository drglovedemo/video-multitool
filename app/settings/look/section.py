"""Settings, Look. All rows apply at once."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from core import motion, theme
from core.settings import TAB_ORDER
from core.widgets import SettingRow, button, label

from .. import texts as shared
from ..section import Section, joined, row_of
from . import texts


class Look(Section):
    key, icon = 'look', 'circle-half'
    texts = (texts,)

    def name(self) -> str:
        return shared.LOOK

    def build(self):
        group = self.group()
        self.appearance = QComboBox()
        for key, name in texts.APPEARANCE_CHOICES.items():
            self.appearance.addItem(name, key)
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(self.settings.get('appearance'))))
        self.appearance.setAccessibleName(texts.APPEARANCE)
        self.appearance.currentIndexChanged.connect(lambda: self.set_appearance(self.appearance.currentData()))
        self.add(group, SettingRow(texts.APPEARANCE, '', self.appearance, buddy=self.appearance), texts.APPEARANCE_WORDS)
        self.standard_order = button(texts.TABS_STANDARD, lambda: self.settings.set(TAB_ORDER, None), 'outlined')      # (the window follows)
        self.add(group, SettingRow(texts.TABS, texts.TABS_NOTE, self.standard_order), texts.TABS_WORDS)
        self.settings.on_change(lambda key: self.show_order() if key == TAB_ORDER else None)
        self.show_order()
        self.animations = self.saved_switch(group, texts.ANIMATIONS, motion.SETTING, words=texts.ANIMATIONS_WORDS)
        self.reduced_motion = row_of(self.animations).add_note(label(texts.REDUCED_MOTION, 'dim', True))
        self.reduced_motion.setVisible(motion.system_reduces_motion())

    def now(self) -> tuple[str, str]:
        moves = self.animations.isChecked() and not motion.system_reduces_motion()
        return joined((self.appearance.currentText(), texts.NOW_ANIMATIONS[moves])), 'dim'

    def show_order(self):
        changed = self.settings.get(TAB_ORDER) is not None
        self.standard_order.setEnabled(changed)
        self.standard_order.setToolTip('' if changed else texts.TABS_IS_STANDARD)

    def set_appearance(self, mode: str):
        """Save light, dark or the computer's own and switch the whole app to it now (no restart)."""
        self.settings.set('appearance', mode)
        theme.apply(mode)

    def appearance_chosen(self, mode: str):
        """The setup window's second step chose it."""
        self.appearance.setCurrentIndex(self.appearance.findData(mode))

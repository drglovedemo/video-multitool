"""Settings, General."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget

import core
from core import language
from core.widgets import SettingRow, button, set_role, shortcut_text

from ... import keys_window, window_texts
from ... import texts as app_texts
from ...parts import StatusLabel
from ...update import texts as update_texts
from ...update.panel import UpdatesBox, every_row, then_row
from .. import texts as shared
from ..section import Section, joined
from . import texts


class General(Section):
    key, icon = 'general', 'info'
    texts = (texts, window_texts, update_texts)

    def name(self) -> str:
        return shared.GENERAL

    def build(self):
        group = self.group()
        # Language: the choice is saved at once and used from the next start; Restart now offers that
        self.built_language = self.page.built_language
        self.language = QComboBox()
        for code, name in language.LANGUAGES.items():       # each name in its own language
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language.current())))
        self.language.setAccessibleName(texts.LANGUAGE)
        self.language.currentIndexChanged.connect(lambda: self.set_language(self.language.currentData()))
        self.language_note = StatusLabel()
        self.language_row = self.add(group, SettingRow(texts.LANGUAGE, self.language_note, self.language, buddy=self.language), texts.LANGUAGE_WORDS)
        self.restart = button(app_texts.BUTTON_RESTART, self.page.restart_wanted.emit, 'primary', app_texts.RESTART_TIP)
        self.restart_line = QWidget()
        line = QHBoxLayout(self.restart_line)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.restart)
        line.addStretch()
        self.language_row.add_below(self.restart_line)
        for widget in (self.language_note, self.restart_line):
            widget.setVisible(False)                         # only once they are in the page
        # The packaged app updates itself; the source version is updated with git
        self.updates_box = self.add(group, UpdatesBox(self.page.updates), texts.UPDATES_WORDS)
        updates = self.page.updates
        self.every_row = self.add(group, every_row(updates), update_texts.EVERY_WORDS, here=updates.supported)
        self.then_row = self.add(group, then_row(updates), update_texts.THEN_WORDS, here=updates.supported)
        self.page.updates.changed.connect(self.changed)
        self.page.updates.note_changed.connect(self.changed)
        self.shortcuts_button = button(texts.SHORTCUTS_SHOW, self.page.shortcuts_wanted.emit, 'outlined')
        self.shortcuts_button.setAccessibleName(window_texts.SHORTCUTS)
        self.add(group, SettingRow(window_texts.SHORTCUTS, texts.SHORTCUTS_NOTE.format(key=shortcut_text(keys_window.KEY)), self.shortcuts_button),
                 texts.SHORTCUTS_WORDS)
        self.setup_button = button(texts.SETUP_START, lambda: self.page.open_setup(), 'outlined')
        self.setup_button.setAccessibleName(texts.SETUP)
        self.add(group, SettingRow(texts.SETUP, '', self.setup_button), texts.SETUP_WORDS)

    def now(self) -> tuple[str, str]:
        updates = self.page.updates
        role = 'error' if updates.note and updates.note_role == 'error' else 'dim'
        return joined((language.LANGUAGES[self.built_language], core.shown_version(), updates.note)), role

    def set_language(self, code: str):
        """Save the language chosen here; it is used from the next start. Restart now shows while it differs from the
        language the window was built in."""
        self.settings.set(language.SETTING, code)
        self.show_language_state(code)

    def language_chosen(self, code: str):
        """The setup window's language step saved a language: show it here too (without saving it again)."""
        self.language.blockSignals(True)
        self.language.setCurrentIndex(max(0, self.language.findData(code)))
        self.language.blockSignals(False)
        self.show_language_state(code)

    def show_language_state(self, code: str):
        changed = code != self.built_language
        self.language_note.setText(app_texts.LANGUAGE_RESTART.format(language=language.LANGUAGES[code]) if changed else '')
        set_role(self.language_note, 'warning' if changed else 'dim')
        for widget in (self.language_note, self.restart_line):
            widget.setVisible(changed)

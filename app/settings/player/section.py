"""Settings, Player."""
from __future__ import annotations

from core import system
from core.settings import MEDIA_KEYS, PLAY_OPENED, PLAYER, REOPEN_LIST

from .. import texts as shared
from ..section import Section, joined, row_of
from . import texts


class PlayerSection(Section):
    key, icon = 'player', 'monitor-play'

    def name(self) -> str:
        return shared.PLAYER

    def build(self):
        group = self.group()
        self.play_opened = self.saved_switch(group, texts.PLAY_OPENED, PLAY_OPENED, words=texts.PLAY_OPENED_WORDS)
        # The same stored value as in the Player's "…" menu, and each follows the other. Windows only (tools/player/mediakeys.py).
        self.media_keys = self.switch(group, texts.MEDIA_KEYS, self._keys_on(), lambda on: self.settings.update_section(PLAYER, **{MEDIA_KEYS: on}),
                                      texts.MEDIA_KEYS_NOTE, texts.MEDIA_KEYS_WORDS, here=system.IS_WINDOWS)
        self.reopen_list = self.saved_switch(group, texts.REOPEN_LIST, REOPEN_LIST, words=texts.REOPEN_LIST_WORDS)

    def _keys_on(self) -> bool:
        return self.settings.section(PLAYER).get(MEDIA_KEYS) is not False

    def setting_changed(self, key: str):
        if key == REOPEN_LIST:              # setup's options step changes it too
            self.reopen_list.blockSignals(True)
            self.reopen_list.setChecked(self.settings.get(REOPEN_LIST) is not False)
            self.reopen_list.blockSignals(False)
        if key == PLAYER and self.media_keys.isChecked() != self._keys_on():
            self.media_keys.blockSignals(True)
            self.media_keys.setChecked(self._keys_on())
            self.media_keys.blockSignals(False)

    def now(self) -> tuple[str, str]:
        on = [words for control, words in ((self.play_opened, texts.NOW_PLAY_OPENED), (self.media_keys, texts.NOW_MEDIA_KEYS),
                                           (self.reopen_list, texts.NOW_REOPEN_LIST))
              if control.isChecked() and row_of(control) not in self.absent]
        return joined(on) or shared.NOTHING_ON, 'dim'

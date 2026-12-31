"""Settings, Player."""
from __future__ import annotations

from core import system
from core.settings import COMPACT, MEDIA_KEYS, PLAY_OPENED, PLAYER, REOPEN_LIST, ROOMY, ROW_HEIGHT

from .. import texts as shared
from ..section import Section, joined, row_of
from . import texts


class PlayerSection(Section):
    key, icon = 'player', 'monitor-play'
    texts = (texts,)

    def name(self) -> str:
        return shared.PLAYER

    def build(self):
        group = self.group()
        self.play_opened = self.saved_switch(group, texts.PLAY_OPENED, PLAY_OPENED, texts.PLAY_OPENED_NOTE, texts.PLAY_OPENED_WORDS)
        # The same stored value as in the Player's "…" menu, and each follows the other. Windows only (tools/player/mediakeys.py).
        self.media_keys = self.switch(group, texts.MEDIA_KEYS, self._keys_on(), lambda on: self.settings.update_section(PLAYER, **{MEDIA_KEYS: on}),
                                      texts.MEDIA_KEYS_NOTE, texts.MEDIA_KEYS_WORDS, here=system.IS_WINDOWS)
        self.reopen_list = self.saved_switch(group, texts.REOPEN_LIST, REOPEN_LIST, words=texts.REOPEN_LIST_WORDS)
        self.compact = self.switch(group, texts.COMPACT, self._is_compact(), lambda on: self.settings.update_section(PLAYER, **{ROW_HEIGHT: COMPACT if on else ROOMY}),
                                   words=texts.COMPACT_WORDS)          # in the Player's "…" menu too, like the keys

    def _keys_on(self) -> bool:
        return self.settings.section(PLAYER).get(MEDIA_KEYS) is not False

    def _reopens(self) -> bool:
        return self.settings.get(REOPEN_LIST) is not False

    def _is_compact(self) -> bool:
        return self.settings.section(PLAYER).get(ROW_HEIGHT) == COMPACT

    def setting_changed(self, key: str):
        """Setup's options step and the Player's "…" menu change some of these too."""
        same = {REOPEN_LIST: ((self.reopen_list, self._reopens),), PLAYER: ((self.media_keys, self._keys_on), (self.compact, self._is_compact))}
        for switch, on in same.get(key, ()):
            if switch.isChecked() != on():
                switch.blockSignals(True)
                switch.setChecked(on())
                switch.blockSignals(False)

    def now(self) -> tuple[str, str]:
        on = [words for control, words in ((self.play_opened, texts.NOW_PLAY_OPENED), (self.media_keys, texts.NOW_MEDIA_KEYS),
                                           (self.reopen_list, texts.NOW_REOPEN_LIST), (self.compact, texts.NOW_COMPACT))
              if control.isChecked() and row_of(control) not in self.absent]
        return joined(on) or shared.NOTHING_ON, 'dim'

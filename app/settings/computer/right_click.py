"""Settings, Windows: "Right-click menu", one row that opens to a switch for each line Explorer can show (``app/rightclick.py``). The pages bring
their own; nothing here knows them."""
from __future__ import annotations

from core import applog, intake, language
from core.widgets import SettingRow, Switch, button, label, set_role

from ... import rightclick
from ...folds import Fold
from ...parts import StatusLabel
from . import texts


def _show(switch, on: bool):
    """Only shown, not chosen."""
    switch.blockSignals(True)
    switch.setChecked(on)
    switch.blockSignals(False)


def _kinds(entry) -> str:
    return (texts.RIGHT_CLICK_SHOWS_FOLDERS if entry.folders else texts.RIGHT_CLICK_SHOWS).format(kinds=intake.wanted(entry.kinds))


class RightClickRow(Fold):
    """``changed``: called after everything that alters how it stands. ``here``: this computer has such a menu."""

    def __init__(self, settings, changed, here: bool):
        self.settings, self._changed, self._here = settings, changed, here
        self.summary = label('', 'dim')
        self.again = button(texts.RIGHT_CLICK_AGAIN, lambda: self.put_right(), 'outlined')
        super().__init__(texts.RIGHT_CLICK, texts.RIGHT_CLICK_MORE if rightclick.under_more_options() else '', self.summary, self.again)
        self.note = self.add_note(StatusLabel())
        self.state = 'off'
        self.entries = rightclick.entries()
        self.switches: dict[str, Switch] = {}
        for entry in self.entries:
            title = entry.name if entry.id == rightclick.QUEUE_ID else entry.line
            self.switches[entry.id] = self._line(title, '', lambda on, key=entry.id: self.choose(key, on))
            self.switches[entry.id].setToolTip(_kinds(entry))
        self.group = self._line(texts.RIGHT_CLICK_GROUP, texts.RIGHT_CLICK_GROUP_NOTE, self.choose_group)
        self.read()

    def _line(self, title: str, note: str, chosen) -> Switch:
        switch = Switch()
        switch.setAccessibleName(title)
        switch.toggled.connect(chosen)
        self.body_layout.addWidget(SettingRow(title, note, switch, sub=True))
        return switch

    def on(self) -> list[str]:
        return [key for key, switch in self.switches.items() if switch.isChecked()]

    def read(self):
        """How things are now: setup, or another copy of the app, may have changed them."""
        _show(self.group, self.settings.get(rightclick.GROUP) is not False)
        found = {}
        if self._here:
            try:
                found = rightclick.states()
            except OSError as error:
                self._say(texts.RIGHT_CLICK_NOT_READ.format(error=error), 'error')
                return
        for key, switch in self.switches.items():
            _show(switch, found.get(key, 'off') != 'off')
        self.state = next((one for one in ('moved', 'on') if one in found.values()), 'off')
        self._say(texts.RIGHT_CLICK_MOVED if self.state == 'moved' else '')

    def _say(self, text: str = '', role: str = 'warning'):
        self.note.setText(text)
        set_role(self.note, role)
        self.note.setVisible(bool(text))
        self.again.setVisible(self.state == 'moved')
        count = len(self.on())
        self.summary.setText(texts.RIGHT_CLICK_ON.format(count=count) if count else texts.RIGHT_CLICK_OFF)
        self.chevron.setAccessibleDescription(self.summary.text())
        self._changed()

    def _do(self, change):
        """``change`` writes for Explorer; then everything is shown as it really is, whether that worked or not."""
        try:
            change()
        except (OSError, RuntimeError) as error:
            applog.write(f'Explorer’s menu could not be changed: {error}')
            self.read()
            self._say(texts.START_CHANGE_FAILED.format(error=error), 'error')
            return
        self.read()

    def choose(self, key: str, on: bool):
        self._do(lambda: rightclick.turn_on(entry=key) if on else rightclick.turn_off(entry=key))

    def choose_group(self, on: bool):
        self.settings.set(rightclick.GROUP, on)
        self._do(rightclick.write_again)

    def put_right(self):
        self._do(rightclick.write_again)

    def found_by(self) -> str:
        """For the search: what stands inside, in both languages, with the pages' names."""
        said = {text for entry in self.entries for text in (entry.name, entry.line)} | {texts.RIGHT_CLICK_GROUP, texts.RIGHT_CLICK_GROUP_NOTE}
        both = set(said)
        for module in (texts.__name__, *(f'tools.{entry.id}.texts' for entry in self.entries)):
            if module not in language.registered():
                continue
            english, spanish = language.english(module), language.translation(module)
            for key, words in english.items():
                other = getattr(spanish, key, None)
                if isinstance(words, str) and (words in said or other in said):
                    both |= {words, other or ''}
        return ' '.join(both)

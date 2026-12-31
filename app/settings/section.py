"""What every section of Settings has in common: its rows in groups, one line that says how things stand in it, and the words its rows
are found by."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLineEdit, QWidget

from core import language
from core.widgets import SettingGroup, SettingRow, Switch


class Section(QObject):
    """One section. A section makes its rows in ``build`` and says in ``now`` how things stand. ``page``: the Settings page, with what
    sections share (``installs``, ``open_setup``); another section is never asked."""
    key = ''                        # its name in the code; the title follows the language
    icon = ''                       # core.icons
    texts = ()                      # the modules its titles and words are from
    changed = Signal()              # something in ``now`` changed, other than a setting

    def __init__(self, page):
        super().__init__(page)
        self.page, self.ctx, self.settings = page, page.ctx, page.ctx.settings
        self.title = self.name()
        self.groups: list[SettingGroup] = []
        self.words: dict[SettingRow, str] = {}      # other words a row is found by; they are never shown
        self.absent: set[SettingRow] = set()        # rows this computer has no use for: never shown, never found
        self.typed: dict[QLineEdit, object] = {}    # its text boxes -> () -> what is saved
        self.build()

    def name(self) -> str:
        raise NotImplementedError

    def build(self):
        raise NotImplementedError

    def now(self) -> tuple[str, str]:
        """(how things stand, role): 'dim', or 'warning' or 'error' when something needs attention."""
        raise NotImplementedError

    def shown(self):
        """The Settings page was opened (also when it was there before): what may have changed outside the app is looked at again."""

    # ----- for the overview -----
    def found_by(self, row: SettingRow) -> str:
        """The row's other words, and its title and words in the other language: who has the app in English may look for "modo oscuro"."""
        said = {row.title.text(), self.words[row]}
        for module in self.texts:
            for key, english in language.english(module.__name__).items():
                if isinstance(english, str) and english and getattr(module, key) in said:
                    said = said | {english, getattr(language.translation(module.__name__), key, '')}
        return ' '.join(said)

    def take_back(self, box) -> bool:
        """Esc in one of its text boxes: what was typed and is not in use yet gives way to what is saved. False: there was nothing."""
        saved = self.typed.get(box)
        if saved is None or box.text() == saved():
            return False
        box.setText(saved())
        return True

    # ----- making rows -----
    def group(self, heading: str = '') -> SettingGroup:
        made = SettingGroup(heading or self.title)
        self.groups.append(made)
        return made

    def add(self, group: SettingGroup, row: SettingRow, words: str = '', here: bool = True) -> SettingRow:
        """Put a row in its place. ``words``: what else people may type for it. ``here=False``: this computer has no use for it."""
        group.add(row)
        self.words[row] = words
        if not here:
            self.absent.add(row)
            row.setVisible(False)
        return row

    def switch(self, group: SettingGroup, title: str, on: bool, chosen, note: str | QWidget = '', words: str = '', here: bool = True) -> Switch:
        """A row with a switch; ``chosen(on)`` is called when somebody uses it."""
        control = Switch(checked=on)
        control.setAccessibleName(title)
        control.toggled.connect(chosen)
        self.add(group, SettingRow(title, note, control), words, here)
        return control

    def saved_switch(self, group: SettingGroup, title: str, key: str, note: str | QWidget = '', words: str = '', here: bool = True,
                     usual: bool = True) -> Switch:
        """The same for one that is a setting of its own (``usual``: how it stands when nothing was chosen)."""
        on = self.settings.get(key)
        return self.switch(group, title, on if isinstance(on, bool) else usual, lambda now: self.settings.set(key, now), note, words, here)


def row_of(control: QWidget) -> SettingRow | None:
    """The row a control stands in."""
    over = control
    while over is not None and not isinstance(over, SettingRow):
        over = over.parentWidget()
    return over


def joined(parts) -> str:
    """The parts of a line that says how things stand; it begins with a capital letter."""
    line = ' · '.join(part for part in parts if part)
    return line[:1].upper() + line[1:]

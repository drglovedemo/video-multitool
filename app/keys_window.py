"""Keyboard shortcuts: the window F1 and Settings → General open, a list of every shortcut, page by page.

Nothing is written down twice: the list is read from the window's own shortcuts, whose words ``core.widgets.add_shortcut``
keeps (``what``, or the name of the button that shows them). A new shortcut is in the list by itself.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QDialog, QHBoxLayout, QHeaderView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from core import texts as core_texts
from core import theme
from core.widgets import button, keep_until_closed, label, shortcut_text, style_table

from . import window_texts as texts

KEY = 'F1'
Rows = list[tuple[str, str]]            # (keys as written on this computer, what they do)


def rows(shortcuts) -> Rows:
    return together((shortcut.key(), shortcut.whatsThis()) for shortcut in shortcuts)


def together(pairs) -> Rows:
    """One row per thing a key does: keys that do the same share it ("Return / Enter")."""
    keys: dict[str, list[str]] = {}
    for key, what in pairs:
        text = shortcut_text(key)
        if what and text not in keys.setdefault(what, []):
            keys[what].append(text)
    return [(' / '.join(texts_), what) for what, texts_ in keys.items()]


def groups(window) -> list[tuple[str, Rows]]:
    """(name, rows): what works everywhere, then each page (and the windows it can open: ``other_keys``), Activity."""
    window.build_all()
    everywhere, activity = [], []
    pages: dict[QWidget, list] = {window.stack.widget(i): [] for i in range(window.stack.count())}
    for shortcut in window.findChildren(QShortcut):
        place = shortcut.parent()
        while place is not None and place is not window.drawer and place not in pages:
            place = place.parent()
        (everywhere if place is None else activity if place is window.drawer else pages[place]).append(shortcut)
    found = [(texts.SHORTCUTS_EVERYWHERE, rows(everywhere))]
    for number in window.pages_in_order():
        page = window.stack.widget(number)
        found.append((window.tabs.title(number), rows(pages[page])))
        found += [(name, together(pairs)) for name, pairs in getattr(page, 'other_keys', list)()]
    found.append((texts.ACTIVITY, rows(activity)))
    return [(name, lines) for name, lines in found if lines]


class ShortcutsDialog(QDialog):
    def __init__(self, parent: QWidget | None, found: list[tuple[str, Rows]]):
        super().__init__(parent)
        self.setWindowTitle(texts.SHORTCUTS)
        self.setMinimumSize(480, 320)
        self.resize(620, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addWidget(label(texts.SHORTCUTS_NOTE, 'dim', wrap=True))
        self.tree = QTreeWidget()
        self.tree.setAccessibleName(texts.SHORTCUTS)
        self.tree.setHeaderLabels(texts.SHORTCUTS_COLUMNS)
        self.tree.setRootIsDecorated(False)
        self.tree.setItemsExpandable(False)
        self.tree.setIndentation(0)
        style_table(self.tree)
        bold = theme.font(weight=500)
        for name, lines in found:
            group = QTreeWidgetItem(self.tree, [name])
            group.setFirstColumnSpanned(True)
            group.setFont(0, bold)
            for keys, what in lines:
                QTreeWidgetItem(group, [what, keys]).setToolTip(0, what)
        self.tree.expandAll()
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.tree, 1)
        foot = QHBoxLayout()
        foot.addStretch()
        close = button(core_texts.CLOSE, self.reject, 'outlined')
        close.setDefault(True)
        foot.addWidget(close)
        layout.addLayout(foot)
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.tree.setFocus(Qt.FocusReason.OtherFocusReason)


def show(window) -> ShortcutsDialog:
    dialog = ShortcutsDialog(window, groups(window))
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    keep_until_closed(dialog).open()
    return dialog

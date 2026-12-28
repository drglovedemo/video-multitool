"""The menu at the top of a Mac's screen: what every Mac app has there, Close with ⌘W and Minimize with ⌘M among it. On a Mac only."""
from __future__ import annotations

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMenuBar

from . import window_texts as texts


def add(window) -> QMenuBar:
    """Without a parent it is the menu of all the app's windows. The keys of Settings and of the list of shortcuts are the window's own
    (``MainWindow._add_shortcuts``): said here too, neither would work."""
    bar = QMenuBar()
    bar.items = {}                  # the actions by their words; kept, because Python would let go of them
    window.destroyed.connect(bar.deleteLater)       # nobody else would: it belongs to no window

    def item(menu, text: str, slot, keys: str = '', role=QAction.MenuRole.NoRole):
        action = bar.items[text] = menu.addAction(text)
        action.setMenuRole(role)
        action.setShortcut(QKeySequence(keys))
        action.triggered.connect(lambda _on=False: slot())

    def menu(title: str) -> QMenu:
        made = QMenu(title, bar)
        bar.addMenu(made)
        return made

    files = menu(texts.MENU_FILE)
    item(files, texts.MENU_OPEN, lambda: _open(window))
    item(files, texts.MENU_CLOSE, lambda: _front(window).close(), 'Ctrl+W')
    item(files, texts.MENU_SETTINGS, lambda: window.show_tool('settings'), role=QAction.MenuRole.PreferencesRole)   # shown under the app's name
    windows = menu(texts.MENU_WINDOW)
    item(windows, texts.MINIMIZE, lambda: _front(window).showMinimized(), 'Ctrl+M')
    item(menu(texts.MENU_HELP), texts.SHORTCUTS, window.show_shortcuts)
    return bar


def _front(window):
    return QApplication.activeWindow() or window


def _open(window):
    paths, _ = QFileDialog.getOpenFileNames(window, texts.MENU_OPEN)
    if paths:
        window.take_files(paths)

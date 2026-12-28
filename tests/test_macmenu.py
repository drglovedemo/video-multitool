"""The Mac's menu (app/macmenu.py): it does what it says and takes no key from the window or a page. Tried without a real Mac."""
import pytest
import shiboken6
from PySide6.QtGui import QAction, QShortcut
from PySide6.QtWidgets import QApplication

from app import macmenu, window_texts
from app.window import MainWindow

pytestmark = pytest.mark.gui


@pytest.fixture
def menu(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    bar = macmenu.add(window)
    qtbot.addWidget(bar)
    yield window, bar.items


def test_what_is_in_it(menu, monkeypatch):
    window, items = menu
    assert list(items) == [window_texts.MENU_OPEN, window_texts.MENU_CLOSE, window_texts.MENU_SETTINGS, window_texts.MINIMIZE,
                           window_texts.SHORTCUTS]
    assert items[window_texts.MENU_SETTINGS].menuRole() == QAction.MenuRole.PreferencesRole
    items[window_texts.MENU_SETTINGS].trigger()
    assert window.stack.currentWidget() is window.settings_page
    taken, done = [], []
    monkeypatch.setattr(macmenu.QFileDialog, 'getOpenFileNames', lambda *a: (['a.mp4'], ''))
    monkeypatch.setattr(window, 'take_files', taken.append)
    items[window_texts.MENU_OPEN].trigger()
    assert taken == [['a.mp4']]
    monkeypatch.setattr(QApplication, 'activeWindow', lambda: None)
    monkeypatch.setattr(window, 'close', lambda: done.append('close'))
    monkeypatch.setattr(window, 'showMinimized', lambda: done.append('minimize'))
    items[window_texts.MENU_CLOSE].trigger()
    items[window_texts.MINIMIZE].trigger()
    assert done == ['close', 'minimize']


def test_it_goes_with_its_window(qtbot):
    """It belongs to no window: every closed one left four behind, and each change of the look became slower."""
    window = MainWindow()
    bar = macmenu.add(window)
    window.close()
    window.deleteLater()
    del window
    qtbot.waitUntil(lambda: not shiboken6.isValid(bar), timeout=5000)


def test_its_keys_are_free_everywhere(menu):
    window, items = menu
    window.build_all()
    mine = {action.shortcut().toString() for action in items.values()} - {''}
    assert mine == {'Ctrl+W', 'Ctrl+M'}
    assert not mine & {shortcut.key().toString() for shortcut in window.findChildren(QShortcut)}
